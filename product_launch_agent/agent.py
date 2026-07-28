"""
Autonomous Product Launch Agent
==================================
Takes a one-paragraph product launch brief and drives the launch end-to-end:
research audience/competitors -> generate content calendar + drafts ->
simulated stakeholder review -> revise on rejection -> schedule finalized
content via mock channel APIs. Maintains persistent state
(done/pending/blocked) in launch_state.json and adapts its plan if a content
item is rejected multiple times (e.g. shortens/simplifies it or swaps channel).

Run:
    export OPENROUTER_API_KEY=sk-or-v1-...   # optional, omit for mock mode (free key: https://openrouter.ai/keys)
    python agent.py
"""

import json
import os
import re
from llm_client import LLMClient
import external_apis

STATE_PATH = "launch_state.json"
MAX_REVISIONS = 2   # after this many rejections, adapt the plan instead of just retrying


# ---------------------------------------------------------------------------
# Persistent state
# ---------------------------------------------------------------------------

def load_state():
    if os.path.exists(STATE_PATH):
        with open(STATE_PATH) as f:
            return json.load(f)
    return None


def save_state(state):
    with open(STATE_PATH, "w") as f:
        json.dump(state, f, indent=2)


# ---------------------------------------------------------------------------
# 1. Research
# ---------------------------------------------------------------------------

RESEARCH_SYSTEM = """You are a launch strategist. Given a product brief and raw research notes about
the target audience and competitors, write a concise (4-6 sentence) research
summary covering who the audience is, what messaging will resonate, and how
to differentiate from competitors."""


def research_phase(llm: LLMClient, brief: str):
    audience_notes = external_apis.research_audience(brief)
    competitor_notes = external_apis.research_competitors(brief)
    user = f"Brief: {brief}\n\nAudience research: {audience_notes}\n\nCompetitor research: {competitor_notes}"
    summary = llm.complete(RESEARCH_SYSTEM, user, max_tokens=500)
    return summary


# ---------------------------------------------------------------------------
# 2. Content calendar generation
# ---------------------------------------------------------------------------

CALENDAR_SYSTEM = """You are a launch strategist. Based on the brief and research summary, produce a
content calendar of exactly 3 items: one blog post, one set of social posts,
and one launch email. Respond with ONLY a JSON array of objects:
{"id": "...", "type": "blog"|"social"|"email", "channel": "...", "day_offset": <int days from launch day 0>, "topic": "1 sentence"}"""


def generate_calendar(llm: LLMClient, brief: str, research_summary: str):
    user = f"Brief: {brief}\nResearch summary: {research_summary}"
    text = llm.complete(CALENDAR_SYSTEM, user, max_tokens=600)
    m = re.search(r"\[.*\]", text, re.DOTALL)
    if m:
        try:
            return json.loads(m.group(0))
        except Exception:
            pass
    return [
        {"id": "item_1", "type": "blog", "channel": "company_blog", "day_offset": -3, "topic": brief[:80]},
        {"id": "item_2", "type": "social", "channel": "twitter", "day_offset": 0, "topic": brief[:80]},
        {"id": "item_3", "type": "email", "channel": "email_newsletter", "day_offset": 0, "topic": brief[:80]},
    ]


# ---------------------------------------------------------------------------
# 3. Drafting
# ---------------------------------------------------------------------------

DRAFT_SYSTEM = """You are a marketing copywriter. Write the content described by the calendar item.
blog -> ~200 words with a headline. social -> 2-3 short posts. email -> subject
line + ~120 word body. If given revision feedback, address it directly.
Respond with ONLY the content."""


def draft_content(llm: LLMClient, brief: str, item: dict, feedback: str = ""):
    user = f"Brief: {brief}\nContent item: {json.dumps(item)}"
    if feedback:
        user += f"\n\nStakeholder feedback to address:\n{feedback}"
    return llm.complete(DRAFT_SYSTEM, user, max_tokens=700)


# ---------------------------------------------------------------------------
# 4. Simulated stakeholder review
# ---------------------------------------------------------------------------

REVIEW_SYSTEM = """You are a stakeholder (brand/legal/marketing lead) reviewing draft launch
content. Check for: on-brand tone, factual overclaiming, clarity, and
whether it matches the product brief. Respond with ONLY JSON:
{"approved": true/false, "feedback": "specific feedback if rejected, else empty string"}"""


