"""Product Launch agent: research -> calendar -> draft -> review loop ->
adapt-on-rejection -> schedule. Bounded revisions (never loops forever)."""

from __future__ import annotations

import json
import re
from pathlib import Path

from agentic_system.agents import external_apis
from agentic_system.llm.client import LLMClient
from agentic_system.prompts import load_prompt
from agentic_system.storage import load_json, save_json_atomic

MAX_REVISIONS = 2
DEFAULT_BRIEF = (
    "We're launching FocusFlow, a browser extension that blocks distracting "
    "sites using AI-detected work context instead of static blocklists. "
    "Target audience: knowledge workers and students. Launching in 2 weeks."
)


def _json(text, pattern, default):
    m = re.search(pattern, text, re.DOTALL)
    if not m:
        return default
    try:
        return json.loads(m.group(0))
    except Exception:
        return default


class ProductLaunchAgent:
    def __init__(self, llm=None, state_path="launch_state.json", apis=external_apis):
        self.llm, self.state_path, self.apis = llm or LLMClient(), Path(state_path), apis

    def load_state(self):
        return load_json(self.state_path, None)

    def save_state(self, s):
        save_json_atomic(self.state_path, s)

    def research_phase(self, brief):
        user = (
            f"Brief: {brief}\n\nAudience research: {self.apis.research_audience(brief)}\n\n"
            f"Competitor research: {self.apis.research_competitors(brief)}"
        )
        return self.llm.complete(load_prompt("launch_research"), user, max_tokens=500)

    def generate_calendar(self, brief, research_summary):
        text = self.llm.complete(
            load_prompt("launch_calendar"),
            f"Brief: {brief}\nResearch summary: {research_summary}",
            max_tokens=600,
        )
        cal = _json(text, r"\[.*\]", None)
        if isinstance(cal, list) and len(cal) == 3 and all(isinstance(i, dict) and "id" in i for i in cal):
            return cal
        return [
            {
                "id": "item_1",
                "type": "blog",
                "channel": "company_blog",
                "day_offset": -3,
                "topic": brief[:80],
            },
            {"id": "item_2", "type": "social", "channel": "twitter", "day_offset": 0, "topic": brief[:80]},
            {
                "id": "item_3",
                "type": "email",
                "channel": "email_newsletter",
                "day_offset": 0,
                "topic": brief[:80],
            },
        ]

    def draft_content(self, brief, item, feedback=""):
        user = f"Brief: {brief}\nContent item: {json.dumps(item)}" + (
            f"\n\nStakeholder feedback to address:\n{feedback}" if feedback else ""
        )
        return self.llm.complete(load_prompt("launch_draft"), user, max_tokens=700)

    def stakeholder_review(self, brief, item, draft) -> dict:
        text = self.llm.complete(
            load_prompt("launch_review"),
            f"Brief: {brief}\nContent item: {json.dumps(item)}\nDraft:\n{draft}",
            max_tokens=400,
        )
        r = _json(text, r"\{.*\}", {})
        # Fail-safe: unparseable review does NOT silently approve in live mode.
        if not isinstance(r, dict) or "approved" not in r:
            return {"approved": False, "feedback": "Reviewer output unparseable — held for revision."}
        return {"approved": bool(r["approved"]), "feedback": str(r.get("feedback", ""))}

    def adapt_item(self, brief, item, history):
        text = self.llm.complete(
            load_prompt("launch_adapt"),
            f"Brief: {brief}\nOriginal item: {json.dumps(item)}\n"
            f"Rejection feedback history: {json.dumps(history)}",
            max_tokens=400,
        )
        r = _json(text, r"\{.*\}", None)
        return r if isinstance(r, dict) and "id" in r else item

    def schedule_content(self, item, draft):
        return self.apis.schedule_post(channel=item["channel"], content=draft, day_offset=item["day_offset"])

    def run_launch(self, brief: str = DEFAULT_BRIEF) -> dict:
        state = self.load_state()
        if state is None:
            summary = self.research_phase(brief)
            state = {
                "brief": brief,
                "research_summary": summary,
                "items": {
                    i["id"]: {
                        **i,
                        "status": "pending",
                        "draft": "",
                        "revisions": 0,
                        "rejection_history": [],
                        "adapted": False,
                    }
                    for i in self.generate_calendar(brief, summary)
                },
            }
            self.save_state(state)
        for item in state["items"].values():
            if item["status"] in ("scheduled", "blocked"):
                continue
            item["status"] = "in_progress"
            while True:
                feedback = item["rejection_history"][-1] if item["rejection_history"] else ""
                draft = self.draft_content(state["brief"], item, feedback)
                item["draft"] = draft
                review = self.stakeholder_review(state["brief"], item, draft)
                print(f"  {item['id']} v{item['revisions'] + 1} approved={review['approved']}")
                if review["approved"]:
                    item["schedule_confirmation"] = self.schedule_content(item, draft)
                    item["status"] = "scheduled"
                    break
                item["revisions"] += 1
                item["rejection_history"].append(review["feedback"])
                if item["revisions"] >= MAX_REVISIONS and not item["adapted"]:
                    spec = self.adapt_item(state["brief"], item, item["rejection_history"])
                    item.update(
                        {k: v for k, v in spec.items() if k in ("type", "channel", "day_offset", "topic")}
                    )
                    item["adapted"], item["revisions"], item["rejection_history"] = True, 0, []
                    continue
                if item["revisions"] >= MAX_REVISIONS and item["adapted"]:
                    item["status"] = "blocked"
                    break
            self.save_state(state)
        return state


def main(argv=None) -> int:
    import sys

    brief = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_BRIEF
    state = ProductLaunchAgent().run_launch(brief)
    for i in state["items"].values():
        print(f"- {i['id']}: {i['status']} ({i['type']}/{i['channel']})")
    return 0
