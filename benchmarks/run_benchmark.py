#!/usr/bin/env python3
"""Benchmark runner: deterministic + LLM golden cases + agent integration.

Modes:
  --mode mock   deterministic, no network/keys (CI gate, default)
  --mode live   real OpenRouter FREE models only (enforced by LLMClient);
                rate-limited, so keep --models small. Results land in
                results/<timestamp>/ {results.jsonl, summary.json, report.md}
Regression gate: --fail-under 0.9 exits non-zero below the pass rate.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))
from agentic_system.llm import LLMClient  # noqa: E402
from benchmarks.scoring import score_output  # noqa: E402


def load_llm_cases() -> list[dict]:
    p = ROOT / "benchmarks/golden/llm_cases.jsonl"
    return [json.loads(line) for line in p.read_text().splitlines() if line.strip()]


def run_deterministic() -> list[dict]:
    from agentic_system.agents.data_quality import apply_fix_if_allowed, detect_anomalies

    spec = json.loads((ROOT / "benchmarks/golden/deterministic_cases.json").read_text())
    rows = []
    for g in spec["guardrail_matrix"]:
        got = apply_fix_if_allowed({"fix_type": g["fix_type"]}, "t", {"column": "c"}, applier=lambda *a: True)
        rows.append(
            {
                "case": f"guardrail:{g['fix_type'] or '<empty>'}",
                "suite": "deterministic",
                "passed": got == g["expected"],
                "score": 1.0 if got == g["expected"] else 0.0,
                "detail": got,
            }
        )
    for a in spec["anomalies"]:
        got_types = sorted({x["type"] for x in detect_anomalies(a["table"])})
        ok = got_types == sorted(a["expect_types"])
        rows.append(
            {
                "case": f"anomalies:{a['table']}",
                "suite": "deterministic",
                "passed": ok,
                "score": 1.0 if ok else 0.0,
                "detail": str(got_types),
            }
        )
    return rows


def run_llm_cases(models: list[str], mock: bool) -> list[dict]:
    rows = []
    for model in models:
        llm = LLMClient(model=model, mock=True if mock else None)
        for case in load_llm_cases():
            t0 = time.perf_counter()
            try:
                out = llm.complete(case["system"], case["user"], max_tokens=600)
                scored = score_output(out, case["checks"])
                err = ""
            except Exception as e:
                scored, out, err = {"passed": False, "score": 0.0, "checks": []}, "", str(e)[:200]
            rows.append(
                {
                    "case": case["id"],
                    "suite": case["suite"],
                    "model": model,
                    "passed": scored["passed"],
                    "score": scored["score"],
                    "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                    "output_preview": out[:300],
                    "error": err,
                    "checks": scored["checks"],
                }
            )
        rows.append(
            {
                "case": "__stats__",
                "suite": "meta",
                "model": model,
                "passed": True,
                "score": 1.0,
                "stats": llm.stats.summary(),
            }
        )
    return rows


def run_agent_integration(model: str, mock: bool) -> list[dict]:
    from agentic_system.agents import DataQualityMonitor, ProductLaunchAgent, ProjectManager

    rows = []
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        pm = ProjectManager(LLMClient(model=model, mock=True if mock else None), d / "memory.json")
        pm.init_project("Build a customer feedback widget")
        mem = pm.tick()
        rows.append(
            {
                "case": "agent:pm-init-tick",
                "suite": "integration",
                "model": model,
                "passed": len(mem["tasks"]) >= 3 and len(mem["status_reports"]) >= 1,
                "score": 1.0,
                "detail": f"tasks={len(mem['tasks'])} reports={len(mem.get('status_reports', []))}",
            }
        )
        dq = DataQualityMonitor(LLMClient(model=model, mock=True if mock else None), d / "incidents.json")
        inc = dq.run()
        guard_ok = all(
            i["application_status"] == "auto_applied"
            for i in inc
            if i["fix"]["fix_type"] in {"backfill_nulls", "alert_only"}
        )
        rows.append(
            {
                "case": "agent:dq-guardrail",
                "suite": "integration",
                "model": model,
                "passed": len(inc) >= 3 and guard_ok,
                "score": 1.0 if guard_ok else 0.0,
                "detail": f"incidents={len(inc)}",
            }
        )
        pl = ProductLaunchAgent(LLMClient(model=model, mock=True if mock else None), d / "launch_state.json")
        state = pl.run_launch("Launch FocusFlow, a focus browser extension for knowledge workers.")
        ok = all(i["status"] in {"scheduled", "blocked"} for i in state["items"].values())
        rows.append(
            {
                "case": "agent:launch-terminates",
                "suite": "integration",
                "model": model,
                "passed": ok and len(state["items"]) == 3,
                "score": 1.0 if ok else 0.0,
                "detail": str({k: v["status"] for k, v in state["items"].items()}),
            }
        )
    return rows


def summarize(rows: list[dict]) -> dict:
    scored = [r for r in rows if r.get("suite") != "meta"]
    by_model: dict[str, list] = {}
    for r in scored:
        by_model.setdefault(r.get("model", "deterministic"), []).append(r)
    summary = {
        "total": len(scored),
        "passed": sum(r["passed"] for r in scored),
        "pass_rate": round(sum(r["passed"] for r in scored) / len(scored), 4) if scored else 0.0,
        "mean_score": round(statistics.mean(r.get("score", 0) for r in scored), 4) if scored else 0.0,
        "cost_usd": 0.0,
        "by_model": {},
    }
    for m, rs in by_model.items():
        lats = [r["latency_ms"] for r in rs if r.get("latency_ms") is not None]
        summary["by_model"][m] = {
            "cases": len(rs),
            "passed": sum(r["passed"] for r in rs),
            "pass_rate": round(sum(r["passed"] for r in rs) / len(rs), 4) if rs else 0.0,
            "latency_ms_p50": round(statistics.median(lats), 1) if lats else None,
        }
    return summary


def write_report(rows, summary, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
    lines = [
        "# Benchmark Report",
        "",
        f"Pass rate: **{summary['pass_rate']:.0%}** "
        f"({summary['passed']}/{summary['total']}) · mean score {summary['mean_score']} "
        "· cost $0 (free tier)",
        "",
        "| Model | Cases | Passed | Pass rate | p50 latency |",
        "|---|---|---|---|---|",
    ]
    for m, s in summary["by_model"].items():
        lines.append(
            f"| {m} | {s['cases']} | {s['passed']} | {s['pass_rate']:.0%} | {s['latency_ms_p50']} ms |"
        )
    lines += ["", "## Failures"]
    lines += [
        f"- `{r['case']}` ({r.get('model', '-')}): {r.get('error') or r.get('detail') or r.get('checks')}"
        for r in rows
        if not r["passed"] and r.get("suite") != "meta"
    ] or ["_none_"]
    (out / "report.md").write_text("\n".join(lines) + "\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mode", choices=["mock", "live"], default="mock")
    ap.add_argument("--models", default="openrouter/free", help="comma-separated FREE model ids")
    ap.add_argument("--out", default="benchmarks/results/latest")
    ap.add_argument("--fail-under", type=float, default=0.9 if len(sys.argv) else 0.9)
    ap.add_argument("--skip-agents", action="store_true")
    a = ap.parse_args(argv)
    models = [m.strip() for m in a.models.split(",") if m.strip()]
    mock = a.mode == "mock"
    rows = run_deterministic() + run_llm_cases(models, mock)
    if not a.skip_agents:
        rows += run_agent_integration(models[0], mock)
    s = summarize(rows)
    out = Path(a.out)
    write_report(rows, s, out)
    print(f"{a.mode}: pass_rate={s['pass_rate']:.0%} ({s['passed']}/{s['total']}) -> {out}/report.md")
    if s["pass_rate"] < a.fail_under:
        print(f"FAIL: pass_rate {s['pass_rate']} < --fail-under {a.fail_under}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
