"""
Streamlit dashboard for the Autonomous Project Manager Agent.

Run:
    python agent.py init "your goal"
    python agent.py tick        # run this multiple times to build history
    streamlit run dashboard.py
"""

import json
import os
import subprocess
import streamlit as st
import pandas as pd
import plotly.express as px

st.set_page_config(page_title="Project Manager Agent", layout="wide")
st.title("🗂️ Autonomous Project Manager Dashboard")

MEMORY_PATH = "memory.json"

with st.sidebar:
    st.header("Run")
    goal = st.text_input("New project goal (only used for Init)", value="Build a customer feedback widget")
    if st.button("Init new project"):
        proc = subprocess.run(["python3", "agent.py", "init", goal], capture_output=True, text=True)
        st.code(proc.stdout[-1500:] or proc.stderr[-1500:])
    if st.button("Run a session (tick)"):
        with st.spinner("Working sub-agents, checking for stalls..."):
            proc = subprocess.run(["python3", "agent.py", "tick"], capture_output=True, text=True)
        if proc.returncode != 0:
            st.error(proc.stderr[-2000:])
        else:
            st.success("Session complete.")

if not os.path.exists(MEMORY_PATH):
    st.info("No memory.json yet — click **Init new project** in the sidebar, "
            "or run `python agent.py init \"<goal>\"` from the command line first.")
    st.stop()

with open(MEMORY_PATH) as f:
    mem = json.load(f)

st.subheader(f"Goal: {mem['goal']}")

tasks = mem["tasks"]
status_order = ["pending", "in_progress", "blocked", "done"]
col1, col2, col3, col4 = st.columns(4)
counts = {s: sum(1 for t in tasks if t["status"] == s) for s in status_order}
col1.metric("Pending", counts["pending"])
col2.metric("In progress", counts["in_progress"])
col3.metric("Blocked", counts["blocked"])
col4.metric("Done", counts["done"])

# Kanban board
st.subheader("Kanban board")
kcols = st.columns(4)
status_labels = {"pending": "📋 Pending", "in_progress": "🔧 In progress", "blocked": "🚧 Blocked", "done": "✅ Done"}
for i, s in enumerate(status_order):
    with kcols[i]:
        st.markdown(f"**{status_labels[s]}**")
        for t in tasks:
            if t["status"] == s:
                st.markdown(f"""<div style="border:1px solid #444;border-radius:8px;padding:8px;margin-bottom:8px;">
                <b>{t['id']}</b> <span style="opacity:0.6">({t['type']})</span><br/>{t['title']}<br/>
                <small>stall_count={t['stall_count']}, attempts={t['attempts']}</small></div>""",
                            unsafe_allow_html=True)

# Burndown chart
snapshots = mem.get("daily_snapshots", [])
if snapshots:
    st.subheader("Burndown (tasks by status over sessions)")
    rows = []
    for snap in snapshots:
        for s in status_order:
            rows.append({"date": snap["date"], "status": s, "count": snap["status_counts"].get(s, 0)})
    burn_df = pd.DataFrame(rows)
    fig = px.area(burn_df, x="date", y="count", color="status",
                  color_discrete_map={"pending": "#7f7f7f", "in_progress": "#1f77b4",
                                       "blocked": "#d62728", "done": "#2ca02c"},
                  title="Task status over time")
    st.plotly_chart(fig, use_container_width=True)
else:
    st.info("Run more than one `tick` session to see the burndown chart.")

st.subheader("Decisions log (includes self-correction/replanning events)")
st.dataframe(pd.DataFrame(mem["decisions_log"]), use_container_width=True, hide_index=True)

if mem["status_reports"]:
    st.subheader("Latest status report")
    st.markdown(mem["status_reports"][-1]["report"])
