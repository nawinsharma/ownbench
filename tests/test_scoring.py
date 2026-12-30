import pytest

from ownbench.scoring import check_fields, exact, fields, load_scorer


def test_exact_ignores_only_surrounding_whitespace():
    assert exact(" yes\n", "yes") == 1
    assert exact("Yes", "yes") == 0


@pytest.mark.parametrize("output", [
    '{"total": 1200.5, "vendor": "acme"}',
    '```json\n{"total": "1200.50", "vendor": "Acme "}\n```',
    'Here you go: {"total": 1200.50, "vendor": "Acme", "extra": 1} Done.',
])
def test_fields_accepts_equivalent_json(output):
    assert fields(output, {"total": "1200.50", "vendor": "Acme"}) == 1


def test_fields_gives_partial_score():
    assert fields('{"a": 1, "b": 3}', '{"a": 1, "b": 2}') == 0.5


def test_fields_fails_unparseable_output_even_when_expected_is_empty():
    assert fields("no idea", {"po": ""}) == 0


def test_empty_expected_field_matches_null():
    assert fields('{"po": null}', {"po": ""}) == 1
    assert fields('{"po": "X1"}', {"po": ""}) == 0


def test_identifier_that_lost_its_leading_zeros_is_wrong():
    assert check_fields('{"id": 42}', {"id": "0042"}) == {"id": False}
    assert check_fields('{"rate": 0.5}', {"rate": "0.50"}) == {"rate": True}


def test_nested_values_are_compared():
    expected = '{"items": [{"qty": 2}]}'
    assert fields('{"items": [{"qty": "2"}]}', expected) == 1
    assert fields('{"items": [{"qty": 2}, {"qty": 3}]}', expected) == 0


def test_custom_function(tmp_path):
    path = tmp_path / "s.py"
    path.write_text("def close(output, expected):\n    return abs(int(output) - int(expected)) < 2\n")
    scorer = load_scorer(f"{path}:close")
    assert scorer("5", "6") == 1.0
    assert scorer("5", "9") == 0.0


def test_custom_score_out_of_range_is_rejected(tmp_path):
    path = tmp_path / "s.py"
    path.write_text("def bad(output, expected):\n    return 80\n")
    with pytest.raises(ValueError, match="between 0 and 1"):
        load_scorer(f"{path}:bad")("a", "a")


@pytest.mark.parametrize("spec", ["nope", "missing.py:f"])
def test_unknown_scorer_is_rejected(spec):
    with pytest.raises(ValueError):
        load_scorer(spec)
