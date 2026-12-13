"""Unified Streamlit showcase for all three agents + benchmarks.

Run:  pip install -e ".[dashboard]" && streamlit run app.py
In-process agent calls (no fragile subprocess/cwd coupling). State lives in
data/state/ (gitignored); mock mode needs no API key.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))
sys.path.insert(0, str(Path(__file__).parent))

import streamlit as st  # noqa: E402

from agentic_system.config import Settings  # noqa: E402
from agentic_system.llm import LLMClient, fetch_free_models  # noqa: E402

st.set_page_config(page_title="Agentic System Showcase", layout="wide")
st.title("🤖 Agentic System — free-tier LLM agent showcase")
settings = Settings.from_env()
STATE = settings.state_dir
STATE.mkdir(parents=True, exist_ok=True)
st.caption(
    f"Model: `{settings.model}` · mode: **{'MOCK (no key)' if settings.is_mock else 'LIVE'}** "
    "· free models only · state: `data/state/`"
)

tab_pm, tab_dq, tab_launch, tab_bench, tab_models = st.tabs(
    ["🗂️ Project Manager", "🧪 Data Quality", "🚀 Product Launch", "📊 Benchmarks", "🆓 Free Models"]
)
llm = LLMClient(model=settings.model, fallback_models=settings.fallback_models, mock=settings.mock or None)

with tab_pm:
    from agentic_system.agents import ProjectManager

    pm = ProjectManager(llm, STATE / "memory.json")
    goal = st.text_input("New project goal", "Build a customer feedback widget")
    c1, c2 = st.columns(2)
    if c1.button("Init project", key="pm-init"):
        pm.init_project(goal)
    if c2.button("Run session (tick)", key="pm-tick"):
        if (STATE / "memory.json").exists():
            pm.tick()
        else:
            st.error("Init a project first.")
    if (STATE / "memory.json").exists():
        mem = json.loads((STATE / "memory.json").read_text())
        st.subheader(f"Goal: {mem['goal']}")
        cols = st.columns(4)
        for col, s in zip(cols, ["pending", "in_progress", "blocked", "done"], strict=True):
            col.metric(s, sum(1 for t in mem["tasks"] if t["status"] == s))
        st.dataframe(mem["tasks"], use_container_width=True)
        if mem.get("status_reports"):
            st.markdown(mem["status_reports"][-1]["report"])

with tab_dq:
    from agentic_system.agents import DataQualityMonitor

    if st.button("Run monitoring sweep", key="dq-run"):
        DataQualityMonitor(llm, STATE / "incidents.json").run()
    path = STATE / "incidents.json"
    if path.exists():
        inc = json.loads(path.read_text())
        c1, c2, c3 = st.columns(3)
        c1.metric("Incidents", len(inc))
        c2.metric("Auto-applied", sum(i["application_status"] == "auto_applied" for i in inc))
        c3.metric("Held for review", sum(i["application_status"] == "held_for_human_review" for i in inc))
        if inc:
            st.dataframe(inc, use_container_width=True)

with tab_launch:
    from agentic_system.agents import ProductLaunchAgent

    brief = st.text_area("Launch brief", "Launch FocusFlow, a context-aware focus browser extension.")
    c1, c2 = st.columns(2)
    if c1.button("Run / resume launch", key="pl-run"):
        ProductLaunchAgent(llm, STATE / "launch_state.json").run_launch(brief)
    if c2.button("Reset launch", key="pl-reset") and (STATE / "launch_state.json").exists():
        (STATE / "launch_state.json").unlink()
    path = STATE / "launch_state.json"
    if path.exists():
        state = json.loads(path.read_text())
        st.info(state["research_summary"])
        st.dataframe(list(state["items"].values()), use_container_width=True)

with tab_bench:
    st.write("Deterministic + LLM golden-case + agent-integration results.")
    selected = st.selectbox("Mode", ["mock (offline, CI gate)", "live (free OpenRouter models)"])
    if st.button("Run benchmark", key="bench-run"):
        from benchmarks.run_benchmark import run_deterministic, run_llm_cases, summarize, write_report

        live = selected.startswith("live")
        rows = run_deterministic() + run_llm_cases([settings.model], mock=not live)
        s = summarize(rows)
        write_report(rows, s, Path("benchmarks/results/latest"))
        st.session_state["bench"] = s
    s = st.session_state.get("bench")
    if s is None and Path("benchmarks/results/latest/summary.json").exists():
        s = json.loads(Path("benchmarks/results/latest/summary.json").read_text())
    if s:
        st.metric("Pass rate", f"{s['pass_rate']:.0%}", f"{s['passed']}/{s['total']} cases")
        st.table(s["by_model"])
    else:
        st.info("No results yet — run the benchmark (mock works offline).")

with tab_models:
    st.write("Live zero-priced OpenRouter catalog (free-tier only).")
    if st.button("Fetch free models", key="cat-fetch"):
        try:
            st.session_state["free"] = fetch_free_models(settings.openrouter_api_key)
        except Exception as e:  # noqa: BLE001 - surface in UI for the demo
            st.error(f"Catalog fetch failed: {e}")
    free = st.session_state.get("free", [])
    if free:
        st.dataframe(
            [
                {
                    "model": m.id,
                    "context": m.context_length,
                    "tools": m.supports_tools,
                    "json": m.supports_json,
                }
                for m in free
            ],
            use_container_width=True,
        )
    st.caption(os.getenv("AGENTIC_TAB", "") or "Tip: legacy dashboards preselect a tab via AGENTIC_TAB env.")
