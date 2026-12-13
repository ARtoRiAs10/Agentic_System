# Contributing
Setup: `pip install -e ".[dev,dashboard]"` then `pre-commit install`.
Gates (all must pass): `ruff check .`, `ruff format --check .`, `mypy src`, `pytest -q` (TDD + BDD + properties), `python -m benchmarks.run_benchmark --mode mock`.
Rules: free OpenRouter models only (`:free`/`openrouter/free` — enforced in code); no secrets/`.env`/state files in git; prompts live in `src/agentic_system/prompts/*.txt`; new behaviour needs a failing test FIRST (TDD) and a Gherkin scenario (BDD) for user-visible behaviour; benchmark regressions need before/after reports. Conventional commits: `feat:/fix:/test:/docs:/chore:`.
