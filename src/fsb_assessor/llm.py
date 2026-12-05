"""One place that decides which model every agent and the baseline use.

ASSESSOR_MODEL is the default for everything. Any agent can have its own model by setting
MODEL_SCOPER, MODEL_RETRIEVER, MODEL_ASSESSOR or MODEL_CHALLENGER, for example a cheap model for the
Scoper and Retriever and a stronger, different-family model for the Challenger.
"""
import os

from crewai import LLM

# Free model used only for dry runs. Set ASSESSOR_MODEL to a cheap paid model for evaluation runs.
DEFAULT_MODEL = "openrouter/nvidia/nemotron-3.5-lightning:free"
ROLES = ("scoper", "retriever", "assessor", "challenger")


def _prefixed(name: str) -> str:
    return name if name.startswith("openrouter/") else f"openrouter/{name}"


def model_name(role: str | None = None) -> str:
    """The model for a role, or the default when the role has no override."""
    if role:
        override = os.getenv(f"MODEL_{role.upper()}", "").strip()
        if override:
            return _prefixed(override)
    return _prefixed(os.getenv("ASSESSOR_MODEL", DEFAULT_MODEL))


def models_in_use() -> dict[str, str]:
    """Recorded with every result so a score can always be traced to the models that produced it."""
    return {"default": model_name(), **{r: model_name(r) for r in ROLES}}


def get_llm(max_tokens: int = 2000, role: str | None = None) -> LLM:
    # OPENROUTER_API_KEY is read from the environment (.env); it is never logged or printed.
    # Reasoning is switched off for every setup (baseline, crew, ablation) so the comparison is fair and
    # a reasoning model cannot spend its whole token budget thinking (it did, returning nothing).
    return LLM(
        model=model_name(role), temperature=0, max_tokens=max_tokens, extra_body={"reasoning": {"enabled": False}}
    )
