# Autonomous Product Launch Agent

Takes a one-paragraph product launch brief and drives it end-to-end:

1. **Research** — audience + competitor research (mock tools; swap for real search)
2. **Content calendar** — LLM generates exactly 3 items: blog, social, email
3. **Draft** — copywriter-style draft per item
4. **Simulated stakeholder review** — an LLM playing a brand/legal reviewer
   approves or rejects with specific feedback
5. **Revise** — redraft addressing feedback, up to `MAX_REVISIONS` (2) per item
6. **Adapt** — if still rejected after max revisions, the agent asks the LLM
   to adapt the plan for that item (simplify scope or swap channel) and
   resets its revision count once; if it fails *again* after adapting, it's
   marked `blocked` for a human instead of looping forever
7. **Schedule** — approved final drafts are "scheduled" via a mock channel API

## Persistent state (`launch_state.json`)
Tracks the brief, research summary, and per-item: status
(`pending/in_progress/scheduled/blocked`), current draft, revision count,
full rejection-feedback history, and whether it's already been adapted once.
Re-running `python agent.py` resumes from this file rather than starting over
— items already `scheduled` or `blocked` are skipped.

## Files
- `agent.py` — full research → calendar → draft → review → revise/adapt → schedule loop
- `external_apis.py` — mock research + scheduling APIs (swap for real search/Buffer/ESP/CMS APIs)
- `llm_client.py` — shared OpenRouter (OpenAI-compatible) tool-use loop wrapper, defaults to a free model (mock fallback if no API key)

## Setup & run
```bash
pip install -r requirements.txt
export OPENROUTER_API_KEY=sk-or-v1-...   # optional — omit for offline mock mode; get a free key at https://openrouter.ai/keys
python agent.py
```
Edit the `brief` string at the bottom of `agent.py` to launch your own product.
Delete `launch_state.json` to start a fresh launch.

## Visual dashboard (Streamlit)
A dashboard is included (`dashboard.py`) with a content calendar timeline,
revisions-per-item chart, and per-item detail (drafts, rejection feedback,
schedule confirmations). Includes sidebar buttons to run/resume the launch
or reset state.

```bash
python agent.py        # generates/updates launch_state.json (or use the sidebar button)
streamlit run dashboard.py
```
Then open the URL streamlit prints (usually http://localhost:8501).
