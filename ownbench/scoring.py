"""Score a model's output against the expected output. Every score is from 0 to 1."""
import importlib.util
import json
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Callable

Scorer = Callable[[str, str | dict], float]


def exact(output: str, expected: str) -> float:
    return float(output.strip() == expected.strip())


def fields(output: str, expected: str | dict) -> float:
    checks = check_fields(output, expected)
    return sum(checks.values()) / len(checks)


def check_fields(output: str, expected: str | dict) -> dict[str, bool]:
    """Say which expected fields the output got right. Extra output fields are ignored."""
    expected = parse_expected(expected)
    actual = _find_json_object(output)
    if actual is None:
        return dict.fromkeys(expected, False)
    return {name: _same(actual.get(name), value) for name, value in expected.items()}


def parse_expected(expected: str | dict) -> dict:
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except json.JSONDecodeError:
            expected = None
    if not isinstance(expected, dict) or not expected:
        raise ValueError("field scoring needs a JSON object or 'expected.<field>' columns as the expected output")
    return expected


def load_scorer(spec: str) -> Scorer:
    """Accept 'exact', 'fields' or 'path/to/file.py:function'."""
    if spec in ("exact", "fields"):
        return {"exact": exact, "fields": fields}[spec]
    path, _, name = spec.rpartition(":")
    if not Path(path).is_file():
        raise ValueError(f"Unknown scorer '{spec}'. Use exact, fields or path/to/file.py:function")
    module_spec = importlib.util.spec_from_file_location("ownbench_custom_scorer", path)
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    function = getattr(module, name, None)
    if not callable(function):
        raise ValueError(f"No function '{name}' in {path}")

    def scorer(output, expected):
        score = float(function(output, expected))
        if not 0 <= score <= 1:
            raise ValueError(f"{spec} returned {score}. Scores must be between 0 and 1")
        return score

    return scorer


def _find_json_object(text: str) -> dict | None:
    """Return the first JSON object, ignoring code fences and chat around it."""
    decoder = json.JSONDecoder()
    for match in re.finditer(r"\{", text):
        try:
            return decoder.raw_decode(text, match.start())[0]
        except json.JSONDecodeError:
            continue
    return None


def _same(actual, expected) -> bool:
    if isinstance(actual, dict) and isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(_same(actual[k], expected[k]) for k in expected)
    if isinstance(actual, list) and isinstance(expected, list):
        return len(actual) == len(expected) and all(map(_same, actual, expected))
    left, right = ("" if v is None else str(v).strip().casefold() for v in (actual, expected))
    # "0042" is an identifier, not a number, so its zeros matter.
    if left == right or any(re.match(r"0\d", v) for v in (left, right)):
        return left == right
    try:
        return Decimal(left) == Decimal(right)
    except InvalidOperation:
        return False
