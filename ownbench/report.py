"""Summarise results per model and write the HTML report."""
import json
from dataclasses import dataclass
from datetime import datetime
from math import sqrt
from pathlib import Path
from statistics import mean, median

from jinja2 import Environment, PackageLoader

from .data import Example
from .runner import Call
from .scoring import check_fields


@dataclass
class Result:
    call: Call
    score: float

    @property
    def correct(self) -> bool:
        return self.score == 1


@dataclass
class Summary:
    model: str
    total: int
    correct: int
    errors: int
    average_score: float
    latency: float | None  # median seconds
    slowest: float | None
    cost_per_1000: float | None

    @property
    def accuracy(self) -> float:
        return self.correct / self.total

    @property
    def accuracy_text(self) -> str:
        return f"{self.accuracy:.1%} ({self.correct}/{self.total})"

    @property
    def range_text(self) -> str:
        low, high = accuracy_range(self.correct, self.total)
        return f"{low * 100:.0f}-{high * 100:.0f}%"

    @property
    def cost_text(self) -> str:
        return "unknown" if self.cost_per_1000 is None else f"${self.cost_per_1000:.4f}"


def seconds(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.2f}s"


def accuracy_range(correct: int, total: int) -> tuple[float, float]:
    """95% Wilson interval. Unlike the textbook formula, it holds up on small samples and at 0% or 100%."""
    z = 1.96
    rate = correct / total
    center = rate + z * z / (2 * total)
    margin = z * sqrt(rate * (1 - rate) / total + z * z / (4 * total * total))
    scale = 1 + z * z / total
    return max(0.0, (center - margin) / scale), min(1.0, (center + margin) / scale)


def summarise(model: str, results: list[Result]) -> Summary:
    answered = [r.call for r in results if r.call.error is None]
    latencies = [call.latency for call in answered]
    costs = [call.cost for call in answered]
    return Summary(
        model=model,
        total=len(results),
        correct=sum(r.correct for r in results),
        errors=len(results) - len(answered),
        average_score=mean(r.score for r in results),
        latency=median(latencies) if latencies else None,
        slowest=max(latencies) if latencies else None,
        cost_per_1000=mean(costs) * 1000 if costs and None not in costs else None,
    )


def field_accuracy(examples: list[Example], results: list[Result]) -> dict[str, tuple[int, int]]:
    """Return field -> (correct, total). A failed call gets every field wrong."""
    counts: dict[str, tuple[int, int]] = {}
    for example, result in zip(examples, results):
        for name, ok in check_fields(result.call.output, example.expected).items():
            correct, total = counts.get(name, (0, 0))
            counts[name] = (correct + ok, total + 1)
    return counts


def write_report(path: Path, dataset: str, prompt: str, scorer: str, examples: list[Example],
                 results: dict[str, list[Result]], summaries: list[Summary]) -> None:
    failures = []
    for index, example in enumerate(examples):
        row = [(model, model_results[index]) for model, model_results in results.items()]
        if any(not result.correct for _, result in row):
            failures.append((example, [(model, result, _wrong_fields(scorer, result, example)) for model, result in row]))

    by_field = {}
    if scorer == "fields":
        by_field = {s.model: field_accuracy(examples, results[s.model]) for s in summaries}

    environment = Environment(loader=PackageLoader("ownbench", "."), autoescape=True)
    environment.filters["seconds"] = seconds
    environment.filters["pretty"] = lambda v: v if isinstance(v, str) else json.dumps(v, indent=2, ensure_ascii=False)
    html = environment.get_template("report.html.j2").render(
        dataset=dataset, prompt=prompt, scorer=scorer, total=len(examples), summaries=summaries, failures=failures,
        by_field=by_field,
        best_accuracy=max(s.accuracy for s in summaries),
        best_latency=min((s.latency for s in summaries if s.latency is not None), default=None),
        best_cost=min((s.cost_per_1000 for s in summaries if s.cost_per_1000 is not None), default=None),
        created=datetime.now().strftime("%Y-%m-%d %H:%M"),
    )
    path.write_text(html, encoding="utf-8")


def _wrong_fields(scorer: str, result: Result, example: Example) -> list[str]:
    if scorer != "fields" or result.call.error:
        return []
    return [name for name, ok in check_fields(result.call.output, example.expected).items() if not ok]
