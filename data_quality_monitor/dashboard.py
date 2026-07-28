"""
Streamlit dashboard for the Data Quality Monitoring Agent.

Run:
    python agent.py              # generates/updates incidents.json
    streamlit run dashboard.py
"""

import json
import os
import subprocess
import streamlit as st
import pandas as pd
import plotly.express as px
import warehouse_source

st.set_page_config(page_title="Data Quality Monitor", layout="wide")
st.title("🧪 Data Quality Monitoring Dashboard")

INCIDENTS_PATH = "incidents.json"

with st.sidebar:
    st.header("Run")
    if st.button("Run monitoring sweep"):
        with st.spinner("Detecting anomalies, investigating root causes..."):
            proc = subprocess.run(["python3", "agent.py"], capture_output=True, text=True)
        if proc.returncode != 0:
            st.error(proc.stderr[-2000:])
        else:
            st.success("Sweep complete.")

if not os.path.exists(INCIDENTS_PATH):
    st.info("No incidents.json yet — click **Run monitoring sweep** in the sidebar, "
            "or run `python agent.py` from the command line first.")
    st.stop()

with open(INCIDENTS_PATH) as f:
    incidents = json.load(f)

col1, col2, col3 = st.columns(3)
col1.metric("Total incidents logged", len(incidents))
col2.metric("Auto-applied fixes", sum(1 for i in incidents if i["application_status"] == "auto_applied"))
col3.metric("Held for human review", sum(1 for i in incidents if i["application_status"] == "held_for_human_review"))

if incidents:
    df = pd.DataFrame(incidents)
    c1, c2 = st.columns(2)
    with c1:
        type_counts = df["anomaly_type"].value_counts().reset_index()
        type_counts.columns = ["anomaly_type", "count"]
        fig = px.bar(type_counts, x="anomaly_type", y="count", title="Incidents by anomaly type")
        st.plotly_chart(fig, use_container_width=True)
    with c2:
        status_counts = df["application_status"].value_counts().reset_index()
        status_counts.columns = ["status", "count"]
        fig2 = px.pie(status_counts, names="status", values="count",
                       title="Fix application outcome (guardrail check)")
        st.plotly_chart(fig2, use_container_width=True)

    st.subheader("Incident log")
    st.dataframe(df[["date", "table", "anomaly_type", "column", "detail", "application_status",
                      "similar_past_incidents_used"]], use_container_width=True, hide_index=True)

st.subheader("Current table stats vs baseline")
for table in warehouse_source.MONITORED_TABLES:
    current = warehouse_source.get_table_stats(table)["columns"]
    baseline = warehouse_source.get_baseline_stats(table)["columns"]
    rows = []
    for col, cur in current.items():
        base = baseline.get(col, {})
        rows.append({"column": col, "baseline_null_rate": base.get("null_rate", 0),
                     "current_null_rate": cur.get("null_rate", 0),
                     "baseline_dtype": base.get("dtype", "?"), "current_dtype": cur.get("dtype", "?")})
    stat_df = pd.DataFrame(rows)
    st.write(f"**{table}**")
    melt_df = stat_df.melt(id_vars=["column"], value_vars=["baseline_null_rate", "current_null_rate"],
                            var_name="period", value_name="null_rate")
    fig3 = px.bar(melt_df, x="column", y="null_rate", color="period", barmode="group",
                  title=f"{table}: null rate baseline vs current")
    st.plotly_chart(fig3, use_container_width=True)
    st.dataframe(stat_df, use_container_width=True, hide_index=True)
