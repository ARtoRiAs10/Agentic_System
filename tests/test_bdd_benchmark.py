import pytest
from pytest_bdd import given, scenarios, then, when

from benchmarks.run_benchmark import load_llm_cases, run_deterministic, run_llm_cases

scenarios("features/benchmark.feature")


@pytest.fixture()
def ctx():
    return {}


@given("the golden case file")
def _noop():
    pass


@given("the deterministic golden cases")
def _noop2():
    pass


@given("mock mode")
def _noop3():
    pass


@when("cases are loaded", target_fixture="cases")
def _load():
    return load_llm_cases()


@when("the deterministic suite runs", target_fixture="rows")
def _run():
    return run_deterministic()


@when('LLM golden cases run on "openrouter/free"', target_fixture="rows")
def _run_llm():
    return run_llm_cases(["openrouter/free"], mock=True)


@then("at least 5 unique cases exist")
def _uniq(cases):
    assert len(cases) >= 5 and len({c["id"] for c in cases}) == len(cases)


@then("every case has at least one check")
def _checks(cases):
    assert all(c["checks"] for c in cases)


@then("every scored case passes")
def _passes(rows):
    scored = [r for r in rows if r["suite"] != "meta"]
    assert scored and all(r["passed"] for r in scored)


@then("the recorded cost is 0.0")
def _cost(rows):
    stats = [r for r in rows if r["case"] == "__stats__"][0]["stats"]
    assert stats["cost_usd"] == 0.0


@then("every case passes")
def _every(rows):
    assert rows and all(r["passed"] for r in rows)
