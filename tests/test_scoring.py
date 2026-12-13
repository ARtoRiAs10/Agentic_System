import pytest

from benchmarks.scoring import check, score_output


def test_json_valid_and_embedded():
    assert check('{"a":1}', {"type": "json_valid"})[0]
    assert check('prefix {"a":1} suffix', {"type": "json_valid"})[0]
    assert not check("no json", {"type": "json_valid"})[0]


def test_json_keys_enum_count():
    arr = '[{"title":"x","type":"coding"},{"title":"y","type":"testing"}]'
    assert check(arr, {"type": "json_keys", "keys": ["title", "type"]})[0]
    assert check(arr, {"type": "json_count", "value": 2})[0]
    assert not check(arr, {"type": "json_count", "value": 3})[0]
    assert check(arr, {"type": "json_enum", "field": "type", "values": ["coding", "testing"]})[0]
    assert not check(arr, {"type": "json_enum", "field": "type", "values": ["coding"]})[0]


def test_contains_case_insensitive():
    assert check("Hello WORLD", {"type": "contains_all", "values": ["hello", "world"]})[0]
    assert check("Hello", {"type": "contains_any", "values": ["bye", "HELLO"]})[0]
    assert not check("Hello", {"type": "contains_all", "values": ["hello", "world"]})[0]


def test_regex_min_length_equals():
    assert check("abc123", {"type": "regex", "pattern": r"\d+"})[0]
    assert check("x" * 10, {"type": "min_length", "value": 5})[0]
    assert not check("x" * 3, {"type": "min_length", "value": 5})[0]
    assert check("  ok ", {"type": "equals", "value": "ok"})[0]


def test_unknown_check_raises():
    with pytest.raises(ValueError):
        check("x", {"type": "telepathy"})


def test_score_output_partial():
    r = score_output(
        "hello world",
        [{"type": "contains_all", "values": ["hello"]}, {"type": "contains_all", "values": ["missing"]}],
    )
    assert r["passed"] is False and r["score"] == 0.5 and len(r["checks"]) == 2


def test_score_output_empty_checks_fails():
    assert score_output("anything", [])["passed"] is False
