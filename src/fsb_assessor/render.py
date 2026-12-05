"""Turn a validated Assessment into the one-page brief. Done in code: nothing to decide, so no model call."""
from fsb_rag.chunking import PRACTICES

from .models import Assessment, Review

STATUS = {"addressed": "Addressed", "partly_addressed": "Partly addressed", "not_addressed": "Not addressed"}
SOURCE = "https://www.fsb.org/uploads/P151026-1.pdf"


def render_brief(use_case: str, a: Assessment | None, needs_review: bool, review: Review | None = None, error: str = "") -> str:
    out = ["# AI use-case assessment against the FSB sound practices", "", f"**Use case:** {use_case}", ""]
    if needs_review:
        out += ["> **Needs human review.** The crew was not confident enough, or its reviewer still had objections, to publish this without a person checking it.", ""]
        if error:
            out += [f"> Run problem: {error}", ""]
        if review and review.issues:
            out += ["Reviewer's objections:", *[f"- {i}" for i in review.issues], ""]
    if a is None:
        return "\n".join(out + ["No assessment was produced."])
    out += [f"Overall confidence: {a.confidence:.2f}", ""]
    for f in sorted(a.findings, key=lambda f: f.practice):
        title = PRACTICES[f.practice][0]
        out += [f"## Practice {f.practice}: {title}", f"**Status:** {STATUS[f.status]}", "", f.why_it_applies, ""]
        if f.missing_evidence:
            out += ["Evidence still needed:", *[f"- {m}" for m in f.missing_evidence], ""]
        out += [f"**Ask next:** {f.next_question}", ""]
        out += [f"> \"{c.quote}\" ([report p. {c.page}]({SOURCE}#page={c.page}))" for c in f.citations] + [""]
    out += ["---", "*Unofficial. Not affiliated with the FSB. Quotes are from the FSB report; check the linked page.*"]
    return "\n".join(out)
