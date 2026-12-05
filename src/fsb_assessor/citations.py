"""Deterministic citation checks: is each quoted phrase really on the cited PDF page?

v1 rejected a bad quote and made the agent retry. v2 repairs it in code: if the quote is close to a real
passage on that page, it is replaced by the exact words from the page; otherwise the citation is dropped.
Every published quote is therefore verbatim from the cited page. Whether the passage supports the claim is
still a judgement; the Challenger and the human reviewer own that.
"""
import re
from functools import lru_cache

from .models import Assessment

STATS = {"repaired": 0, "dropped_citations": 0, "dropped_findings": 0}
MIN_OVERLAP = 0.6  # share of the quote's words that must be found in the page window it is snapped to


def reset_stats() -> None:
    for k in STATS:
        STATS[k] = 0


def _squash(s: str) -> str:
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", s).strip()


def _norm(s: str) -> str:
    return _squash(s).lower()


@lru_cache(maxsize=1)
def _raw_pages() -> dict[int, str]:
    from fsb_rag.ingest import load_pages

    return {p.number: _squash(p.text) for p in load_pages()}


@lru_cache(maxsize=1)
def _pages() -> dict[int, str]:
    return {n: t.lower() for n, t in _raw_pages().items()}


def page_text(page: int) -> str:
    return _pages().get(page, "")


def invalid_citations(assessment: Assessment) -> list[str]:
    """One message per citation whose quote is not on its page. Empty list means all valid."""
    bad = []
    for f in assessment.findings:
        for c in f.citations:
            text = page_text(c.page)
            if not text:
                bad.append(f"Practice {f.practice}: page {c.page} does not exist in the report.")
            elif _norm(c.quote) not in text:
                bad.append(f"Practice {f.practice}: the quote is not on page {c.page}: \"{c.quote[:60]}\"")
    return bad


def citation_stats(assessment: Assessment) -> tuple[int, int]:
    """(valid, total) citations."""
    total = sum(len(f.citations) for f in assessment.findings)
    return total - len(invalid_citations(assessment)), total


def _words(s: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", s.lower())


def snap_quote(quote: str, page: int) -> str | None:
    """The exact words from the page that best match a loosely copied quote, or None if nothing matches well."""
    raw = _raw_pages().get(page)
    q = _words(quote)
    if not raw or len(q) < 4:
        return None
    tokens = raw.split(" ")
    toks_norm = [" ".join(_words(t)) for t in tokens]
    qset = set(q)
    size = min(max(len(q), 6), 25)
    best, best_score = None, 0.0
    for i in range(0, max(1, len(tokens) - size + 1)):
        window = toks_norm[i : i + size]
        score = len(qset & set(" ".join(window).split())) / len(qset)
        if score > best_score:
            best, best_score = i, score
    if best is None or best_score < MIN_OVERLAP:
        return None
    return " ".join(tokens[best : best + size])


def repair_citations(assessment: Assessment) -> Assessment:
    """Make every citation verbatim, or remove it. Drop findings left with no citation. Counts go to STATS."""
    kept = []
    for f in assessment.findings:
        good = []
        for c in f.citations:
            if page_text(c.page) and _norm(c.quote) in page_text(c.page):
                good.append(c)
                continue
            snapped = snap_quote(c.quote, c.page)
            if snapped and _norm(snapped) in page_text(c.page):
                STATS["repaired"] += 1
                good.append(c.model_copy(update={"quote": snapped}))
            else:
                STATS["dropped_citations"] += 1
        if good:
            kept.append(f.model_copy(update={"citations": good}))
        else:
            STATS["dropped_findings"] += 1
    return assessment.model_copy(update={"findings": kept})
