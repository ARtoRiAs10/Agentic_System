"""Hardened OpenRouter client: FREE models only, retries, fallbacks, accounting.

Backward compatible with the original per-agent ``llm_client.py`` API
(``complete`` / ``run_tool_loop`` with Anthropic-style tool schemas), so the
three agents' behaviour is preserved while the triplicated code collapses
into this one module. Adds (Module D): free-tier enforcement, timeouts,
exponential backoff + jitter honouring ``Retry-After``, a free-model fallback
chain, token/latency/cost accounting, structured-log redaction, and a
deterministic schema-aware mock so offline demos/benchmarks actually work.
"""

from __future__ import annotations

import json
import logging
import random
import re
import time
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass, field
from typing import Any, Protocol

from agentic_system.llm.catalog import assert_free_model
from agentic_system.observability import redact

log = logging.getLogger(__name__)
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
_RETRYABLE = {408, 409, 425, 429, 500, 502, 503, 504}


class Transport(Protocol):
    def post(self, url: str, headers: dict, json: dict, timeout: float) -> Any: ...


@dataclass
class CallStats:
    calls: int = 0
    retries: int = 0
    errors: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost_usd: float = 0.0  # always 0.0 on free models; reported, never assumed
    latency_ms: list[float] = field(default_factory=list)
    models_used: list[str] = field(default_factory=list)

    def record(self, model: str, ms: float, usage: dict | None) -> None:
        self.calls += 1
        self.latency_ms.append(ms)
        if model not in self.models_used:
            self.models_used.append(model)
        usage = usage or {}
        self.prompt_tokens += int(usage.get("prompt_tokens") or 0)
        self.completion_tokens += int(usage.get("completion_tokens") or 0)
        with suppress(TypeError, ValueError):
            self.cost_usd += float(usage.get("cost") or 0.0)

    def summary(self) -> dict[str, Any]:
        lat = sorted(self.latency_ms)

        def pct(p: float) -> float | None:
            return round(lat[min(len(lat) - 1, int(p * len(lat)))], 1) if lat else None

        return {
            "calls": self.calls,
            "retries": self.retries,
            "errors": self.errors,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "cost_usd": round(self.cost_usd, 6),
            "latency_ms_p50": pct(0.50),
            "latency_ms_p95": pct(0.95),
            "models_used": list(self.models_used),
        }


class LLMError(RuntimeError):
    pass


def _requests_transport() -> Transport:
    import requests

    return requests  # type: ignore[return-value]  # module has .post(url, headers, json, timeout)


