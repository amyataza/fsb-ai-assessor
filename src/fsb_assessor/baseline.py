"""The comparison point: one retrieval, one model call, same output shape as the crew."""
import time
from dataclasses import dataclass

from .citations import STATS, repair_citations, reset_stats
from .llm import get_llm
from .models import Assessment
from .tools.fsb_search import format_passages, practice_list, search_passages
from .version import prompts_version

INSTRUCTIONS = """You assess an AI use case against the FSB report "Sound Practices for Responsible Adoption of AI".
The 12 sound practices:
{practices}

Rules:
- List only practices that genuinely apply to this use case, with the reason tied to the use case.
- Judge status ONLY from what the use case description says: addressed, partly_addressed or not_addressed.
- Every finding needs at least one citation: a PDF page from a [p. N] marker below and an exact phrase of 6-25 words copied from that page.
- Never cite a page or quote that is not in the passages below. Set a low confidence if the passages are thin.

USE CASE:
{use_case}

REPORT PASSAGES:
{passages}
"""


INSTRUCTIONS_V2 = """You assess an AI use case against the FSB report "Sound Practices for Responsible Adoption of AI".
The 12 sound practices:
{practices}

Rules:
1. List the practices that most clearly apply, usually 3 to 8. Do not list a practice just because it is general.
2. A practice applies when this use case could plausibly trigger it. A fact the description does not state is
   missing evidence: put it in missing_evidence. It is never a reason to leave the practice out.
3. Judge status ONLY from what the use case description says: addressed, partly_addressed or not_addressed.
4. Every finding needs at least one citation: a PDF page from a [p. N] marker below and an exact phrase of 6-25 words
   copied from that page. Never cite a page or quote that is not in the passages below.
5. Set a low confidence if the passages are thin.

USE CASE:
{use_case}

REPORT PASSAGES:
{passages}
"""


@dataclass
class RunResult:
    assessment: Assessment | None
    seconds: float
    calls: int
    prompt_tokens: int
    completion_tokens: int
    error: str = ""
    repair: dict | None = None


def run_baseline(use_case: str, k: int = 8) -> RunResult:
    v2 = prompts_version() == "v2"
    llm = get_llm(max_tokens=3000)
    prompt = (INSTRUCTIONS_V2 if v2 else INSTRUCTIONS).format(
        practices=practice_list(detailed=v2), use_case=use_case, passages=format_passages(search_passages(use_case, k=k))
    )
    t0 = time.time()
    try:
        out = llm.call(messages=[{"role": "user", "content": prompt}], response_model=Assessment)
        assessment = out if isinstance(out, Assessment) else Assessment.model_validate_json(str(out))
        error = ""
        reset_stats()
        if v2:  # the same deterministic citation repair the crew's guardrail applies
            assessment = repair_citations(assessment)
    except Exception as e:  # keep the failure; a failed run is a result
        assessment, error = None, f"{type(e).__name__}: {str(e)[:200]}"
    usage = getattr(llm, "get_token_usage_summary", lambda: None)()
    return RunResult(
        assessment=assessment,
        seconds=round(time.time() - t0, 2),
        calls=getattr(usage, "successful_requests", 1) or 1,
        prompt_tokens=getattr(usage, "prompt_tokens", 0) or 0,
        completion_tokens=getattr(usage, "completion_tokens", 0) or 0,
        error=error,
        repair=dict(STATS) if v2 else None,
    )
