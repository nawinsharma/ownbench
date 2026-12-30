"""Summarise results per model."""
from dataclasses import dataclass
from statistics import mean, median

from .runner import Call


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
    def cost_text(self) -> str:
        return "unknown" if self.cost_per_1000 is None else f"${self.cost_per_1000:.4f}"


def seconds(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.2f}s"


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
