#!/usr/bin/env python3
"""Verify live OpenRouter free catalog + that configured models are $0."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from agentic_system.config import Settings  # noqa: E402
from agentic_system.llm import fetch_free_models  # noqa: E402


def main() -> int:
    s = Settings.from_env()
    print(f"configured model={s.model} fallbacks={s.fallback_models} mock={s.is_mock}")
    try:
        free = fetch_free_models(s.openrouter_api_key)
    except Exception as e:
        print(f"catalog fetch failed (offline?): {e}")
        return 1
    tools = [m for m in free if m.supports_tools]
    print(f"free models: {len(free)} (tool-capable: {len(tools)})")
    for m in tools:
        print(f"  {m.id}  ctx={m.context_length} json={m.supports_json}")
    ids = {m.id for m in free}
    for m in [s.model, *s.fallback_models]:
        if m != "openrouter/free" and m not in ids:
            print(f"WARNING: {m} not in live free catalog (may have expired)")
            return 1
    print("OK: every configured model is free.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
