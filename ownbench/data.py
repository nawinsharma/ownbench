"""Load labelled examples from a CSV file."""
import csv
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Example:
    id: str
    inputs: dict[str, str]  # placeholder name -> text
    expected: str


def load_examples(path: Path) -> list[Example]:
    return _load_csv(path)


def _load_csv(path: Path) -> list[Example]:
    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        columns = reader.fieldnames or []
        examples = []
        for number, row in enumerate(reader, start=2):
            inputs = {c: row[c] for c in columns if c != "expected"}
            examples.append(Example(row.get("id") or f"row {number}", inputs, row["expected"]))
        return examples
