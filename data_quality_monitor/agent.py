"""
Autonomous Data Quality Monitoring Agent
===========================================
Continuously checks warehouse tables for anomalies (schema drift, null
spikes, distribution shifts), autonomously investigates root causes by
querying mock upstream pipeline logs and recent code changes, proposes/
applies fixes within pre-approved guardrails, logs incidents to a persistent
memory store (incidents.json), and references past incidents to speed up
future diagnosis of similar issues.

Run:
    export OPENROUTER_API_KEY=sk-or-v1-...   # optional, omit for mock mode (free key: https://openrouter.ai/keys)
    python agent.py
"""

import json
import os
import re
import datetime
from llm_client import LLMClient
import warehouse_source

INCIDENTS_PATH = "incidents.json"


# ---------------------------------------------------------------------------
# Persistent incident memory store
# ---------------------------------------------------------------------------

def load_incidents():
    if not os.path.exists(INCIDENTS_PATH):
        return []
    with open(INCIDENTS_PATH) as f:
        return json.load(f)


def save_incidents(incidents):
    with open(INCIDENTS_PATH, "w") as f:
        json.dump(incidents, f, indent=2)


def find_similar_past_incidents(incidents, table: str, anomaly_type: str):
    return [i for i in incidents if i["table"] == table and i["anomaly_type"] == anomaly_type]


# ---------------------------------------------------------------------------
# 1. Anomaly detection (pure stats, no LLM needed here)
# ---------------------------------------------------------------------------

def detect_anomalies(table: str):
    stats = warehouse_source.get_table_stats(table)
    baseline = warehouse_source.get_baseline_stats(table)
    anomalies = []

    for col, cur in stats["columns"].items():
        base = baseline["columns"].get(col)
        if base is None:
            anomalies.append({"type": "schema_drift", "column": col, "detail": "new column not in baseline schema"})
            continue
        if cur["dtype"] != base["dtype"]:
            anomalies.append({"type": "schema_drift", "column": col,
                               "detail": f"dtype changed {base['dtype']} -> {cur['dtype']}"})
        null_delta = cur["null_rate"] - base["null_rate"]
        if null_delta > 0.15:
            anomalies.append({"type": "null_spike", "column": col,
                               "detail": f"null_rate {base['null_rate']:.2%} -> {cur['null_rate']:.2%}"})
        if base.get("mean") is not None and cur.get("mean") is not None and base["mean"] != 0:
            pct_shift = abs(cur["mean"] - base["mean"]) / abs(base["mean"])
            if pct_shift > 0.4:
                anomalies.append({"type": "distribution_shift", "column": col,
                                   "detail": f"mean shifted {pct_shift:.0%} ({base['mean']} -> {cur['mean']})"})
    return anomalies


# ---------------------------------------------------------------------------
# 2. Root-cause investigation tools
# ---------------------------------------------------------------------------

TOOLS = [
    {"name": "get_pipeline_logs", "description": "Get recent ETL pipeline run logs for a table.",
     "input_schema": {"type": "object", "properties": {"table": {"type": "string"}}, "required": ["table"]}},
    {"name": "get_recent_code_changes", "description": "Get recent git commits touching the pipeline code for a table.",
     "input_schema": {"type": "object", "properties": {"table": {"type": "string"}}, "required": ["table"]}},
    {
        "name": "propose_fix",
        "description": "Propose a fix. Only fix_type values in the pre-approved guardrail list can be auto-applied; "
                        "anything else will be logged for human review instead of applied.",
        "input_schema": {
            "type": "object",
            "properties": {
                "fix_type": {"type": "string", "enum": ["backfill_nulls", "alert_only", "revert_last_deploy", "manual_investigation_required"]},
                "description": {"type": "string"},
            },
            "required": ["fix_type", "description"],
        },
    },
]

# Guardrail: only these fix types may be auto-applied without a human approving
AUTO_APPLY_ALLOWED = {"backfill_nulls", "alert_only"}

ROOT_CAUSE_SYSTEM = """You are a Data Quality investigation agent. An anomaly was detected in a
warehouse table. Investigate the root cause using get_pipeline_logs and
get_recent_code_changes. You may also be given similar PAST INCIDENTS to
speed up diagnosis — use them if relevant. Once you understand the likely
cause, call propose_fix exactly once with the most appropriate fix_type and a
clear description of both the root cause and the fix."""


def investigate(llm: LLMClient, table: str, anomaly: dict, past_incidents_context: str):
    proposal = {}

    def executor(name, tool_input):
        if name == "get_pipeline_logs":
            return warehouse_source.get_pipeline_logs(tool_input.get("table", table))
        if name == "get_recent_code_changes":
            return warehouse_source.get_recent_code_changes(tool_input.get("table", table))
        if name == "propose_fix":
            proposal["fix"] = tool_input
            return "fix proposal recorded"
        return "unknown tool"

    user = (f"Table: {table}\nAnomaly: {json.dumps(anomaly)}\n\n"
            f"Similar past incidents:\n{past_incidents_context or '(none found)'}")
    final_text, transcript = llm.run_tool_loop(ROOT_CAUSE_SYSTEM, user, TOOLS, executor, max_turns=5)

    fix = proposal.get("fix", {"fix_type": "manual_investigation_required", "description": "Agent did not produce a fix proposal."})
    return fix, transcript


# ---------------------------------------------------------------------------
# 3. Guardrailed fix application
# ---------------------------------------------------------------------------

def apply_fix_if_allowed(fix: dict, table: str, anomaly: dict):
    fix_type = fix.get("fix_type")
    if fix_type in AUTO_APPLY_ALLOWED:
        warehouse_source.apply_fix(table, fix_type, anomaly)
        return "auto_applied"
    return "held_for_human_review"


# ---------------------------------------------------------------------------
# Orchestration: monitor loop
# ---------------------------------------------------------------------------

def monitor_table(table: str):
    llm = LLMClient()
    incidents = load_incidents()

    print(f"\n=== Checking table: {table} ===")
    anomalies = detect_anomalies(table)
    if not anomalies:
        print("  No anomalies detected.")
        return

    for anomaly in anomalies:
        print(f"  [detected] {anomaly['type']} on column '{anomaly['column']}': {anomaly['detail']}")

        similar = find_similar_past_incidents(incidents, table, anomaly["type"])
        past_context = "\n".join(
            f"- {i['date']} col={i['column']}: root_cause_fix={i['fix']['fix_type']} ({i['fix']['description']})"
            for i in similar
        )
        if similar:
            print(f"  [memory] Found {len(similar)} similar past incident(s) on this table/anomaly type — using as context")

        fix, transcript = investigate(llm, table, anomaly, past_context)
        print(f"  [investigation] tool calls: {[t['tool'] for t in transcript]}")
        print(f"  [proposed fix] {fix['fix_type']}: {fix['description']}")

        application_status = apply_fix_if_allowed(fix, table, anomaly)
        print(f"  [guardrail] {application_status}")

        incident = {
            "date": datetime.date.today().isoformat(),
            "table": table,
            "anomaly_type": anomaly["type"],
            "column": anomaly["column"],
            "detail": anomaly["detail"],
            "fix": fix,
            "application_status": application_status,
            "similar_past_incidents_used": len(similar),
        }
        incidents.append(incident)

    save_incidents(incidents)
    print(f"  [memory] {len(incidents)} total incidents logged to {INCIDENTS_PATH}")


if __name__ == "__main__":
    for table in warehouse_source.MONITORED_TABLES:
        monitor_table(table)
