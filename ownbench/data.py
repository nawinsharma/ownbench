"""Load labelled examples from a CSV file."""
import csv
from dataclasses import dataclass
from pathlib import Path


class DataError(ValueError):
    """The dataset or prompt is not usable."""


@dataclass
class Example:
    id: str
    inputs: dict[str, str]  # placeholder name -> text
    expected: str | dict[str, str]


def load_examples(path: Path) -> list[Example]:
    examples = _load_csv(path)
    if not examples:
        raise DataError(f"No examples found in {path}")
    return examples


def _load_csv(path: Path) -> list[Example]:
    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        columns = reader.fieldnames or []
        fields = [c for c in columns if c.startswith("expected.")]
        if ("expected" in columns) == bool(fields):
            raise DataError("CSV needs either an 'expected' column or 'expected.<field>' columns")

        examples = []
        for number, row in enumerate(reader, start=2):
            if None in row or None in row.values():
                raise DataError(f"CSV row {number} does not have {len(columns)} columns")
            if fields:
                expected = {c.removeprefix("expected."): row[c] for c in fields}
            else:
                expected = row["expected"]
            if not (any(expected.values()) if fields else expected.strip()):
                raise DataError(f"CSV row {number} has no expected output")
            inputs = {c: row[c] for c in columns if c != "expected" and c not in fields}
            examples.append(Example(row.get("id") or f"row {number}", inputs, expected))
        return examples
