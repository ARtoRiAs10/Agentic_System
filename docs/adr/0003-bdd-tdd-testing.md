# ADR 0003: TDD + BDD + property tests, offline by default
Decision: unit/integration with fake transport + mock LLM (no network in CI); pytest-bdd Gherkin in `tests/features/` for user-visible behaviour; hypothesis invariants (guardrail never auto-applies unlisted fixes for ANY string; free-check equivalence; storage round-trip). Live tests are benchmark workflow_dispatch only.
