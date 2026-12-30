"""Load labelled examples from a CSV file."""
import base64
import csv
from dataclasses import dataclass
from pathlib import Path

IMAGE_TYPES = {".png": "png", ".jpg": "jpeg", ".jpeg": "jpeg", ".webp": "webp", ".gif": "gif"}


class DataError(ValueError):
    """The dataset or prompt is not usable."""


@dataclass
class Example:
    id: str
    inputs: dict[str, str]  # placeholder name -> text
    expected: str | dict[str, str]
    image: str | None = None  # data URI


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
            image = None
            if "file" in inputs:
                text, image = _read_input(path.parent / inputs["file"])
                if image is None:
                    inputs["file"] = text
            examples.append(Example(row.get("id") or f"row {number}", inputs, expected, image))
        return examples


def _read_input(path: Path) -> tuple[str, str | None]:
    """Return (text, None) for a text file or ("", data URI) for an image."""
    if not path.is_file():
        raise DataError(f"Input file not found: {path}")
    kind = IMAGE_TYPES.get(path.suffix.lower())
    if kind:
        return "", f"data:image/{kind};base64,{base64.b64encode(path.read_bytes()).decode()}"
    return path.read_text(encoding="utf-8"), None
