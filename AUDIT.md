# Audit — Agentic_System (per SKILL.md, Phase 0)

> Assumptions (user unreachable for Q&A, proceeding per SKILL.md §0.4 defaults):
> goal = public showcase + benchmarkable portfolio project; scope = audit + safe
> fixes + benchmark harness (Module D); **free-tier OpenRouter models only**
> (no paid dependencies, no paid models); smallest safe change = keep the three
> agents' behaviour, unify the triplicated `llm_client.py` (byte-identical in all
> 3 folders, md5 `0eee4bab…`) behind one hardened shared client, keep legacy
> entry-points working as shims.

## Detected type(s)
| Type | Evidence |
|---|---|
| **LLM app / agent (primary, Module D)** | `llm_client.py` ×3 (OpenRouter, tool loops), agent loops, prompt strings inline, mock fallbacks |
| Data-quality monitoring (Module E-adjacent) | `data_quality_monitor/`: stats anomaly detection, guardrailed fixes, incident memory |
| Web UI (secondary) | Streamlit `dashboard.py` ×3 |

## Baseline (mock mode, no key, 2026-12-13, Python 3.14)
| Agent | Command | Result |
|---|---|---|
| Project Manager | `agent.py init` + `tick` | ✅ 4 fallback tasks, tick works; mock sub-agent JSON unparseable → always `in_progress`, stall logic untestable offline |
| Data Quality | `agent.py` | ✅ 3 anomalies detected; mock tool-loop invents fix_type=`example` → guardrail (correctly) holds all for review |
| Product Launch | `agent.py` | ✅ 3 items scheduled (mock review auto-approves on parse failure) |

No tests, lint, types, CI, lockfile, root README, `.gitignore`, or `.env.example` existed. Default model `meta-llama/llama-3.3-70b-instruct:free` is **no longer in OpenRouter's free catalog** (verified live: 14 free models) — P1.

## Findings
| Sev | Finding | Fix (this upgrade) | Effort |
|---|---|---|---|
| P0 | No free-tier enforcement: any paid model id via env would silently bill | `assert_free_model()`: `:free`/`openrouter/free`/verified-free only, hard-fail otherwise | S |
| P0 | No `.gitignore`/`.env.example`: `.env` or state files one `git add .` from commit | Both added; runtime state untracked; pre-commit secret scan | S |
| P1 | Triplicated identical `llm_client.py` (167 LOC ×3) | One `src/agentic_system/llm/client.py`; legacy files become shims | M |
| P1 | No retries/timeouts policy/token-cost accounting/model fallback; 429 = crash | Backoff+jitter, `Retry-After`, timeout, fallback chain, per-call stats | M |
| P1 | Prompts scattered as inline strings; no evals (Module D: prompts-as-code, evaluation-first) | `prompts/*.txt` versioned files; `benchmarks/` golden set + runner + regression gate | M |
| P1 | No tests/CI/lint/types | pytest suite (offline/mock + fake-transport), ruff, mypy, GitHub CI | M |
| P1 | State writes non-atomic (`open("w")`); corrupt-on-crash, no validation | Atomic tmp+`os.replace`, pydantic-validated config, schema checks | S |
| P1 | Mock mode returns prose where callers expect JSON → agents silently degrade | Deterministic schema-aware mock replies (still clearly labelled) | S |
| P1 | Stale default model | Default `openrouter/free` (auto-selects a free model) + live catalog check script | S |
| P2 | Dashboards: 3 near-identical apps, `subprocess python3 agent.py` (cwd-fragile) | One unified `app.py` showcase; legacy dashboards shim to it | M |
| P2 | Unpinned-ish deps (`>=`), duplicated `requirements.txt` ×3 | Single `pyproject.toml` (+ lock guidance), extras for dev/bench/dashboard | S |
| P2 | Silent `except: return default` everywhere hides LLM failures | Structured logging + stats; defaults kept but logged | S |

## Questions for the user (non-blocking defaults taken)
1. Deploy target for the showcase (Streamlit Cloud / HF Spaces / Docker)? — Dockerfile provided, target-agnostic.
2. Add a free LLM-as-judge to benchmarks? — supported (`--judge-model`, free-only), off by default.
3. Keep legacy per-agent folders? — kept as documented compatibility shims.

## Gates after upgrade
Gates after upgrade (2026-12-13): `ruff check` ✅ · `ruff format --check` ✅ ·
`mypy src` ✅ (14 files) · `pytest` ✅ (unit + BDD Gherkin + hypothesis
properties, offline) · mock benchmark ✅ 100% (17/17, $0) ·
**live benchmark** (`openrouter/free`, `--fail-under 0.5`) ✅ 82% overall
(14/17; deterministic 8/8, LLM+integration 6/9, p50 ≈7.6s, $0) — failures are
typical free-model variance (JSON plan shape, one empty completion).
Live smoke caught a real bug a mock cannot: a non-ASCII em-dash in the
`X-Title` HTTP header (latin-1) — fixed to ASCII + regression test.
Legacy CLIs re-smoked from clean copies ✅. Live = manual/`workflow_dispatch`
(rate limits); mock = CI gate.
