"""Score a model's output against the expected output. Every score is from 0 to 1."""


def exact(output: str, expected: str) -> float:
    return float(output.strip() == expected.strip())
