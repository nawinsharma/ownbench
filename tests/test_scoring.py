import pytest

from ownbench.scoring import exact, fields


def test_exact_ignores_only_surrounding_whitespace():
    assert exact(" yes\n", "yes") == 1
    assert exact("Yes", "yes") == 0


@pytest.mark.parametrize("output", [
    '{"total": "1200.50", "vendor": "acme"}',
    '```json\n{"total": "1200.50", "vendor": "Acme "}\n```',
    'Here you go: {"total": "1200.50", "vendor": "Acme", "extra": 1} Done.',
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
