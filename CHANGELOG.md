# Changelog
## 1.0.0 — production-grade upgrade
### Added
- Unified `src/agentic_system/` package: hardened free-only OpenRouter client (retries/fallbacks/token+cost stats), typed config, atomic storage, structured redacted logging, prompts-as-files.
- Benchmark harness (deterministic + LLM golden + agent-integration; mock/live; markdown/json reports; regression gate) and live free-catalog checker.
- Unified Streamlit showcase `app.py`; Docker + Makefile + GitHub CI (lint/types/tests/mock-benchmark) + Dependabot + pre-commit.
- Tests: TDD unit/integration (fake transport), BDD Gherkin scenarios (`tests/features/`), hypothesis property tests (guardrail + free-model invariants, storage round-trip).
### Changed
- Default model `meta-llama/llama-3.3-70b-instruct:free` (expired from free catalog) → `openrouter/free`.
- Triplicated `llm_client.py`/dashboards/agents collapsed to one implementation; legacy folders are shims with unchanged CLIs.
- Launch reviewer: unparseable output now fails safe (reject→revise/block) instead of silently approving.
- Runtime state files (`memory/incidents/launch_state.json`) untracked (gitignored); regenerate via agents.
### Fixed
- Mock mode now returns schema-valid JSON/tool proposals, so offline demos exercise real agent logic.
- Fixed non-ASCII `X-Title` header crashing live `requests` calls (latin-1); found by live free-tier smoke, covered by regression test.