def stakeholder_review(llm: LLMClient, brief: str, item: dict, draft: str):
    user = f"Brief: {brief}\nContent item: {json.dumps(item)}\nDraft:\n{draft}"
    text = llm.complete(REVIEW_SYSTEM, user, max_tokens=400)
    m = re.search(r"\{.*\}", text, re.DOTALL)
    try:
        return json.loads(m.group(0)) if m else {"approved": True, "feedback": ""}
    except Exception:
        return {"approved": True, "feedback": ""}


# ---------------------------------------------------------------------------
# 5. Plan adaptation for repeatedly-rejected items
# ---------------------------------------------------------------------------

ADAPT_SYSTEM = """A content item has been rejected multiple times by stakeholders and isn't
converging. Propose an adapted version of the plan for this item ONLY:
either simplify the topic/scope, or change the channel to something lower-
risk. Respond with ONLY JSON matching the original item schema:
{"id": "...", "type": "...", "channel": "...", "day_offset": <int>, "topic": "..."}"""


def adapt_item(llm: LLMClient, brief: str, item: dict, rejection_history: list):
    user = (f"Brief: {brief}\nOriginal item: {json.dumps(item)}\n"
            f"Rejection feedback history: {json.dumps(rejection_history)}")
    text = llm.complete(ADAPT_SYSTEM, user, max_tokens=400)
    m = re.search(r"\{.*\}", text, re.DOTALL)
    try:
        return json.loads(m.group(0)) if m else item
    except Exception:
        return item


# ---------------------------------------------------------------------------
# 6. Scheduling (mock channel APIs)
# ---------------------------------------------------------------------------

def schedule_content(item: dict, final_draft: str):
    return external_apis.schedule_post(channel=item["channel"], content=final_draft, day_offset=item["day_offset"])


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------

def run_launch(brief: str):
    llm = LLMClient()
    state = load_state()
    if state is None:
        print("[init] No existing launch state — starting new launch")
        research_summary = research_phase(llm, brief)
        calendar = generate_calendar(llm, brief, research_summary)
        state = {
            "brief": brief,
            "research_summary": research_summary,
            "items": {
                item["id"]: {**item, "status": "pending", "draft": "", "revisions": 0,
                             "rejection_history": [], "adapted": False}
                for item in calendar
            },
        }
        save_state(state)
    else:
        print("[resume] Loaded existing launch state")

    print(f"\nResearch summary:\n{state['research_summary']}\n")

    for item_id, item in state["items"].items():
        if item["status"] in ("scheduled", "blocked"):
            print(f"[skip] {item_id} already {item['status']}")
            continue

        print(f"\n--- {item_id} ({item['type']} on {item['channel']}, day {item['day_offset']}) ---")
        item["status"] = "in_progress"

        while True:
            feedback = item["rejection_history"][-1] if item["rejection_history"] else ""
            draft = draft_content(llm, state["brief"], item, feedback)
            item["draft"] = draft
            review = stakeholder_review(llm, state["brief"], item, draft)
            print(f"  draft v{item['revisions'] + 1} -> approved={review['approved']}")

            if review["approved"]:
                result = schedule_content(item, draft)
                item["status"] = "scheduled"
                item["schedule_confirmation"] = result
                print(f"  [scheduled] {result}")
                break

            item["revisions"] += 1
            item["rejection_history"].append(review["feedback"])
            print(f"  [rejected] feedback: {review['feedback']}")

            if item["revisions"] >= MAX_REVISIONS and not item["adapted"]:
                print(f"  [adapt] {item_id} rejected {item['revisions']}x — adapting plan")
                new_spec = adapt_item(llm, state["brief"], item, item["rejection_history"])
                item.update({k: v for k, v in new_spec.items() if k in ("type", "channel", "day_offset", "topic")})
                item["adapted"] = True
                item["revisions"] = 0
                item["rejection_history"] = []
                print(f"  [adapt] new plan: channel={item['channel']}, topic={item['topic']}")
                continue

            if item["revisions"] >= MAX_REVISIONS and item["adapted"]:
                item["status"] = "blocked"
                print(f"  [blocked] {item_id} still failing after adaptation — flagging for human")
                break

        save_state(state)

    print("\n" + "=" * 70)
    print("LAUNCH STATE SUMMARY")
    for item_id, item in state["items"].items():
        print(f"- {item_id}: {item['status']} ({item['type']} / {item['channel']})")

    return state


if __name__ == "__main__":
    brief = (
        "We're launching FocusFlow, a browser extension that blocks distracting sites "
        "using AI-detected work context instead of static blocklists. Target audience: "
        "knowledge workers and students who struggle with focus. Launching in 2 weeks."
    )
    run_launch(brief)
