from ownbench.scoring import exact


def test_exact_ignores_only_surrounding_whitespace():
    assert exact(" yes\n", "yes") == 1
    assert exact("Yes", "yes") == 0
