"""Call models one example at a time."""
import time
from dataclasses import dataclass

import litellm

from .data import Example, render_prompt

litellm.telemetry = False
litellm.suppress_debug_info = True

@dataclass
class Call:
    output: str = ""
    latency: float | None = None  # seconds
    cost: float | None = None  # US dollars; None means the price is unknown
    truncated: bool = False
    error: str | None = None


def build_messages(prompt: str, example: Example) -> list[dict]:
    content = render_prompt(prompt, example)
    if example.image:
        content = [{"type": "text", "text": content},
                   {"type": "image_url", "image_url": {"url": example.image}}]
    return [{"role": "user", "content": content}]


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