class LLMClient:
    def __init__(
        self,
        model: str | None = None,
        *,
        api_key: str | None = None,
        fallback_models: list[str] | None = None,
        timeout_s: float = 90.0,
        max_retries: int = 3,
        mock: bool | None = None,
        transport: Transport | None = None,
        sleep: Callable[[float], None] = time.sleep,
        jitter: Callable[[float], float] | None = None,
    ) -> None:
        import os

        self.model = assert_free_model(
            model if model is not None else os.getenv("OPENROUTER_MODEL", "openrouter/free")
        )
        self.fallback_models = [assert_free_model(m) for m in (fallback_models or [])]
        self.api_key = api_key if api_key is not None else os.getenv("OPENROUTER_API_KEY")
        self.timeout_s = timeout_s
        self.max_retries = max_retries
        self.mock = (os.getenv("AGENTIC_MOCK") == "1") if mock is None else mock
        if not self.api_key:
            self.mock = True
        self._transport = transport
        self._sleep = sleep
        self._jitter = jitter or (lambda d: random.uniform(0, min(0.5, d * 0.1)))
        self.stats = CallStats()

    # -- plumbing ---------------------------------------------------------
    @property
    def transport(self) -> Transport:
        if self._transport is None:
            self._transport = _requests_transport()
        return self._transport

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/agentic-system",
            "X-Title": "Agentic System - free-tier agent showcase",
        }

    @staticmethod
    def _to_openai_tools(tools: list[dict]) -> list[dict]:
        return [
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t.get("description", ""),
                    "parameters": t.get("input_schema", {"type": "object", "properties": {}}),
                },
            }
            for t in tools
        ]

    def _post_once(self, payload: dict) -> dict:
        resp = self.transport.post(
            OPENROUTER_URL, headers=self._headers(), json=payload, timeout=self.timeout_s
        )
        if resp.status_code >= 400:
            raise LLMError(f"OpenRouter {resp.status_code}: {redact(resp.text[:300])}")
        return resp.json()

    def _retry_after(self, exc: Exception) -> float | None:
        m = re.search(r"Retry-After[^0-9]*(\d+(\.\d+)?)", str(exc))
        return min(float(m.group(1)), 30.0) if m else None

    def _post(self, payload: dict) -> dict:
        """POST with backoff+jitter retries, then the free fallback chain."""
        models = [payload["model"], *[m for m in self.fallback_models if m != payload["model"]]]
        last_exc: Exception | None = None
        for model in models:
            payload = {**payload, "model": model}
            for attempt in range(self.max_retries + 1):
                started = time.perf_counter()
                try:
                    data = self._post_once(payload)
                    self.stats.record(model, (time.perf_counter() - started) * 1000, data.get("usage"))
                    return data
                except Exception as exc:  # transport errors + HTTP errors
                    last_exc = exc
                    self.stats.errors += 1
                    m = re.search(r"OpenRouter (\d{3})", str(exc))
                    status = int(m.group(1)) if m else None
                    if status is not None and status not in _RETRYABLE:
                        break  # e.g. 400/404: next model (404) or fail (400 loops ends)
                    if attempt < self.max_retries:
                        self.stats.retries += 1
                        delay = self._retry_after(exc) or min(30.0, 2**attempt)
                        self._sleep(delay + self._jitter(delay))
                    log.warning(
                        "llm_retry model=%s attempt=%s err=%s", model, attempt, redact(str(exc)[:160])
                    )
            log.warning("llm_fallback next_model=%s", model)
        raise LLMError(f"All free models exhausted: {redact(str(last_exc)[:300])}") from last_exc

    # -- simple completion -------------------------------------------------
    def complete(self, system: str, user: str, max_tokens: int = 1500) -> str:
        if self.mock:
            self.stats.calls += 1
            return self._mock_text(system, user)
        data = self._post(
            {
                "model": self.model,
                "max_tokens": max_tokens,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            }
        )
        try:
            return data["choices"][0]["message"].get("content") or ""
        except (KeyError, IndexError, TypeError):
            log.warning("llm_unexpected_response keys=%s", list(data)[:5])
            return ""

    # -- tool loop (original contract preserved) ---------------------------
    def run_tool_loop(
        self,
        system: str,
        user: str,
        tools: list[dict],
        tool_executor,
        max_turns: int = 8,
        max_tokens: int = 2000,
    ) -> tuple[str, list[dict]]:
        if self.mock:
            return self._mock_tool_loop(system, user, tools, tool_executor)
        messages: list[dict] = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        openai_tools = self._to_openai_tools(tools)
        transcript: list[dict] = []
        for _ in range(max_turns):
            data = self._post(
                {"model": self.model, "messages": messages, "tools": openai_tools, "max_tokens": max_tokens}
            )
            choice = (data.get("choices") or [{}])[0]
            msg = choice.get("message") or {}
            if not msg.get("tool_calls"):
                return msg.get("content") or "", transcript
            messages.append(msg)
            for tc in msg["tool_calls"]:
                fn = tc.get("function", {})
                name = fn.get("name", "")
                try:
                    args = json.loads(fn.get("arguments") or "{}")
                except Exception:
                    args = {}
                result = str(tool_executor(name, args))
                transcript.append({"tool": name, "input": args, "result": result})
                messages.append({"role": "tool", "tool_call_id": tc.get("id", ""), "content": result})
        return "[max_turns reached without final answer]", transcript

    # -- deterministic mock (offline demo + CI benchmarks) -----------------
    def _mock_text(self, system: str, user: str) -> str:
        s = system.lower()
        if "FREE_TIER_OK" in user:
            return "FREE_TIER_OK"
        if "exactly 3 items" in s or "content calendar" in s:
            return json.dumps(
                [
                    {
                        "id": "item_1",
                        "type": "blog",
                        "channel": "company_blog",
                        "day_offset": -3,
                        "topic": "Launch announcement",
                    },
                    {
                        "id": "item_2",
                        "type": "social",
                        "channel": "twitter",
                        "day_offset": 0,
                        "topic": "Launch announcement",
                    },
                    {
                        "id": "item_3",
                        "type": "email",
                        "channel": "email_newsletter",
                        "day_offset": 0,
                        "topic": "Launch announcement",
                    },
                ]
            )
        if (
            "break the project goal" in s
            or "revised" in s
            or "stalled task" in s
            or ("json array" in s and "task" in s)
        ):
            return json.dumps(
                [
                    {"title": "Set up project scaffolding", "type": "coding"},
                    {"title": "Implement core feature", "type": "coding"},
                    {"title": "Write unit tests", "type": "testing"},
                    {"title": "Write README/usage docs", "type": "documentation"},
                ]
            )
        if "sub-agent" in s:
            return json.dumps(
                {"status": "in_progress", "note": "[mock] Sub-agent made concrete progress on the task."}
            )
        if "rejected multiple times" in s or "adapted version" in s:
            return json.dumps(
                {
                    "id": "item_1",
                    "type": "social",
                    "channel": "twitter",
                    "day_offset": 0,
                    "topic": "Simplified launch announcement",
                }
            )
        if "reviewing draft" in s or "stakeholder" in s:
            return json.dumps({"approved": True, "feedback": ""})
        if "summar" in s and "research" in s:
            return (
                "[mock] The audience is knowledge workers and students who respond to "
                "'it just works' framing. Competitors rely on static blocklists, so "
                "differentiation is context-aware blocking. Messaging should emphasise "
                "low effort and privacy."
            )
        if "copywriter" in s:
            return (
                "[mock] Headline: Introducing the launch\n\n"
                "This is a deterministic mock draft used for offline demos and benchmarks."
            )
        return (
            "[MOCK LLM RESPONSE - set OPENROUTER_API_KEY for real output]\n"
            f"System focus: {system[:120]}...\nGiven input, a reasonable placeholder analysis was generated."
        )

    def _mock_tool_loop(self, system, user, tools, tool_executor):
        """Call each read tool once, then propose_fix with a guardrail-safe,
        context-aware value (not the old literal 'example')."""
        transcript: list[dict] = []
        for t in tools:
            name = t["name"]
            if name == "propose_fix":
                fix_type = "alert_only"
                if "null" in user.lower():
                    fix_type = "backfill_nulls"
                elif "schema" in user.lower() or "dtype" in user.lower():
                    fix_type = "manual_investigation_required"
                inp = {
                    "fix_type": fix_type,
                    "description": f"[mock] Investigated via tools; proposed {fix_type}.",
                }
            else:
                props = t.get("input_schema", {}).get("properties", {})
                inp = {
                    k: ("orders_fact" if "table" in k else "example")
                    for k, v in props.items()
                    if v.get("type") == "string"
                }
            try:
                result = str(tool_executor(name, inp))
            except Exception as exc:
                result = f"[mock tool error: {exc}]"
            transcript.append({"tool": name, "input": inp, "result": result})
        return "[MOCK MODE] Deterministic tool pass complete.", transcript
