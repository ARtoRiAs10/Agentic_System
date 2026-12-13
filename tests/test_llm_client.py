"""TDD: LLM client contract (free-only, retries, fallbacks, stats, tools, mock)."""

import json

import pytest

from agentic_system.llm import LLMClient, LLMError, assert_free_model, is_free_model_id
from tests.conftest import FakeResponse, ok_response

PAID = ["openai/gpt-4o", "anthropic/claude-sonnet-4", "meta-llama/llama-3.3-70b-instruct", ""]


@pytest.mark.parametrize("model", ["openrouter/free", "x/y:free", "meta/muse-ember-1.1:free"])
def test_free_models_accepted(model):
    assert is_free_model_id(model) and assert_free_model(model) == model


@pytest.mark.parametrize("model", PAID)
def test_non_free_models_rejected(model):
    with pytest.raises(ValueError, match="FREE|non-free"):
        assert_free_model(model)
    with pytest.raises(ValueError):
        LLMClient(model=model, api_key="k")


def test_no_key_means_mock(no_key_llm):
    assert no_key_llm.mock is True


def test_forced_mock_without_key(monkeypatch):
    monkeypatch.setenv("AGENTIC_MOCK", "1")
    assert LLMClient(api_key="k").mock is True


def test_mock_returns_valid_plan_json(mock_llm):
    out = mock_llm.complete("Break the project goal into tasks. JSON array", "goal")
    data = json.loads(out)
    assert len(data) == 4 and data[0]["type"] == "coding"


def test_mock_subagent_json(mock_llm):
    r = json.loads(mock_llm.complete("You are a Coding sub-agent", "task"))
    assert r["status"] in {"done", "in_progress", "blocked"} and r["note"]


def test_mock_tool_loop_proposes_guardrail_safe_fix(mock_llm):
    seen = {}
    tools = [
        {
            "name": "propose_fix",
            "input_schema": {
                "type": "object",
                "properties": {"fix_type": {"type": "string"}, "description": {"type": "string"}},
            },
        }
    ]
    text, tr = mock_llm.run_tool_loop("sys", "null spike", tools, lambda n, i: seen.update(i) or "ok")
    assert tr[0]["tool"] == "propose_fix" and seen["fix_type"] in {"backfill_nulls", "alert_only"}
    assert "MOCK" in text


def test_complete_uses_transport_and_stats(make_client):
    c = make_client([ok_response("hi", {"prompt_tokens": 5, "completion_tokens": 7, "cost": 0})])
    assert c.complete("s", "u") == "hi"
    s = c.stats.summary()
    assert (s["calls"], s["prompt_tokens"], s["completion_tokens"], s["cost_usd"]) == (1, 5, 7, 0.0)
    assert s["latency_ms_p50"] is not None


def test_retry_on_429_then_success(make_client):
    c = make_client([FakeResponse(429, {}, "rate limited"), ok_response("ok")])
    assert c.complete("s", "u") == "ok" and c.stats.retries == 1 and c.stats.errors == 1


def test_retry_on_transport_exception(make_client):
    c = make_client([ConnectionError("boom"), ok_response("ok")])
    assert c.complete("s", "u") == "ok"


def test_fallback_chain_after_exhaustion(make_client):
    c = make_client(
        [FakeResponse(404, {}, "no"), ok_response("fallback-ok")],
        model="openrouter/free",
        fallback_models=["x/y:free"],
        max_retries=0,
    )
    assert c.complete("s", "u") == "fallback-ok"
    assert c.stats.models_used == ["x/y:free"]


def test_all_models_exhausted_raises(make_client):
    c = make_client([FakeResponse(503, {}, "down")] * 3, max_retries=1, fallback_models=["x/y:free"])
    with pytest.raises(LLMError):
        c.complete("s", "u")


def test_non_retryable_400_fails_fast_per_model(make_client):
    c = make_client([FakeResponse(400, {}, "bad request")], max_retries=3)
    with pytest.raises(LLMError):
        c.complete("s", "u")
    assert c.stats.retries == 0


def test_tool_loop_live(make_client):
    tool_resp = FakeResponse(
        200,
        {
            "choices": [
                {
                    "message": {
                        "content": None,
                        "tool_calls": [{"id": "1", "function": {"name": "get_x", "arguments": '{"a": 1}'}}],
                    }
                }
            ],
            "usage": {},
        },
    )
    final = FakeResponse(200, {"choices": [{"message": {"content": "done"}}], "usage": {}})
    c = make_client([tool_resp, final])
    tools = [
        {
            "name": "get_x",
            "description": "d",
            "input_schema": {"type": "object", "properties": {"a": {"type": "integer"}}},
        }
    ]
    text, transcript = c.run_tool_loop("s", "u", tools, lambda n, i: f"got {i['a']}")
    assert text == "done" and transcript == [{"tool": "get_x", "input": {"a": 1}, "result": "got 1"}]


def test_tool_loop_max_turns(make_client):
    loop = FakeResponse(
        200,
        {
            "choices": [
                {
                    "message": {
                        "content": None,
                        "tool_calls": [{"id": "1", "function": {"name": "t", "arguments": "{}"}}],
                    }
                }
            ],
            "usage": {},
        },
    )
    c = make_client([loop, loop])
    text, _ = c.run_tool_loop("s", "u", [{"name": "t", "input_schema": {}}], lambda n, i: "r", max_turns=2)
    assert "max_turns" in text


def test_api_key_never_in_error(make_client):
    c = make_client([FakeResponse(401, {}, "invalid key sk-or-v1-secret123")], max_retries=0)
    with pytest.raises(LLMError) as e:
        c.complete("s", "u")
    assert "secret123" not in str(e.value) and "[REDACTED]" in str(e.value)


def test_headers_are_latin1_safe():
    c = LLMClient(api_key="sk-or-v1-test")
    for v in c._headers().values():
        v.encode("latin-1")  # raises UnicodeEncodeError if a header is not latin-1
