"""OpenRouter free-model catalog. Free tier only, by construction.

A model counts as free iff its id ends in ``:free``, it is the ``openrouter/free``
router, or the live catalog prices prompt+completion at exactly 0. Anything
else is rejected — this project never spends money (SKILL.md: no paid deps).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

log = logging.getLogger(__name__)
OPENROUTER_MODELS_URL = "https://openrouter.ai/api/v1/models"
FREE_ROUTER = "openrouter/free"


@dataclass(frozen=True)
class FreeModel:
    id: str
    context_length: int | None = None
    supports_tools: bool = False
    supports_json: bool = False


def is_free_model_id(model_id: str) -> bool:
    return model_id == FREE_ROUTER or model_id.endswith(":free")


def assert_free_model(model_id: str) -> str:
    """Return model_id if free-tier, else raise. The free-only gate."""
    if not is_free_model_id(model_id):
        raise ValueError(
            f"Refusing non-free model {model_id!r}. This project uses FREE "
            f"OpenRouter models only: id ending ':free' or {FREE_ROUTER!r}. "
            "Browse https://openrouter.ai/models?max_price=0"
        )
    return model_id


def parse_free_models(payload: dict) -> list[FreeModel]:
    """Filter a raw /models payload to zero-priced models (pure, testable)."""
    out: list[FreeModel] = []
    for m in payload.get("data", []):
        pricing = m.get("pricing", {}) or {}
        zero = str(pricing.get("prompt", "")) in {"0", "0.0"} and str(pricing.get("completion", "")) in {
            "0",
            "0.0",
        }
        if not (is_free_model_id(m.get("id", "")) or zero):
            continue
        params = m.get("supported_parameters") or []
        out.append(
            FreeModel(
                id=m["id"],
                context_length=m.get("context_length"),
                supports_tools="tools" in params,
                supports_json="response_format" in params,
            )
        )
    return sorted(out, key=lambda x: x.id)


def fetch_free_models(api_key: str | None = None, timeout: float = 30.0) -> list[FreeModel]:
    """Live free catalog from OpenRouter (public endpoint; key optional)."""
    import requests  # local import: catalog parsing stays import-light for tests

    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    resp = requests.get(OPENROUTER_MODELS_URL, headers=headers, timeout=timeout)
    resp.raise_for_status()
    return parse_free_models(resp.json())
