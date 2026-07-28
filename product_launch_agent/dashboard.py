"""
Streamlit dashboard for the Product Launch Agent.

Run:
    python agent.py              # generates/updates launch_state.json
    streamlit run dashboard.py
"""

import json
import os
import subprocess
import streamlit as st
import pandas as pd
import plotly.express as px

st.set_page_config(page_title="Product Launch Agent", layout="wide")
st.title("🚀 Product Launch Agent Dashboard")

STATE_PATH = "launch_state.json"

with st.sidebar:
    st.header("Run")
    if st.button("Run / resume launch"):
        with st.spinner("Research -> calendar -> draft -> review -> schedule..."):
            proc = subprocess.run(["python3", "agent.py"], capture_output=True, text=True)
        if proc.returncode != 0:
            st.error(proc.stderr[-2000:])
        else:
            st.success("Done.")
    if st.button("Reset launch state"):
        if os.path.exists(STATE_PATH):
            os.remove(STATE_PATH)
        st.success("launch_state.json deleted — next run starts fresh.")

if not os.path.exists(STATE_PATH):
    st.info("No launch_state.json yet — click **Run / resume launch** in the sidebar, "
            "or run `python agent.py` from the command line first.")
    st.stop()

with open(STATE_PATH) as f:
    state = json.load(f)

items = list(state["items"].values())
status_colors = {"pending": "#7f7f7f", "in_progress": "#1f77b4", "scheduled": "#2ca02c", "blocked": "#d62728"}

col1, col2, col3, col4 = st.columns(4)
col1.metric("Content items", len(items))
col2.metric("Scheduled", sum(1 for i in items if i["status"] == "scheduled"))
col3.metric("Blocked", sum(1 for i in items if i["status"] == "blocked"))
col4.metric("Total revisions", sum(i["revisions"] for i in items))

st.subheader("Research summary")
st.info(state["research_summary"])

st.subheader("Content calendar timeline")
df = pd.DataFrame([{"id": i["id"], "type": i["type"], "channel": i["channel"],
                     "day_offset": i["day_offset"], "status": i["status"], "revisions": i["revisions"]}
                    for i in items])
fig = px.scatter(df, x="day_offset", y="id", color="status", size=[20]*len(df),
                  color_discrete_map=status_colors, hover_data=["type", "channel", "revisions"],
                  title="Content calendar (day offset from launch)")
fig.update_traces(marker=dict(symbol="square", size=22))
st.plotly_chart(fig, use_container_width=True)

fig2 = px.bar(df, x="id", y="revisions", color="status", color_discrete_map=status_colors,
              title="Revisions per item (adaptation kicks in after repeated rejection)")
st.plotly_chart(fig2, use_container_width=True)

st.subheader("Item detail")
for i in items:
    icon = {"scheduled": "✅", "blocked": "🚧", "in_progress": "🔧", "pending": "📋"}[i["status"]]
    with st.expander(f"{icon} {i['id']} — {i['type']} on {i['channel']} (status: {i['status']}, revisions: {i['revisions']})"):
        st.write(f"**Topic:** {i.get('topic', '')}")
        st.write(f"**Adapted:** {i.get('adapted', False)}")
        if i.get("rejection_history"):
            st.write("**Rejection feedback history:**")
            for fb in i["rejection_history"]:
                st.warning(fb)
        if i.get("draft"):
            st.text_area(f"Latest draft — {i['id']}", i["draft"], height=200)
        if i.get("schedule_confirmation"):
            st.success(f"Scheduled: {i['schedule_confirmation']}")
