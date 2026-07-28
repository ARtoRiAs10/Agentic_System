"""
Autonomous Multi-Week Software Project Manager Agent
=======================================================
Maintains persistent memory (JSON file on disk) of project goals, task
status, and past decisions across sessions. Dynamically spawns specialized
sub-agents (coding, testing, documentation) as tasks require. Detects
stalled/failed tasks and self-corrects by revising the plan. Generates a
daily status report.

This is designed to be run once per "day" (e.g. via cron) — each run is one
session; state persists in memory.json between runs.

Run:
    export OPENROUTER_API_KEY=sk-or-v1-...   # optional, omit for mock mode (free key: https://openrouter.ai/keys)
    python agent.py init "Build a customer feedback widget"   # start a new project
    python agent.py tick                                       # run one day/session
    python agent.py tick                                       # run again (another day)
    python agent.py report                                     # print latest status report
"""

import sys
import json
import os
import re
import datetime
from llm_client import LLMClient

MEMORY_PATH = "memory.json"


# ---------------------------------------------------------------------------
# Persistent memory schema
# ---------------------------------------------------------------------------
# {
#   "goal": str,
#   "created_at": iso date,
#   "tasks": [
#       {"id": str, "title": str, "type": "coding"|"testing"|"documentation",
#        "status": "pending"|"in_progress"|"blocked"|"done",
#        "attempts": int, "stall_count": int, "last_note": str}
#   ],
#   "decisions_log": [{"date": iso, "decision": str, "reason": str}],
#   "status_reports": [{"date": iso, "report": str}]
# }

def safe_json_extract(text: str, pattern: str, default):
    m = re.search(pattern, text, re.DOTALL)
    if not m:
        return default
    try:
        return json.loads(m.group(0))
    except Exception:
        return default


def load_memory():
    if not os.path.exists(MEMORY_PATH):
        raise FileNotFoundError("No memory.json found — run `python agent.py init \"<goal>\"` first.")
    with open(MEMORY_PATH) as f:
        return json.load(f)


def save_memory(mem):
    with open(MEMORY_PATH, "w") as f:
        json.dump(mem, f, indent=2)


def today():
    return datetime.date.today().isoformat()


# ---------------------------------------------------------------------------
# Init: LLM plans initial tasks from the goal
# ---------------------------------------------------------------------------

PLAN_SYSTEM = """You are a technical project manager. Break the project goal into 5-8 concrete
tasks spanning coding, testing, and documentation work. Respond with ONLY a
JSON array of objects: {"title": "...", "type": "coding"|"testing"|"documentation"}."""


def init_project(goal: str):
    llm = LLMClient()
    text = llm.complete(PLAN_SYSTEM, goal, max_tokens=800)
    raw_tasks = None
    m = re.search(r"\[.*\]", text, re.DOTALL)
    if m:
        try:
            raw_tasks = json.loads(m.group(0))
        except Exception:
            raw_tasks = None
    if raw_tasks is None:
        raw_tasks = [
            {"title": "Set up project scaffolding", "type": "coding"},
            {"title": "Implement core feature", "type": "coding"},
            {"title": "Write unit tests", "type": "testing"},
            {"title": "Write README/usage docs", "type": "documentation"},
        ]
    tasks = [
        {"id": f"task_{i+1}", "title": t["title"], "type": t["type"],
         "status": "pending", "attempts": 0, "stall_count": 0, "last_note": ""}
        for i, t in enumerate(raw_tasks)
    ]
    mem = {
        "goal": goal,
        "created_at": today(),
        "tasks": tasks,
        "decisions_log": [{"date": today(), "decision": "project initialized", "reason": f"goal: {goal}"}],
        "status_reports": [],
        "daily_snapshots": [],
    }
    save_memory(mem)
    print(f"[init] Project created with {len(tasks)} tasks. Memory saved to {MEMORY_PATH}")
    for t in tasks:
        print(f"  - {t['id']} [{t['type']}] {t['title']}")


# ---------------------------------------------------------------------------
# Sub-agents, spawned dynamically by task type
# ---------------------------------------------------------------------------

SUBAGENT_SYSTEMS = {
    "coding": ("You are a Coding sub-agent. Given a task, report concrete progress: what you "
               "implemented (describe it — you don't have real repo access here), any blockers, "
               "and whether the task is now 'done', 'in_progress', or 'blocked'. Respond with ONLY "
               "JSON: {\"status\": \"done\"|\"in_progress\"|\"blocked\", \"note\": \"1-2 sentences\"}"),
    "testing": ("You are a Testing sub-agent. Given a task, report on test coverage/results progress. "
                "Respond with ONLY JSON: {\"status\": \"done\"|\"in_progress\"|\"blocked\", \"note\": \"1-2 sentences\"}"),
    "documentation": ("You are a Documentation sub-agent. Given a task, report on docs progress. "
                       "Respond with ONLY JSON: {\"status\": \"done\"|\"in_progress\"|\"blocked\", \"note\": \"1-2 sentences\"}"),
}


def spawn_subagent_and_work(llm: LLMClient, task: dict, project_goal: str):
    system = SUBAGENT_SYSTEMS.get(task["type"], SUBAGENT_SYSTEMS["coding"])
    user = f"Project goal: {project_goal}\nTask: {task['title']}\nPrior note: {task['last_note']}"
    text = llm.complete(system, user, max_tokens=300)
    result = safe_json_extract(text, r"\{.*\}", {"status": "in_progress", "note": text[:200]})
    return result


