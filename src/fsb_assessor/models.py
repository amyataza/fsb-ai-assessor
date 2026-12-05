"""Shared data shapes. Every agent, the baseline and the evaluation use these."""
from typing import Literal

from pydantic import BaseModel, Field

Status = Literal["addressed", "partly_addressed", "not_addressed"]


class UseCase(BaseModel):
    """A plain-language AI use case turned into facts the assessor can reason about."""

    summary: str = Field(description="One sentence: what the AI does and for whom")
    users: str = Field(description="Who uses it or is affected by it")
    data: str = Field(description="What data it uses; say 'not stated' if the description does not say")
    autonomy: str = Field(description="How independently it acts: advises, decides with review, acts alone")
    stage: str = Field(description="Idea, pilot or in production; 'not stated' if unknown")


class Citation(BaseModel):
    page: int = Field(description="PDF page number from a '[p. N]' marker")
    quote: str = Field(description="An exact phrase of 6-25 words copied from that page")


class Finding(BaseModel):
    practice: int = Field(ge=1, le=12, description="FSB Sound Practice number")
    why_it_applies: str = Field(description="One or two sentences tied to this use case")
    status: Status = Field(
        description="addressed / partly_addressed / not_addressed: judged ONLY from what the use case description says"
    )
    missing_evidence: list[str] = Field(default_factory=list, description="What the team would need to show")
    next_question: str = Field(description="The single most useful question to ask the team next")
    citations: list[Citation] = Field(min_length=1)


class Assessment(BaseModel):
    findings: list[Finding]
    confidence: float = Field(ge=0, le=1, description="Overall confidence in this assessment")


class Review(BaseModel):
    """The Challenger's verdict on an assessment."""

    approved: bool
    issues: list[str] = Field(default_factory=list, description="Specific problems found, empty if approved")
    missing_practices: list[int] = Field(default_factory=list, description="Practice numbers that apply but are absent")
    unsupported_practices: list[int] = Field(default_factory=list, description="Practice numbers that do not apply")


def blocking_objections(review: "Review | None") -> bool:
    """v2: approval is decided from the Challenger's concrete lists, not from its own yes/no flag.

    In v1 the model's `approved` flag was used and it said False even when its issues conceded
    "this is a missing-evidence matter, not a concrete error". Only a named missing or irrelevant
    practice blocks a brief; anything else the Challenger writes is kept as a note.
    """
    return bool(review and (review.missing_practices or review.unsupported_practices))
