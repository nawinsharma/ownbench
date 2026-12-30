"""Call models one example at a time and cache every answer in SQLite."""
import hashlib
import json
import sqlite3
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import litellm

from .data import Example, render_prompt

litellm.telemetry = False
litellm.suppress_debug_info = True

SCHEMA = """CREATE TABLE IF NOT EXISTS calls (
    key TEXT PRIMARY KEY,
    model TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    output TEXT NOT NULL,
    latency REAL NOT NULL,
    cost REAL,
    truncated INTEGER NOT NULL
)"""


@dataclass
class Call:
    output: str = ""
    latency: float | None = None  # seconds
    cost: float | None = None  # US dollars; None means the price is unknown
    truncated: bool = False
    error: str | None = None


def open_cache(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute(SCHEMA)
    return db


def build_messages(prompt: str, example: Example) -> list[dict]:
    content = render_prompt(prompt, example)
    if example.image:
        content = [{"type": "text", "text": content},
                   {"type": "image_url", "image_url": {"url": example.image}}]
    return [{"role": "user", "content": content}]


def run_call(db: sqlite3.Connection, model: str, messages: list[dict], max_tokens: int, fresh: bool) -> Call:
    """Return the cached answer, or ask the model. Errors are not cached, so a re-run retries them."""
    key = hashlib.sha256(json.dumps([model, messages, max_tokens]).encode()).hexdigest()
    if not fresh:
        row = db.execute("SELECT output, latency, cost, truncated FROM calls WHERE key = ?", [key]).fetchone()
        if row:
            return Call(row["output"], row["latency"], row["cost"], bool(row["truncated"]))

    call = _ask(model, messages, max_tokens)
    if call.error is None:
        with db:
            db.execute(
                "INSERT OR REPLACE INTO calls (key, model, output, latency, cost, truncated) "
                "VALUES (:key, :model, :output, :latency, :cost, :truncated)",
                {"key": key, "model": model, **asdict(call)},
            )
    return call


# ponytail: one call at a time, so parallel requests can't distort latency. Add concurrency if runs get too slow.
def _ask(model: str, messages: list[dict], max_tokens: int) -> Call:
    start = time.perf_counter()
    try:
        # No retries: they would be hidden inside the measured latency.
        response = litellm.completion(
            model=model, messages=messages, max_tokens=max_tokens, num_retries=0, max_retries=0, drop_params=True
        )
    except Exception as error:  # Providers raise many types. One bad call must not end the run.
        return Call(error=f"{type(error).__name__}: {error}")
    latency = time.perf_counter() - start
    try:
        cost = litellm.completion_cost(response, model=model)
    except Exception:  # LiteLLM has no price for this model.
        cost = None
    choice = response.choices[0]
    return Call(choice.message.content or "", latency, cost, choice.finish_reason == "length")
