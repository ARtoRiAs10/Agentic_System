from benchmarks.run_benchmark import load_llm_cases, run_deterministic, run_llm_cases, summarize


def test_golden_cases_well_formed():
    cases = load_llm_cases()
    assert len(cases) >= 5 and len({c["id"] for c in cases}) == len(cases)
    assert all(c["checks"] for c in cases)


def test_deterministic_suite_all_pass():
    rows = run_deterministic()
    assert rows and all(r["passed"] for r in rows), rows


def test_mock_llm_benchmark_passes():
    rows = run_llm_cases(["openrouter/free"], mock=True)
    scored = [r for r in rows if r["suite"] != "meta"]
    assert scored and all(r["passed"] for r in scored), [r for r in scored if not r["passed"]]
    stats = [r for r in rows if r["case"] == "__stats__"][0]["stats"]
    assert stats["calls"] == len(scored) and stats["cost_usd"] == 0.0


def test_summarize_math():
    rows = [
        {"suite": "x", "model": "m", "passed": True, "score": 1.0, "latency_ms": 10},
        {"suite": "x", "model": "m", "passed": False, "score": 0.5, "latency_ms": 30},
    ]
    s = summarize(rows)
    assert s["total"] == 2 and s["passed"] == 1 and s["pass_rate"] == 0.5
    assert s["by_model"]["m"]["latency_ms_p50"] == 20.0  # median(10,30)


def test_summarize_empty():
    assert summarize([])["pass_rate"] == 0.0
