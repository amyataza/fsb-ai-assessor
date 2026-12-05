"""The evidence tool: project 1's hybrid search over the FSB report, exposed to agents."""
import re
from functools import lru_cache

from crewai.tools import BaseTool
from fsb_rag.chunking import PRACTICES
from pydantic import BaseModel, Field


def search_passages(query: str, k: int = 5) -> list[dict]:
    """Return the top passages as plain dicts: page (PDF), label (printed), section, text."""
    from fsb_rag.retrieval import search

    return [
        {"page": h.chunk.page, "label": h.chunk.label, "section": h.chunk.section, "text": h.chunk.text}
        for h in search(query, k=k)
    ]


def format_passages(passages: list[dict]) -> str:
    return "\n\n".join(f"[p. {p['page']}] ({p['section']})\n{p['text']}" for p in passages)


@lru_cache(maxsize=1)
def _summaries() -> dict[int, str]:
    """One-sentence summary of each practice, from the report's Annex (no embeddings needed)."""
    from fsb_rag.chunking import chunk
    from fsb_rag.ingest import load_pages

    out = {}
    for c in chunk(load_pages()):
        m = re.match(r"Sound Practice (\d+) \([^)]*\):\s*(.*)", c.text, re.S) if c.kind == "summary" else None
        if m:
            out[int(m.group(1))] = m.group(2).strip()
    return out


def practice_list(detailed: bool = False) -> str:
    if not detailed:
        return "\n".join(f"{n}. {title}" for n, (title, _) in PRACTICES.items())
    s = _summaries()
    return "\n".join(f"{n}. {title}: {s[n]}" if n in s else f"{n}. {title}" for n, (title, _) in PRACTICES.items())


class _Args(BaseModel):
    query: str = Field(description="What to look for in the FSB report, in a few words")


class FsbSearchTool(BaseTool):
    name: str = "search_fsb_report"
    description: str = (
        "Search the FSB report 'Sound Practices for Responsible Adoption of AI'. "
        "Returns the 5 best passages, each starting with its PDF page as [p. N]. "
        "Use short focused queries, one topic at a time."
    )
    args_schema: type[BaseModel] = _Args

    def _run(self, query: str) -> str:
        return format_passages(search_passages(query, k=5))
