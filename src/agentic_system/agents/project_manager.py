"""Autonomous Project Manager agent (ported behaviour, hardened I/O).

Injectable LLM + state path, atomic persistence, prompts-as-files, returns
data in addition to printing — so it is unit/benchmark testable headlessly.
"""

from __future__ import annotations

import datetime
import json
import re
from pathlib import Path

from agentic_system.llm.client import LLMClient
from agentic_system.prompts import load_prompt
from agentic_system.storage import load_json, save_json_atomic

STALL_THRESHOLD = 3
TASK_TYPES = {"coding", "testing", "documentation"}
STATUSES = {"pending", "in_progress", "blocked", "done"}


def today() -> str:
    return datetime.date.today().isoformat()


def safe_json_extract(text: str, pattern: str, default):
    m = re.search(pattern, text, re.DOTALL)
    if not m:
        return default
    try:
        return json.loads(m.group(0))
    except Exception:
        return default


def _valid_tasks(raw, fallback_title="Task"):
    out = []
    for t in raw or []:
        if isinstance(t, dict) and t.get("title"):
            out.append(
                {"title": str(t["title"]), "type": t["type"] if t.get("type") in TASK_TYPES else "coding"}
            )
    return out or [{"title": fallback_title, "type": "coding"}]


class ProjectManager:
    def __init__(self, llm: LLMClient | None = None, state_path: Path | str = "memory.json"):
        self.llm = llm or LLMClient()
        self.state_path = Path(state_path)

    def load(self) -> dict:
        if not self.state_path.exists():
            raise FileNotFoundError(f"No {self.state_path} — run init first.")
        return load_json(self.state_path, {})

    def save(self, mem: dict) -> None:
        save_json_atomic(self.state_path, mem)

    def init_project(self, goal: str) -> dict:
        text = self.llm.complete(load_prompt("pm_plan"), goal, max_tokens=800)
        raw = _valid_tasks(safe_json_extract(text, r"\[.*\]", None))
        mem = {
            "goal": goal,
            "created_at": today(),
            "tasks": [
                {
                    "id": f"task_{i + 1}",
                    "title": t["title"],
                    "type": t["type"],
                    "status": "pending",
                    "attempts": 0,
                    "stall_count": 0,
                    "last_note": "",
                }
                for i, t in enumerate(raw)
            ],
            "decisions_log": [
                {"date": today(), "decision": "project initialized", "reason": f"goal: {goal}"}
            ],
            "status_reports": [],
            "daily_snapshots": [],
        }
        self.save(mem)
        print(f"[init] {len(mem['tasks'])} tasks -> {self.state_path}")
        return mem

    def spawn_subagent_and_work(self, task: dict, goal: str) -> dict:
        system = load_prompt(f"pm_subagent_{task['type'] if task['type'] in TASK_TYPES else 'coding'}")
        text = self.llm.complete(
            system,
            f"Project goal: {goal}\nTask: {task['title']}\nPrior note: {task['last_note']}",
            max_tokens=300,
        )
        r = safe_json_extract(text, r"\{.*\}", {"status": "in_progress", "note": text[:200]})
        if not isinstance(r, dict) or r.get("status") not in STATUSES - {"pending"}:
            r = {
                "status": "in_progress",
                "note": str(r.get("note", text[:200])) if isinstance(r, dict) else text[:200],
            }
        return {"status": r["status"], "note": str(r.get("note", ""))}

    def detect_and_correct_stalls(self, mem: dict) -> dict:
        corrected = []
        for task in mem["tasks"]:
            if task["status"] == "done" or task["stall_count"] < STALL_THRESHOLD:
                continue
            print(f"[self-correct] {task['id']} stalled — replanning")
            text = self.llm.complete(
                load_prompt("pm_replan"),
                f"Project goal: {mem['goal']}\nStalled task: {task['title']}\nLast note: {task['last_note']}",
                max_tokens=400,
            )
            new = _valid_tasks(safe_json_extract(text, r"\[.*\]", None), task["title"] + " (simplified)")
            mem["decisions_log"].append(
                {
                    "date": today(),
                    "decision": f"replanned stalled task {task['id']}",
                    "reason": f"stalled {task['stall_count']} sessions; replaced with {len(new)} task(s)",
                }
            )
            task["status"], task["last_note"] = "done", "retired — replanned into new tasks"
            corrected += [
                {
                    "id": f"{task['id']}_r{i + 1}",
                    "title": n["title"],
                    "type": n["type"],
                    "status": "pending",
                    "attempts": 0,
                    "stall_count": 0,
                    "last_note": "",
                }
                for i, n in enumerate(new)
            ]
        mem["tasks"].extend(corrected)
        return mem

    def generate_status_report(self, mem: dict) -> str:
        if not isinstance(mem.get("tasks"), list):
            raise ValueError("memory.tasks must be a list")
        done = [t for t in mem["tasks"] if t["status"] == "done"]
        blocked = [t for t in mem["tasks"] if t["status"] == "blocked"]
        active = [t for t in mem["tasks"] if t["status"] in ("pending", "in_progress")]

        def section(title, rows):
            return ["", f"## {title}"] + (rows or ["(none)"])

        lines = [
            f"# Status Report — {today()}",
            f"Goal: {mem['goal']}",
            f"Progress: {len(done)}/{len(mem['tasks'])} tasks done",
        ]
        lines += section("Done", [f"- {t['id']}: {t['title']}" for t in done])
        lines += section(
            "In progress / pending",
            [f"- {t['id']}: {t['title']} ({t['status']}) — {t['last_note']}" for t in active],
        )
        lines += section("Blocked", [f"- {t['id']}: {t['title']} — {t['last_note']}" for t in blocked])
        lines += section(
            "Recent decisions",
            [f"- [{d['date']}] {d['decision']}: {d['reason']}" for d in mem.get("decisions_log", [])[-5:]],
        )
        return "\n".join(lines)

    def tick(self) -> dict:
        mem = self.load()
        for task in [t for t in mem["tasks"] if t["status"] != "done"]:
            result = self.spawn_subagent_and_work(task, mem["goal"])
            prev, task["attempts"] = task["status"], task["attempts"] + 1
            task["stall_count"] = (
                task["stall_count"] + 1 if result["status"] == prev and result["status"] != "done" else 0
            )
            task["status"], task["last_note"] = result["status"], result["note"]
            print(
                f"  [{task['type']}] {task['id']} -> {task['status']} "
                f"(stall={task['stall_count']}) — {task['last_note']}"
            )
        mem = self.detect_and_correct_stalls(mem)
        mem["status_reports"].append({"date": today(), "report": self.generate_status_report(mem)})
        counts: dict[str, int] = {}
        for t in mem["tasks"]:
            counts[t["status"]] = counts.get(t["status"], 0) + 1
        mem.setdefault("daily_snapshots", []).append(
            {"date": today(), "status_counts": counts, "total_tasks": len(mem["tasks"])}
        )
        self.save(mem)
        return mem

    def show_report(self) -> str:
        mem = self.load()
        return (
            mem["status_reports"][-1]["report"]
            if mem.get("status_reports")
            else "No status reports yet — run tick first."
        )


def main(argv: list[str] | None = None) -> int:
    import sys

    argv = sys.argv[1:] if argv is None else argv
    pm = ProjectManager(state_path=Path("memory.json"))
    if not argv:
        print(__doc__)
        return 0
    if argv[0] == "init":
        pm.init_project(argv[1] if len(argv) > 1 else "Build a customer feedback widget")
    elif argv[0] == "tick":
        print(pm.tick()["status_reports"][-1]["report"])
    elif argv[0] == "report":
        print(pm.show_report())
    else:
        print(f"Unknown command: {argv[0]}. Use init/tick/report.")
        return 2
    return 0
