#!/usr/bin/env python
"""The Flow: run the crew, decide whether to trust it, then publish a brief or hand over to a human."""
import sys
import time

from crewai.flow import Flow, listen, router, start
from pydantic import BaseModel

from .crews.assessment_crew.assessment_crew import AssessmentCrew
from .citations import STATS, reset_stats
from .models import Assessment, Review, blocking_objections
from .render import render_brief
from .tools.fsb_search import practice_list
from .version import prompts_version


def rejected(review: Review | None) -> bool:
    """v1 trusted the model's `approved` flag; v2 trusts only its concrete lists."""
    if review is None:
        return False
    return blocking_objections(review) if prompts_version() == "v2" else not review.approved

CONFIDENCE_FLOOR = 0.6


class AssessState(BaseModel):
    use_case: str = "A chatbot that explains to retail customers why their loan application was declined."
    with_challenger: bool = True
    assessment: Assessment | None = None
    review: Review | None = None
    revisions: int = 0
    brief: str = ""
    route: str = ""
    calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    seconds: float = 0.0
    error: str = ""
    repair: dict = {}


class AssessFlow(Flow[AssessState]):
    def _run_crew(self, feedback: str = "") -> None:
        result = (
            AssessmentCrew(with_challenger=self.state.with_challenger)
            .crew()
            .kickoff(inputs={"use_case": self.state.use_case, "practices": practice_list(detailed=prompts_version() == "v2"), "review_feedback": feedback})
        )
        usage = result.token_usage
        self.state.calls += usage.successful_requests
        self.state.prompt_tokens += usage.prompt_tokens
        self.state.completion_tokens += usage.completion_tokens
        for t in result.tasks_output:
            if isinstance(t.pydantic, Assessment):
                self.state.assessment = t.pydantic
            if isinstance(t.pydantic, Review):
                self.state.review = t.pydantic

    @start()
    def assess(self):
        t0 = time.time()
        reset_stats()
        try:
            self._run_crew()
            review = self.state.review
            # One revision pass: the assessor sees the challenger's concrete objections.
            if rejected(review) and self.state.revisions < 1:
                self.state.revisions += 1
                problems = (
                    review.issues
                    + [f"practice {n} may be missing" for n in review.missing_practices]
                    + [f"practice {n} may not apply" for n in review.unsupported_practices]
                )
                self.state.review = None
                self._run_crew("A reviewer found these problems; fix them or explain why they do not hold: " + "; ".join(problems))
        except Exception as e:  # a failed run is recorded, not hidden
            self.state.error = f"{type(e).__name__}: {str(e)[:300]}"
        self.state.seconds = round(time.time() - t0, 2)
        self.state.repair = dict(STATS)

    @router(assess)
    def decide(self):
        a, r = self.state.assessment, self.state.review
        if a is None or self.state.error or a.confidence < CONFIDENCE_FLOOR or rejected(r):
            self.state.route = "human_review"
        else:
            self.state.route = "publish"
        return self.state.route

    @listen("publish")
    def write_brief(self):
        self.state.brief = render_brief(self.state.use_case, self.state.assessment, needs_review=False)
        return self.state.brief

    @listen("human_review")
    def write_review_brief(self):
        self.state.brief = render_brief(
            self.state.use_case, self.state.assessment, needs_review=True, review=self.state.review, error=self.state.error
        )
        return self.state.brief


def kickoff():
    use_case = " ".join(sys.argv[1:]).strip()
    flow = AssessFlow()
    flow.kickoff(inputs={"use_case": use_case} if use_case else None)
    print(flow.state.brief)


def plot():
    AssessFlow().plot()


if __name__ == "__main__":
    kickoff()
