"""Deterministic scorers for benchmark cases. No LLM judge by default
(free-only judge is opt-in in the runner). Each check returns (pass, detail)."""

from __future__ import annotations

import json
import re
from typing import Any


def _json_from(text: str):
    try:
        return json.loads(text)
    except Exception:
        m = re.search(r"(\[.*\]|\{.*\})", text or "", re.DOTALL)
        if m:
            try:
                return json.loads(m.group(0))
            except Exception:
                return None
    return None


def check(output: str, spec: dict) -> tuple[bool, str]:
    kind = spec["type"]
    if kind == "contains_any":
        ok = any(s.lower() in (output or "").lower() for s in spec["values"])
        return ok, "" if ok else f"none of {spec['values']} found"
    if kind == "contains_all":
        missing = [s for s in spec["values"] if s.lower() not in (output or "").lower()]
        return not missing, "" if not missing else f"missing {missing}"
    if kind == "min_length":
        return len(output or "") >= spec["value"], ""
    if kind == "regex":
        return re.search(spec["pattern"], output or "", re.DOTALL) is not None, ""
    if kind == "json_valid":
        return _json_from(output) is not None, ""
    if kind == "json_keys":
        data = _json_from(output)
        items = data if isinstance(data, list) else [data]
        if not isinstance(data, (list, dict)):
            return False, "not JSON"
        ok = all(isinstance(i, dict) and all(k in i for k in spec["keys"]) for i in items)
        return ok, "" if ok else f"keys {spec['keys']} missing in some item"
    if kind == "json_enum":
        data = _json_from(output)
        vals = (
            [i.get(spec["field"]) for i in data]
            if isinstance(data, list)
            else [data.get(spec["field"])]
            if isinstance(data, dict)
            else []
        )
        ok = bool(vals) and all(v in spec["values"] for v in vals)
        return ok, "" if ok else f"{spec['field']}={vals} not in {spec['values']}"
    if kind == "json_count":
        data = _json_from(output)
        return isinstance(data, list) and len(data) == spec["value"], ""
    if kind == "equals":
        return (output or "").strip() == spec["value"], ""
    raise ValueError(f"unknown check type: {kind}")


def score_output(output: str, checks: list[dict]) -> dict[str, Any]:
    results = []
    for c in checks:
        ok, detail = check(output, c)
        results.append({"check": c["type"], "pass": ok, "detail": detail})
    return {
        "passed": all(r["pass"] for r in results) if results else False,
        "score": (sum(r["pass"] for r in results) / len(results)) if results else 0.0,
        "checks": results,
    }