# ---------------------------------------------------------------------------
# Self-correction: detect stalled tasks and replan
# ---------------------------------------------------------------------------

STALL_THRESHOLD = 3   # attempts with no status change before we consider a task "stalled"

REPLAN_SYSTEM = """You are a project manager reviewing a STALLED task (multiple work sessions with
no progress). Propose either: (a) a revised, more concrete/smaller version of
the task, or (b) breaking it into 2 smaller sub-tasks. Respond with ONLY a
JSON array of {"title": "...", "type": "coding"|"testing"|"documentation"}
(length 1 or 2)."""


def detect_and_correct_stalls(llm: LLMClient, mem: dict):
    corrected = []
    for task in mem["tasks"]:
        if task["status"] in ("done",):
            continue
        if task["stall_count"] >= STALL_THRESHOLD:
            print(f"[self-correct] Task {task['id']} stalled ({task['stall_count']} attempts) — replanning")
            user = f"Project goal: {mem['goal']}\nStalled task: {task['title']}\nLast note: {task['last_note']}"
            text = llm.complete(REPLAN_SYSTEM, user, max_tokens=400)
            new_tasks = safe_json_extract(text, r"\[.*\]", [{"title": task["title"] + " (simplified)", "type": task["type"]}])

            mem["decisions_log"].append({
                "date": today(),
                "decision": f"replanned stalled task {task['id']}",
                "reason": f"stalled for {task['stall_count']} sessions; replaced with {len(new_tasks)} new task(s)",
            })
            task["status"] = "done"  # retire the stalled task, replaced below
            task["last_note"] = "retired — replanned into new tasks"
            for i, nt in enumerate(new_tasks):
                corrected.append({
                    "id": f"{task['id']}_r{i+1}", "title": nt["title"], "type": nt["type"],
                    "status": "pending", "attempts": 0, "stall_count": 0, "last_note": "",
                })
    mem["tasks"].extend(corrected)
    return mem


# ---------------------------------------------------------------------------
# One "tick" = one work session (e.g. one day)
# ---------------------------------------------------------------------------

def tick():
    mem = load_memory()
    llm = LLMClient()
    print(f"=== Session {today()} — goal: {mem['goal']} ===")

    active_tasks = [t for t in mem["tasks"] if t["status"] != "done"]
    if not active_tasks:
        print("All tasks done! Project complete.")
    for task in active_tasks:
        result = spawn_subagent_and_work(llm, task, mem["goal"])
        prev_status = task["status"]
        task["attempts"] += 1

        if result["status"] == prev_status and result["status"] != "done":
            task["stall_count"] += 1
        else:
            task["stall_count"] = 0

        task["status"] = result["status"]
        task["last_note"] = result["note"]
        print(f"  [{task['type']} sub-agent] {task['id']} '{task['title']}' -> {task['status']} "
              f"(stall_count={task['stall_count']}) — {task['last_note']}")

    mem = detect_and_correct_stalls(llm, mem)

    report = generate_status_report(mem)
    mem["status_reports"].append({"date": today(), "report": report})

    status_counts = {}
    for t in mem["tasks"]:
        status_counts[t["status"]] = status_counts.get(t["status"], 0) + 1
    mem.setdefault("daily_snapshots", []).append({"date": today(), "status_counts": status_counts,
                                                    "total_tasks": len(mem["tasks"])})

    save_memory(mem)

    print("\n--- DAILY STATUS REPORT ---")
    print(report)


def generate_status_report(mem: dict) -> str:
    done = [t for t in mem["tasks"] if t["status"] == "done"]
    blocked = [t for t in mem["tasks"] if t["status"] == "blocked"]
    in_progress = [t for t in mem["tasks"] if t["status"] in ("pending", "in_progress")]
    done_lines = [f"- {t['id']}: {t['title']}" for t in done] or ["(none)"]
    in_progress_lines = [f"- {t['id']}: {t['title']} ({t['status']}) — {t['last_note']}" for t in in_progress] or ["(none)"]
    blocked_lines = [f"- {t['id']}: {t['title']} — {t['last_note']}" for t in blocked] or ["(none)"]
    decision_lines = [f"- [{d['date']}] {d['decision']}: {d['reason']}" for d in mem["decisions_log"][-5:]] or ["(none)"]

    lines = [
        f"# Status Report — {today()}",
        f"Goal: {mem['goal']}",
        f"Progress: {len(done)}/{len(mem['tasks'])} tasks done",
        "",
        "## Done", *done_lines,
        "",
        "## In progress / pending", *in_progress_lines,
        "",
        "## Blocked", *blocked_lines,
        "",
        "## Recent decisions", *decision_lines,
    ]
    return "\n".join(lines)


def show_report():
    mem = load_memory()
    if not mem["status_reports"]:
        print("No status reports yet — run `python agent.py tick` first.")
        return
    print(mem["status_reports"][-1]["report"])


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(0)
    cmd = sys.argv[1]
    if cmd == "init":
        init_project(sys.argv[2] if len(sys.argv) > 2 else "Build a customer feedback widget")
    elif cmd == "tick":
        tick()
    elif cmd == "report":
        show_report()
    else:
        print(f"Unknown command: {cmd}. Use init/tick/report.")
