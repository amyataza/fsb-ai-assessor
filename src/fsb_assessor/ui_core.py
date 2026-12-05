"""What the web UI calls. No Gradio in here, so it can be tested offline.

Two ways to assess a use case: the single call and the full crew. Both return the same shape so the UI can
show them side by side. Guards keep a public or shared run from spending money by accident.
"""
import os
import threading
import time
from dataclasses import dataclass

from .baseline import run_baseline
from .main import AssessFlow
from .render import render_brief

# USD per million tokens. Defaults are OpenRouter's list prices for deepseek/deepseek-v4.1-flash on the day of the
# evaluation (the same ones used in eval/score.py). Change them if ASSESSOR_MODEL is a different model.
PRICE_IN = float(os.environ.get("PRICE_IN", "0.05"))
PRICE_OUT = float(os.environ.get("PRICE_OUT", "0.48"))

MIN_CHARS = 15
MAX_CHARS = 1500
# Spending guards. 0 means unlimited. Locally both are off by default; app.py sets them when it runs on a Space.
MAX_RUNS = int(os.environ.get("UI_MAX_RUNS", "40"))  # assessments per UTC day for the whole server
PER_CLIENT_HOURLY = int(os.environ.get("UI_PER_CLIENT_HOURLY", "0"))  # assessments per visitor per hour

EXAMPLES = [
    "A chatbot that explains to retail customers why their loan application was declined.",
    "A model that scores the sentiment of news about listed companies and feeds the scores to our equity trading desk.",
    "We want to use AI somewhere in our compliance function but have not decided where.",
]


class InputRefused(ValueError):
    """The input is unusable or a guard stopped the run. The message is safe to show the user."""


@dataclass
class Outcome:
    brief: str
    route: str  # "publish", "human_review", or "single_call" (no review step exists)
    calls: int
    tokens: int
    seconds: float
    cost_usd: float
    error: str = ""

    def stats_line(self) -> str:
        route = {
            "publish": "Published without human review",
            "human_review": "**Needs human review**",
            "single_call": "No review step: always publishes",
        }[self.route]
        cost = f"${self.cost_usd:.4f}"
        return f"{route} · {self.calls} model call{'s' if self.calls != 1 else ''} · {self.tokens:,} tokens · {self.seconds:.1f} s · about {cost}"


_lock = threading.Lock()
_day = ""
_runs = 0
_by_client: dict[str, list[float]] = {}


def reserve_run(client: str = "local", now: float | None = None) -> None:
    """Count a run before it starts; refuse once the daily or per-visitor budget is used up."""
    global _day, _runs
    now = time.time() if now is None else now
    today = time.strftime("%Y-%m-%d", time.gmtime(now))
    with _lock:
        if today != _day:
            _day, _runs = today, 0
        if MAX_RUNS and _runs >= MAX_RUNS:
            raise InputRefused("This demo has reached its limit of assessments for today (it runs on a small paid budget). Please try tomorrow, or run it yourself from the repository.")
        recent = [t for t in _by_client.get(client, []) if now - t < 3600]
        if PER_CLIENT_HOURLY and len(recent) >= PER_CLIENT_HOURLY:
            raise InputRefused(f"Limit of {PER_CLIENT_HOURLY} assessments per hour per visitor reached. Please try again later.")
        _by_client[client] = recent + [now]
        _runs += 1


def reset_runs() -> None:
    global _day, _runs
    with _lock:
        _day, _runs = "", 0
        _by_client.clear()


def clean(use_case: str) -> str:
    text = " ".join((use_case or "").split())
    if len(text) < MIN_CHARS:
        raise InputRefused("Describe the use case in a sentence or two (at least a few words).")
    if len(text) > MAX_CHARS:
        raise InputRefused(f"Please keep it under {MAX_CHARS} characters; yours is {len(text)}.")
    return text


def cost_usd(prompt_tokens: int, completion_tokens: int) -> float:
    return (prompt_tokens * PRICE_IN + completion_tokens * PRICE_OUT) / 1_000_000


def run_single(use_case: str) -> Outcome:
    r = run_baseline(use_case)
    brief = render_brief(use_case, r.assessment, needs_review=False, error=r.error)
    return Outcome(brief, "single_call", r.calls, r.prompt_tokens + r.completion_tokens, r.seconds,
                   cost_usd(r.prompt_tokens, r.completion_tokens), r.error)


def run_crew(use_case: str) -> Outcome:
    flow = AssessFlow()
    flow.kickoff(inputs={"use_case": use_case})
    s = flow.state
    return Outcome(s.brief, s.route, s.calls, s.prompt_tokens + s.completion_tokens, s.seconds,
                   cost_usd(s.prompt_tokens, s.completion_tokens), s.error)
