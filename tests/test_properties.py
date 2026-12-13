"""Property-based tests (hypothesis): invariants that must hold for ALL inputs."""

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from agentic_system.agents.data_quality import AUTO_APPLY_ALLOWED, apply_fix_if_allowed
from agentic_system.llm.catalog import assert_free_model, is_free_model_id
from agentic_system.storage import load_json, save_json_atomic


@given(st.text(alphabet=st.characters(whitelist_categories=("L", "N", "P", "S")), max_size=30))
@settings(max_examples=200)
def test_guardrail_never_auto_applies_unlisted_fix(name):
    if name in AUTO_APPLY_ALLOWED:
        return
    calls = []
    got = apply_fix_if_allowed({"fix_type": name}, "t", {"column": "c"}, applier=lambda *a: calls.append(a))
    assert got == "held_for_human_review" and calls == []


@given(st.text(alphabet="abcXYZ019:/-_", min_size=1, max_size=40))
@settings(max_examples=200)
def test_free_check_is_suffix_or_router(name):
    assert is_free_model_id(name) == (name == "openrouter/free" or name.endswith(":free"))


def test_assert_free_roundtrip():
    for m in ["openrouter/free", "a/b:free"]:
        assert assert_free_model(m) == m


@given(st.lists(st.integers(-(10**6), 10**6), max_size=20))
@settings(max_examples=100, suppress_health_check=[HealthCheck.function_scoped_fixture])
def test_atomic_storage_roundtrip_any_json_list(tmp_path, values):
    p = tmp_path / "x.json"
    save_json_atomic(p, values)
    assert load_json(p, None) == values
