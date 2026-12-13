"""TDD: the three agents' core behaviour (mock LLM, temp state, no network)."""

import json

import pytest

from agentic_system.agents.data_quality import (
    AUTO_APPLY_ALLOWED,
    DataQualityMonitor,
    apply_fix_if_allowed,
    detect_anomalies,
)
from agentic_system.agents.product_launch import ProductLaunchAgent
from agentic_system.agents.project_manager import ProjectManager, safe_json_extract


# ---- Project Manager -----------------------------------------------------
def test_pm_init_creates_valid_tasks(mock_llm, tmp_path):
    pm = ProjectManager(mock_llm, tmp_path / "m.json")
    mem = pm.init_project("Build a feedback widget")
    assert len(mem["tasks"]) >= 3
    assert all(
        t["status"] == "pending" and t["type"] in {"coding", "testing", "documentation"} for t in mem["tasks"]
    )
    assert json.loads((tmp_path / "m.json").read_text())["goal"] == "Build a feedback widget"


def test_pm_init_falls_back_when_llm_garbage(tmp_path):
    class Bad:
        def complete(self, *a, **k):
            return "not json at all"

    mem = ProjectManager(Bad(), tmp_path / "m.json").init_project("x")
    assert len(mem["tasks"]) == 1 and mem["tasks"][0]["title"] == "Task"


def test_pm_tick_progresses_and_reports(mock_llm, tmp_path):
    pm = ProjectManager(mock_llm, tmp_path / "m.json")
    pm.init_project("Demo")
    mem = pm.tick()
    assert mem["status_reports"] and "Status Report" in mem["status_reports"][0]["report"]
    assert mem["daily_snapshots"] and all(t["attempts"] == 1 for t in mem["tasks"])


def test_pm_stall_detection_replans(mock_llm, tmp_path):
    pm = ProjectManager(mock_llm, tmp_path / "m.json")
    mem = {
        "goal": "g",
        "tasks": [
            {
                "id": "task_1",
                "title": "stuck",
                "type": "coding",
                "status": "in_progress",
                "attempts": 3,
                "stall_count": 3,
                "last_note": "",
            }
        ],
        "decisions_log": [],
        "status_reports": [],
        "daily_snapshots": [],
    }
    out = pm.detect_and_correct_stalls(mem)
    assert any("replanned" in d["decision"] for d in out["decisions_log"])
    assert any(t["id"].startswith("task_1_r") for t in out["tasks"])
    assert [t for t in out["tasks"] if t["id"] == "task_1"][0]["status"] == "done"


def test_pm_no_replan_below_threshold(mock_llm, tmp_path):
    pm = ProjectManager(mock_llm, tmp_path / "m.json")
    mem = {
        "goal": "g",
        "tasks": [
            {
                "id": "t",
                "title": "x",
                "type": "coding",
                "status": "pending",
                "attempts": 1,
                "stall_count": 2,
                "last_note": "",
            }
        ],
        "decisions_log": [],
    }
    assert pm.detect_and_correct_stalls(mem)["tasks"][0]["status"] == "pending"


def test_pm_load_missing_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        ProjectManager(state_path=tmp_path / "no.json").load()


def test_pm_report_validates_shape(mock_llm, tmp_path):
    pm = ProjectManager(mock_llm, tmp_path / "m.json")
    with pytest.raises(ValueError):
        pm.generate_status_report({"goal": "g", "tasks": "bad"})


def test_safe_json_extract_defaults():
    assert safe_json_extract("nope", r"\{.*\}", {"x": 1}) == {"x": 1}
    assert safe_json_extract("[1,2", r"\[.*\]", []) == []


# ---- Data Quality --------------------------------------------------------
def test_dq_detects_pre_baked_anomalies():
    assert {a["type"] for a in detect_anomalies("orders_fact")} == {"null_spike", "distribution_shift"}
    assert {a["type"] for a in detect_anomalies("users_dim")} == {"schema_drift"}


def test_dq_no_anomalies_when_current_equals_baseline():
    stats = {"columns": {"c": {"dtype": "float", "null_rate": 0.01, "mean": 10.0}}}
    assert detect_anomalies("t", stats, stats) == []


def test_dq_new_column_is_schema_drift():
    cur = {"columns": {"new": {"dtype": "string", "null_rate": 0.0}}}
    base = {"columns": {}}
    assert detect_anomalies("t", cur, base)[0]["type"] == "schema_drift"


@pytest.mark.parametrize(
    "fix,expected",
    [
        ("backfill_nulls", "auto_applied"),
        ("alert_only", "auto_applied"),
        ("revert_last_deploy", "held_for_human_review"),
        ("manual_investigation_required", "held_for_human_review"),
        ("DROP TABLE", "held_for_human_review"),
        ("", "held_for_human_review"),
    ],
)
def test_dq_guardrail_matrix(fix, expected):
    calls = []
    got = apply_fix_if_allowed({"fix_type": fix}, "t", {"column": "c"}, applier=lambda *a: calls.append(a))
    assert got == expected and bool(calls) == (fix in AUTO_APPLY_ALLOWED)


def test_dq_full_run_persists_and_uses_memory(mock_llm, tmp_path):
    dq = DataQualityMonitor(mock_llm, tmp_path / "i.json")
    inc = dq.run()
    assert len(inc) == 3
    assert json.loads((tmp_path / "i.json").read_text()) == inc
    inc2 = dq.run()  # second sweep: past incidents must be found as context
    assert any(i["similar_past_incidents_used"] > 0 for i in inc2[3:])


# ---- Product Launch ------------------------------------------------------
def test_launch_mock_end_to_end_schedules_all(mock_llm, tmp_path):
    state = ProductLaunchAgent(mock_llm, tmp_path / "l.json").run_launch("Launch FocusFlow")
    assert len(state["items"]) == 3
    assert all(i["status"] == "scheduled" and i["schedule_confirmation"] for i in state["items"].values())


def test_launch_resume_skips_completed(mock_llm, tmp_path):
    agent = ProductLaunchAgent(mock_llm, tmp_path / "l.json")
    agent.run_launch("Launch FocusFlow")
    again = agent.run_launch("ignored brief")
    assert all(i["status"] == "scheduled" for i in again["items"].values())


class RejectingLLM:
    """Always rejects -> agent must adapt once, then block (never loop)."""

    def __init__(self, inner):
        self.inner = inner

    def complete(self, system, user, max_tokens=0):
        if "reviewing draft" in system.lower() or "stakeholder" in system.lower():
            return '{"approved": false, "feedback": "off-brand"}'
        return self.inner.complete(system, user, max_tokens=max_tokens)


def test_launch_always_rejected_blocks_after_adaptation(mock_llm, tmp_path):
    state = ProductLaunchAgent(RejectingLLM(mock_llm), tmp_path / "l.json").run_launch("Launch X")
    assert all(i["status"] == "blocked" and i["adapted"] for i in state["items"].values())


def test_launch_unparseable_review_does_not_approve(tmp_path):
    class Bad:
        def complete(self, system, user, max_tokens=0):
            return "garbage"

    agent = ProductLaunchAgent(Bad(), tmp_path / "l.json")
    agent.llm = Bad()
    # research/calendar fall back gracefully; review must fail safe (behind Bad complete)
    r = agent.stakeholder_review("b", {"id": "1"}, "draft")
    assert r["approved"] is False


def test_launch_calendar_fallback_shape(mock_llm, tmp_path):
    cal = ProductLaunchAgent(mock_llm, tmp_path / "l.json").generate_calendar("brief", "summary")
    assert [c["type"] for c in cal] == ["blog", "social", "email"]
