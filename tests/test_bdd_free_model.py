import json

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from agentic_system.llm import LLMClient, assert_free_model

scenarios("features/free_model_policy.feature")


@pytest.fixture(scope="module")
def ctx():
    return {}


@given(parsers.parse('the model "{model}"'), target_fixture="model")
def _model(model):
    return model


@given("no OPENROUTER_API_KEY is set")
def _no_key(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)


@given("a mock LLM client", target_fixture="llm")
def _mock():
    return LLMClient(mock=True, api_key="sk-or-v1-test")


@when("I validate the model")
def _validate(model, ctx):
    try:
        assert_free_model(model)
        ctx["ok"] = True
    except ValueError as e:
        ctx["ok"], ctx["err"] = False, str(e)


@when("I create the default LLM client", target_fixture="client")
def _client():
    return LLMClient()


@when("I ask it to break a goal into tasks", target_fixture="reply")
def _ask(llm):
    return llm.complete("Break the project goal into a JSON array of tasks", "goal")


@then("validation passes")
def _passes(ctx):
    assert ctx["ok"]


@then("validation fails with a free-tier error")
def _fails(ctx):
    assert not ctx["ok"] and "free" in ctx["err"].lower()


@then("the client is in mock mode")
def _mockmode(client):
    assert client.mock is True


@then("the reply is a JSON array of at least 3 tasks with valid types")
def _reply(reply):
    data = json.loads(reply)
    assert len(data) >= 3 and all(t["type"] in {"coding", "testing", "documentation"} for t in data)
