# Autonomous Multi-Week Project Manager Agent

Persists project state to `memory.json` on disk so it can manage a project
across many separate sessions (e.g. one `tick` per day via cron), spawning
lightweight coding/testing/documentation sub-agents per task, detecting
stalled tasks, and self-correcting by replanning.

## Memory schema (`memory.json`)
```json
{
  "goal": "string",
  "created_at": "iso date",
  "tasks": [
    {"id": "task_1", "title": "...", "type": "coding|testing|documentation",
     "status": "pending|in_progress|blocked|done",
     "attempts": 0, "stall_count": 0, "last_note": "..."}
  ],
  "decisions_log": [{"date": "...", "decision": "...", "reason": "..."}],
  "status_reports": [{"date": "...", "report": "markdown string"}]
}
```

## Self-correction logic
Each `tick`, every active task is worked on by a sub-agent matching its
`type`. If a task's status doesn't change between sessions, `stall_count`
increments; if it doesn't change for `status` either, that also counts. Once
`stall_count >= STALL_THRESHOLD` (3), the task is retired and the PM asks the
LLM to either shrink it or split it into 2 smaller tasks — logged to
`decisions_log` — so the project doesn't get permanently stuck.

## Files
- `agent.py` — memory load/save, planner, sub-agent dispatch, stall detection/replanning, report generation
- `llm_client.py` — shared OpenRouter (OpenAI-compatible) tool-use loop wrapper, defaults to a free model (mock fallback if no API key)

## Setup & run
```bash
pip install -r requirements.txt
export OPENROUTER_API_KEY=sk-or-v1-...   # optional — omit for offline mock mode; get a free key at https://openrouter.ai/keys

python agent.py init "Build a customer feedback widget"   # day 0: create the plan
python agent.py tick                                       # day 1: work a session
python agent.py tick                                       # day 2: work another session
python agent.py report                                     # print latest status report
```
Run `tick` repeatedly (e.g. once/day via cron) to simulate the multi-week
project running autonomously; `memory.json` in this folder is the persistent
state across all of them.

## Visual dashboard (Streamlit)
A dashboard is included (`dashboard.py`) — Kanban board by task status plus a
burndown chart built from the `daily_snapshots` recorded in `memory.json`
each session. Includes sidebar buttons to init a project or run a tick.

```bash
python agent.py init "Build a customer feedback widget"
python agent.py tick
streamlit run dashboard.py
```
Run `tick` a few times first to see a meaningful burndown chart. Then open
the URL streamlit prints (usually http://localhost:8501).
