import json

import pytest
from pydantic import ValidationError

from agentic_system.config import Settings
from agentic_system.llm.catalog import parse_free_models
from agentic_system.observability import redact
from agentic_system.storage import load_json, save_json_atomic


def test_settings_defaults_are_free_and_mock_without_key(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    s = Settings.from_env()
    assert s.model == "openrouter/free" and s.is_mock


def test_settings_reject_paid_model(monkeypatch):
    monkeypatch.setenv("OPENROUTER_MODEL", "openai/gpt-4o")
    monkeypatch.setenv("OPENROUTER_API_KEY", "k")
    with pytest.raises(ValidationError):
        Settings.from_env()


def test_settings_parse_fallbacks_and_validate_bounds(monkeypatch):
    monkeypatch.setenv("OPENROUTER_FALLBACK_MODELS", "a/b:free, c/d:free")
    assert Settings.from_env().fallback_models == ["a/b:free", "c/d:free"]
    with pytest.raises(ValidationError):
        Settings(timeout_s=0)
    with pytest.raises(ValidationError):
        Settings(max_retries=99)


def test_settings_with_key_not_mock(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-v1-x")
    assert not Settings.from_env().is_mock


def test_atomic_roundtrip_and_no_tmp_leftovers(tmp_path):
    p = tmp_path / "s.json"
    save_json_atomic(p, {"a": [1, 2]})
    assert load_json(p, None) == {"a": [1, 2]} and list(tmp_path.glob("*.tmp")) == []


def test_atomic_overwrite(tmp_path):
    p = tmp_path / "s.json"
    save_json_atomic(p, {"v": 1})
    save_json_atomic(p, {"v": 2})
    assert json.loads(p.read_text()) == {"v": 2}


def test_load_default_when_missing(tmp_path):
    assert load_json(tmp_path / "nope.json", []) == []


def test_parse_free_models_filters_paid():
    payload = {
        "data": [
            {
                "id": "a/b:free",
                "context_length": 10,
                "supported_parameters": ["tools"],
                "pricing": {"prompt": "0", "completion": "0"},
            },
            {"id": "paid/model", "pricing": {"prompt": "0.00001", "completion": "0.00001"}},
            {
                "id": "openrouter/free",
                "supported_parameters": ["response_format"],
                "pricing": {"prompt": "0", "completion": "0"},
            },
            {"id": "zero/priced-no-suffix", "pricing": {"prompt": "0", "completion": "0.0"}},
        ]
    }
    ids = [m.id for m in parse_free_models(payload)]
    assert ids == ["a/b:free", "openrouter/free", "zero/priced-no-suffix"]
    assert parse_free_models(payload)[0].supports_tools is True


def test_redact_secrets():
    assert "sk-or-v1-abc" not in redact("key sk-or-v1-abc123 Bearer xyz")
