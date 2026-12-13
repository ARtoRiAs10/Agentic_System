import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agentic_system.llm import LLMClient  # noqa: E402


@pytest.fixture()
def mock_llm() -> LLMClient:
    return LLMClient(mock=True, api_key="sk-or-v1-test")


@pytest.fixture()
def no_key_llm(monkeypatch) -> LLMClient:
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    return LLMClient()


class FakeResponse:
    def __init__(self, status_code=200, payload=None, text=""):
        self.status_code, self._payload, self.text = status_code, payload or {}, text

    def json(self):
        return self._payload


class FakeTransport:
    """Scripted transport: pops responses/exceptions in order, records calls."""

    def __init__(self, script):
        self.script, self.calls = list(script), []

    def post(self, url, headers=None, json=None, timeout=None):
        self.calls.append({"url": url, "headers": headers, "payload": json, "timeout": timeout})
        item = self.script.pop(0)
        if isinstance(item, BaseException):
            raise item
        return item


def ok_response(content="hello", usage=None):
    return FakeResponse(
        200,
        {
            "choices": [{"message": {"content": content}}],
            "usage": usage or {"prompt_tokens": 3, "completion_tokens": 2, "cost": 0},
        },
    )


@pytest.fixture()
def make_client():
    def _make(script, **kw):
        kw.setdefault("api_key", "sk-or-v1-test")
        kw.setdefault("sleep", lambda d: None)
        kw.setdefault("jitter", lambda d: 0.0)
        kw.setdefault("max_retries", 2)
        return LLMClient(transport=FakeTransport(script), **kw)

    return _make
