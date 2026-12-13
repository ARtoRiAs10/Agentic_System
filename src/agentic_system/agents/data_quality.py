"""Data Quality Monitoring agent: stats detection -> LLM root-cause (tools)
-> code-enforced guardrail -> persistent incident memory."""

from __future__ import annotations

import datetime
from pathlib import Path

from agentic_system.agents import warehouse_source
from agentic_system.llm.client import LLMClient
from agentic_system.prompts import load_prompt
from agentic_system.storage import load_json, save_json_atomic

AUTO_APPLY_ALLOWED = {"backfill_nulls", "alert_only"}
TOOLS = [
    {
        "name": "get_pipeline_logs",
        "description": "Get recent ETL pipeline run logs for a table.",
        "input_schema": {
            "type": "object",
            "properties": {"table": {"type": "string"}},
            "required": ["table"],
        },
    },
    {
        "name": "get_recent_code_changes",
        "description": "Get recent git commits touching the pipeline code for a table.",
        "input_schema": {
            "type": "object",
            "properties": {"table": {"type": "string"}},
            "required": ["table"],
        },
    },
    {
        "name": "propose_fix",
        "description": (
            "Propose a fix. Only pre-approved fix_types auto-apply; others are held for human review."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "fix_type": {
                    "type": "string",
                    "enum": [
                        "backfill_nulls",
                        "alert_only",
                        "revert_last_deploy",
                        "manual_investigation_required",
                    ],
                },
                "description": {"type": "string"},
            },
            "required": ["fix_type", "description"],
        },
    },
]


def detect_anomalies(table: str, stats: dict | None = None, baseline: dict | None = None) -> list[dict]:
    stats = stats or warehouse_source.get_table_stats(table)
    baseline = baseline or warehouse_source.get_baseline_stats(table)
    out = []
    for col, cur in stats["columns"].items():
        base = baseline["columns"].get(col)
        if base is None:
            out.append({"type": "schema_drift", "column": col, "detail": "new column not in baseline schema"})
            continue
        if cur["dtype"] != base["dtype"]:
            out.append(
                {
                    "type": "schema_drift",
                    "column": col,
                    "detail": f"dtype changed {base['dtype']} -> {cur['dtype']}",
                }
            )
        if cur["null_rate"] - base["null_rate"] > 0.15:
            out.append(
                {
                    "type": "null_spike",
                    "column": col,
                    "detail": f"null_rate {base['null_rate']:.2%} -> {cur['null_rate']:.2%}",
                }
            )
        if base.get("mean") and cur.get("mean") is not None:
            shift = abs(cur["mean"] - base["mean"]) / abs(base["mean"])
            if shift > 0.4:
                out.append(
                    {
                        "type": "distribution_shift",
                        "column": col,
                        "detail": f"mean shifted {shift:.0%} ({base['mean']} -> {cur['mean']})",
                    }
                )
    return out


def apply_fix_if_allowed(fix: dict, table: str, anomaly: dict, applier=warehouse_source.apply_fix) -> str:
    """Guardrail enforced in CODE, never by prompt: destructive fix types
    can never auto-apply even if the model emits them."""
    if fix.get("fix_type") in AUTO_APPLY_ALLOWED:
        applier(table, fix["fix_type"], anomaly)
        return "auto_applied"
    return "held_for_human_review"


class DataQualityMonitor:
    def __init__(
        self, llm: LLMClient | None = None, state_path: Path | str = "incidents.json", source=warehouse_source
    ):
        self.llm, self.state_path, self.source = llm or LLMClient(), Path(state_path), source

    def load_incidents(self) -> list:
        return load_json(self.state_path, [])

    def save_incidents(self, inc: list) -> None:
        save_json_atomic(self.state_path, inc)

    @staticmethod
    def find_similar(incidents, table, anomaly_type):
        return [i for i in incidents if i.get("table") == table and i.get("anomaly_type") == anomaly_type]

    def investigate(self, table, anomaly, past_context: str) -> tuple[dict, list]:
        proposal: dict = {}

        def executor(name, inp):
            if name == "get_pipeline_logs":
                return self.source.get_pipeline_logs(inp.get("table", table))
            if name == "get_recent_code_changes":
                return self.source.get_recent_code_changes(inp.get("table", table))
            if name == "propose_fix":
                proposal["fix"] = inp
                return "fix proposal recorded"
            return "unknown tool"

        import json

        user = (
            f"Table: {table}\nAnomaly: {json.dumps(anomaly)}\n\n"
            f"Similar past incidents:\n{past_context or '(none found)'}"
        )
        _, transcript = self.llm.run_tool_loop(
            load_prompt("dq_root_cause"), user, TOOLS, executor, max_turns=5
        )
        return proposal.get(
            "fix",
            {
                "fix_type": "manual_investigation_required",
                "description": "Agent did not produce a fix proposal.",
            },
        ), transcript

    def monitor_table(self, table: str, incidents: list | None = None) -> tuple[list, list]:
        incidents = self.load_incidents() if incidents is None else incidents
        new: list[dict] = []
        for anomaly in detect_anomalies(table):
            similar = self.find_similar(incidents + new, table, anomaly["type"])
            ctx = "\n".join(
                f"- {i['date']} col={i['column']}: {i['fix']['fix_type']} ({i['fix']['description']})"
                for i in similar
            )
            fix, _ = self.investigate(table, anomaly, ctx)
            incident = {
                "date": datetime.date.today().isoformat(),
                "table": table,
                "anomaly_type": anomaly["type"],
                "column": anomaly["column"],
                "detail": anomaly["detail"],
                "fix": fix,
                "application_status": apply_fix_if_allowed(fix, table, anomaly),
                "similar_past_incidents_used": len(similar),
            }
            new.append(incident)
            print(f"  [{anomaly['type']}] {table}.{anomaly['column']} -> {incident['application_status']}")
        return incidents + new, new

    def run(self) -> list:
        incidents = self.load_incidents()
        for table in self.source.MONITORED_TABLES:
            incidents, _ = self.monitor_table(table, incidents)
            self.save_incidents(incidents)
        return incidents


def main(argv=None) -> int:
    DataQualityMonitor().run()
    return 0
