# Autonomous Data Quality Monitoring Agent

Checks warehouse tables against a baseline for **schema drift**, **null
spikes**, and **distribution shifts** (pure stats, no LLM needed for
detection), then for every anomaly found:

1. Looks up **similar past incidents** from `incidents.json` (persistent
   memory store) for the same table + anomaly type, to speed up diagnosis
2. Investigates root cause using `get_pipeline_logs` and
   `get_recent_code_changes` tools (+ the past-incident context)
3. Proposes a fix via `propose_fix`
4. **Guardrail check in code** (not just prompted): only `fix_type` values in
   `AUTO_APPLY_ALLOWED = {"backfill_nulls", "alert_only"}` get auto-applied;
   anything else (e.g. `revert_last_deploy`) is held for human review
5. Logs the full incident (anomaly, root cause, fix, outcome) to
   `incidents.json` for future reference

## Files
- `agent.py` — anomaly detection, investigation loop, guardrails, incident memory
- `warehouse_source.py` — mock table stats / pipeline logs / git history (swap for real Snowflake/BigQuery/Airflow/GitHub integrations)
- `llm_client.py` — shared OpenRouter (OpenAI-compatible) tool-use loop wrapper, defaults to a free model (mock fallback if no API key)

## Setup & run
```bash
pip install -r requirements.txt
export OPENROUTER_API_KEY=sk-or-v1-...   # optional — omit for offline mock mode; get a free key at https://openrouter.ai/keys
python agent.py
```
The bundled mock data has two pre-baked anomalies (an `amount_usd` null spike
+ mean shift on `orders_fact`, and a dtype change on `users_dim.signup_country`)
so you can see full detection → investigation → guardrailed fix → logging on
first run. Run it again and it will find the incidents it already logged as
"similar past incidents" context for future anomalies on the same columns.

## Visual dashboard (Streamlit)
A dashboard is included (`dashboard.py`) with charts built from plotly/pandas,
including current-vs-baseline null rate comparisons per table/column and an
incident log table. Includes a sidebar button to run a monitoring sweep.

```bash
python agent.py        # generates/updates incidents.json (or use the sidebar button)
streamlit run dashboard.py
```
Then open the URL streamlit prints (usually http://localhost:8501).
