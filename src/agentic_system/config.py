"""Typed, validated configuration. Single entry point (SKILL.md Phase 1).

Secrets (API key) are separated from non-secret config. Fails fast on invalid
values — including any non-free model id (free-tier-only policy).
"""

from __future__ import annotations

import os
from pathlib import Path

from pydantic import BaseModel, Field, field_validator

from agentic_system.llm.catalog import assert_free_model

DEFAULT_MODEL = "openrouter/free"  # OpenRouter router: always picks a $0 model


class Settings(BaseModel):
    openrouter_api_key: str | None = None
    model: str = DEFAULT_MODEL
    fallback_models: list[str] = Field(default_factory=list)
    timeout_s: float = 90.0
    max_retries: int = 3
    mock: bool = False
    state_dir: Path = Path("data/state")
    log_level: str = "INFO"
    log_format: str = "json"

    @field_validator("model")
    @classmethod
    def _model_must_be_free(cls, v: str) -> str:
        return assert_free_model(v)

    @field_validator("fallback_models", mode="before")
    @classmethod
    def _split_fallbacks(cls, v: object) -> object:
        if isinstance(v, str):
            return [s.strip() for s in v.split(",") if s.strip()]
        return v or []

    @field_validator("fallback_models")
    @classmethod
    def _fallbacks_must_be_free(cls, v: list[str]) -> list[str]:
        return [assert_free_model(m) for m in v]

    @field_validator("timeout_s")
    @classmethod
    def _timeout_positive(cls, v: float) -> float:
        if not (0 < v <= 600):
            raise ValueError("timeout_s must be in (0, 600]")
        return v

    @field_validator("max_retries")
    @classmethod
    def _retries_bounded(cls, v: int) -> int:
        if not (0 <= v <= 8):
            raise ValueError("max_retries must be in [0, 8]")
        return v

    @property
    def is_mock(self) -> bool:
        """Mock when forced, or when no key is configured (zero-setup demo)."""
        return self.mock or not self.openrouter_api_key

    @classmethod
    def from_env(cls, **overrides: object) -> Settings:
        env: dict[str, object] = {
            "openrouter_api_key": os.getenv("OPENROUTER_API_KEY") or None,
            "model": os.getenv("OPENROUTER_MODEL", DEFAULT_MODEL),
            "fallback_models": os.getenv("OPENROUTER_FALLBACK_MODELS", ""),
            "timeout_s": float(os.getenv("OPENROUTER_TIMEOUT_S", "90")),
            "max_retries": int(os.getenv("OPENROUTER_MAX_RETRIES", "3")),
            "mock": os.getenv("AGENTIC_MOCK", "0") == "1",
            "state_dir": Path(os.getenv("AGENTIC_STATE_DIR", "data/state")),
            "log_level": os.getenv("LOG_LEVEL", "INFO"),
            "log_format": os.getenv("LOG_FORMAT", "json"),
        }
        env.update({k: v for k, v in overrides.items() if v is not None})
        return cls(**env)  # type: ignore[arg-type]
