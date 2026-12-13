.PHONY: install lint typecheck test bdd bench-mock bench-live demo dashboard check-models clean
install: pip install -e ".[dev,dashboard]"
lint: python -m ruff check . && python -m ruff format --check .
typecheck: python -m mypy src
test: python -m pytest -q
bdd: python -m pytest tests/test_bdd_free_model.py tests/test_bdd_agents.py tests/test_bdd_benchmark.py -q
bench-mock: python -m benchmarks.run_benchmark --mode mock --fail-under 0.9
bench-live: python -m benchmarks.run_benchmark --mode live --models openrouter/free --fail-under 0.5
check-models: python scripts/check_free_models.py
demo:
	cd /tmp && rm -rf agentic-demo && mkdir agentic-demo && cd agentic-demo && python -m agentic_system.agents.project_manager init "Demo widget" && python -m agentic_system.agents.project_manager tick && python -m agentic_system.agents.data_quality && python -m agentic_system.agents.product_launch
dashboard: streamlit run app.py
check: lint typecheck test bench-mock
clean: find . -name __pycache__ -type d -exec rm -rf {} + 2>/dev/null; rm -rf .pytest_cache .mypy_cache .ruff_cache benchmarks/results/latest
