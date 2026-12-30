"""Load labelled examples from a CSV file or a folder."""
import base64
import csv
import re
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
    examples = _load_folder(path) if path.is_dir() else _load_csv(path)
    if not examples:
        raise DataError(f"No examples found in {path}")
    return examples


def render_prompt(template: str, example: Example) -> str:
    """Fill {column} placeholders. Other braces, such as JSON, are left alone."""
    names = re.findall(r"\{(\w+)\}", template)
    unknown = [name for name in names if name not in example.inputs]
    if unknown:
        raise DataError(f"Prompt uses {{{unknown[0]}}}, but the inputs are: {', '.join(example.inputs) or 'none'}")
    if not names and not example.image:
        raise DataError(f"Prompt never uses the input. Add one of: {', '.join(f'{{{n}}}' for n in example.inputs)}")
    return re.sub(r"\{(\w+)\}", lambda match: example.inputs[match[1]], template)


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


def _load_folder(folder: Path) -> list[Example]:
    files = sorted(p for p in folder.iterdir() if p.is_file() and not p.name.startswith("."))
    labels = {p.name.rsplit(".expected.", 1)[0]: p for p in files if ".expected." in p.name}
    examples = []
    for path in files:
        if ".expected." in path.name:
            continue
        label = labels.pop(path.stem, None)
        if label is None:
            raise DataError(f"{path.name} needs its own {path.stem}.expected.txt or {path.stem}.expected.json")
        text, image = _read_input(path)
        inputs = {} if image else {"input": text}
        examples.append(Example(path.name, inputs, label.read_text(encoding="utf-8"), image))
    if labels:
        raise DataError(f"{next(iter(labels.values())).name} has no matching input file")
    return examples


def _read_input(path: Path) -> tuple[str, str | None]:
    """Return (text, None) for a text file or ("", data URI) for an image."""
    if not path.is_file():
        raise DataError(f"Input file not found: {path}")
    kind = IMAGE_TYPES.get(path.suffix.lower())
    if kind:
        return "", f"data:image/{kind};base64,{base64.b64encode(path.read_bytes()).decode()}"
    if path.suffix.lower() == ".pdf":
        raise DataError(f"{path.name}: PDF is not supported. Convert it to an image or text first")
    try:
        return path.read_text(encoding="utf-8"), None
    except UnicodeDecodeError:
        raise DataError(f"{path.name} is neither an image nor UTF-8 text") from None
