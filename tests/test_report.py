import pytest

from ownbench.data import Example
from ownbench.report import Result, accuracy_range, field_accuracy
from ownbench.runner import Call


@pytest.mark.parametrize("correct, total, low, high", [
    (27, 30, 0.744, 0.965),  # published Wilson 95% values
    (0, 2, 0.0, 0.658),
    (2, 2, 0.342, 1.0),
])
def test_accuracy_range_is_the_wilson_interval(correct, total, low, high):
    assert accuracy_range(correct, total) == pytest.approx((low, high), abs=0.001)


def test_field_accuracy_counts_each_field_where_it_is_expected():
    examples = [Example("1", {}, {"a": "1", "b": "2"}), Example("2", {}, {"a": "1"}), Example("3", {}, {"a": "1"})]
    results = [
        Result(Call('{"a": 1, "b": 9}'), 0.5),
        Result(Call('{"a": 1}'), 1.0),
        Result(Call(error="timeout"), 0.0),
    ]
    assert field_accuracy(examples, results) == {"a": (2, 3), "b": (0, 1)}
