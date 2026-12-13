# Agentic System — Production-Grade LLM Agent Showcase

Three autonomous agents on **OpenRouter free-tier models only** (enforced in
code — any non-free model id is rejected), with a unified hardening layer,
a Streamlit showcase, and a benchmark harness (deterministic + LLM golden
cases + agent-integration, mock and live) gated in CI.

| Agent | What it does | Persistent state |
|---|---|---|
| 🗂️ **Project Manager** | Plans a goal into tasks, spawns coding/testing/docs sub-agents per session, detects stalls and replans | `memory.json` |
| 🧪 **Data Quality Monitor** | Stats-based anomaly detection (schema drift / null spikes / distribution shift) → tool-using root-cause investigation → **code-enforced guardrails** → incident memory | `incidents.json` |
| 🚀 **Product Launch** | Research → content calendar → draft → stakeholder review loop → adapt-on-rejection → schedule (bounded, never loops forever) | `launch_state.json` |

## Quick start (works offline, zero keys)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,dashboard]"
python -m pytest                      # TDD unit + BDD scenarios + property tests
python -m benchmarks.run_benchmark --mode mock   # benchmark gate (offline)
make demo                             # run all 3 agents in mock mode
make dashboard                        # unified Streamlit showcase :8501
```

With a free key ([openrouter.ai/keys](https://openrouter.ai/keys)):

```bash
cp .env.example .env   # then set OPENROUTER_API_KEY
export OPENROUTER_MODEL=openrouter/free     # auto-selects a $0 model; :free ids also OK
python scripts/check_free_models.py         # verify live free catalog
python -m benchmarks.run_benchmark --mode live --models openrouter/free --fail-under 0.5
```

No key ⇒ deterministic **mock mode** (schema-aware replies labelled `[MOCK]`),
so every demo and CI run works with no network and no spend.

## Architecture

```mermaid
flowchart LR
  UI[Streamlit showcase app.py] --> A[Agents: PM / DQ / Launch]
  A --> P[Prompts as versioned .txt files]
  A --> C[LLMClient: retries·fallbacks·stats]
  C --> OR[OpenRouter :free / openrouter/free]
  C -.->|filter| CAT[Free-model catalog]
  A --> S[Atomic JSON state storage]
  B[Benchmarks: golden cases + scorers] --> C
  B --> A
  T[pytest TDD + BDD + hypothesis] --> A & C & B
```

Key hardening (see `AUDIT.md` for the full findings table):
**free-only enforcement** (`llm/catalog.py:assert_free_model`, also in
`Settings`), retries with exponential backoff+jitter honouring `Retry-After`,
free-model fallback chain, per-call token/latency/cost accounting (stats on
the client + in benchmark reports), typed `pydantic` config failing fast,
atomic `tmp+os.replace` state writes, structured JSON logs with secret
redaction, prompts-as-files, guardrails enforced in code (the DQ agent can
never auto-apply a destructive fix even if the model emits one).

## Benchmarks

```bash
python -m benchmarks.run_benchmark --mode mock                # CI gate, ≥90%
python -m benchmarks.run_benchmark --mode live --models openrouter/free,google/gemma-4-31b-it:free --fail-under 0.5
```

Suites: **deterministic** (guardrail matrix, anomaly detection — exact),
**LLM golden cases** (`benchmarks/golden/llm_cases.jsonl`: JSON validity,
schema keys, enums, content checks), **agent integration** (PM init+tick,
DQ sweep + guardrail invariant, launch terminates scheduled/blocked).
Output: `benchmarks/results/latest/{results.jsonl,summary.json,report.md}`
with pass rate, p50 latency per model, tokens and cost ($0 on free tier).
Regression policy lives in `benchmarks/baseline.json` — change it only with
before/after reports in the same PR. Docs: `docs/BENCHMARKING.md` ·
Architecture/decisions: `docs/ARCHITECTURE.md`, `docs/adr/`.

## Tests (TDD + BDD)

```bash
python -m pytest                       # unit/integration (fake transport, no network)
python -m pytest tests/test_bdd_*.py   # Gherkin scenarios in tests/features/
python -m ruff check . && python -m mypy src   # lint + types
make check                             # all of the above + mock benchmark
```

## Layout

```
src/agentic_system/   config · observability · storage (atomic) · prompts/*.txt
                      llm/ (catalog + hardened client) · agents/ (3 agents + mock sources)
app.py                unified Streamlit showcase (3 agents + benchmarks + model catalog)
benchmarks/           golden cases · scorers · runner · baseline
tests/                TDD unit/integration + BDD features + hypothesis properties
project_manager_agent/ data_quality_monitor/ product_launch_agent/   legacy entry-points (shims, still work)
docs/  scripts/  .github/workflows/ci.yml  Dockerfile  Makefile
```

Legacy commands keep working, e.g. `cd project_manager_agent && python agent.py init "…" && python agent.py tick`.

## Configuration

See `.env.example`. Highlights: `OPENROUTER_MODEL` (free only),
`OPENROUTER_FALLBACK_MODELS`, `OPENROUTER_TIMEOUT_S`, `OPENROUTER_MAX_RETRIES`,
`AGENTIC_MOCK=1`, `AGENTIC_STATE_DIR`, `LOG_FORMAT=json|text`. **Never commit `.env`.**

## Contributing / security / license

See `CONTRIBUTING.md` and `SECURITY.md`. Apache-2.0 (existing `LICENSE`).
Machine-generated content (drafts, reports) is unreviewed until a human
approves it — the launch agent's stakeholder loop and the DQ guardrail exist
for exactly that reason.
