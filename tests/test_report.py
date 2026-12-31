import pytest

from ownbench.report import accuracy_range


@pytest.mark.parametrize("correct, total, low, high", [
    (27, 30, 0.744, 0.965),  # published Wilson 95% values
    (0, 2, 0.0, 0.658),
    (2, 2, 0.342, 1.0),
])
def test_accuracy_range_is_the_wilson_interval(correct, total, low, high):
    assert accuracy_range(correct, total) == pytest.approx((low, high), abs=0.001)
