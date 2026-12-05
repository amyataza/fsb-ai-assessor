"""Offline tests for the crew and the flow, driven by the stub LLM from the test-crewai-project skill."""
import pytest

from fsb_assessor.crews.assessment_crew.assessment_crew import AssessmentCrew, citations_repaired
from fsb_assessor.main import AssessFlow
from fsb_assessor.models import Assessment, Review, UseCase
from stub_llm import StubLLM, prompt_text

REAL = "mechanisms enabling human intervention to halt or constrain AI operations"
LOOSE = "mechanisms that enable human intervention to halt or limit AI operations"


def assessment(quote, confidence=0.8, practice=10):
    return {
        "confidence": confidence,
        "findings": [{
            "practice": practice, "why_it_applies": "x", "status": "partly_addressed", "next_question": "q",
            "missing_evidence": [], "citations": [{"page": 55, "quote": quote}],
        }],
    }


def make_llm(quote=LOOSE, approved=True, confidence=0.8):
    def responder(messages, response_model):
        if response_model is UseCase:
            return {"summary": "s", "users": "u", "data": "not stated", "autonomy": "advises", "stage": "idea"}
        if response_model is Assessment:
            return assessment(quote, confidence)
        if response_model is Review:
            return {"approved": approved, "issues": [] if approved else ["practice 7 is missing"],
                    "missing_practices": [] if approved else [7], "unsupported_practices": []}
        return "Final Answer: [p. 55] evidence"  # the Retriever (an agent with a tool gets no response_model)

    return StubLLM(responder=responder)


@pytest.fixture
def use_stub(monkeypatch):
    holder = {}
    original = AssessmentCrew.crew

    def crew_with_stub(self):
        crew = original(self)
        for agent in crew.agents:
            agent.llm = holder["llm"]
        return crew

    monkeypatch.setattr(AssessmentCrew, "crew", crew_with_stub)
    return holder


def test_loose_quote_is_repaired_and_brief_is_published(use_stub):
    use_stub["llm"] = make_llm()
    flow = AssessFlow()
    flow.kickoff(inputs={"use_case": "a chatbot"})
    assert flow.state.route == "publish"
    assert flow.state.repair["repaired"] == 1 and flow.state.repair["dropped_citations"] == 0
    quote = flow.state.assessment.findings[0].citations[0].quote.lower()
    assert quote in " ".join(__import__("fsb_assessor.citations", fromlist=["x"]).page_text(55).split())
    assert "Needs human review" not in flow.state.brief


def test_rejection_triggers_one_revision_then_human_review(use_stub):
    use_stub["llm"] = make_llm(quote=REAL, approved=False)
    flow = AssessFlow()
    flow.kickoff(inputs={"use_case": "a chatbot"})
    assert flow.state.revisions == 1  # exactly one revision pass, never a loop
    assert flow.state.route == "human_review"
    assert "Needs human review" in flow.state.brief
    # the Challenger's objection reached the Assessor's prompt on the second pass
    assert any("A reviewer found these problems" in prompt_text(c) for c in use_stub["llm"].calls)


def test_low_confidence_goes_to_human_review(use_stub):
    use_stub["llm"] = make_llm(quote=REAL, confidence=0.4)
    flow = AssessFlow()
    flow.kickoff(inputs={"use_case": "a chatbot"})
    assert flow.state.route == "human_review"


def test_without_challenger_the_crew_has_three_tasks_and_no_reviewer():
    crew = AssessmentCrew(with_challenger=False).crew()
    assert [t.name for t in crew.tasks] == ["scope_task", "evidence_task", "assess_task"]
    assert all(a.role.strip() != "Sceptical reviewer" for a in crew.agents)


def test_each_role_can_use_its_own_model(monkeypatch):
    from fsb_assessor.llm import model_name, models_in_use

    monkeypatch.setenv("ASSESSOR_MODEL", "vendor/default")
    monkeypatch.setenv("MODEL_CHALLENGER", "other/challenger")
    assert model_name("assessor") == "openrouter/vendor/default"
    assert model_name("challenger") == "openrouter/other/challenger"
    assert models_in_use()["challenger"] == "openrouter/other/challenger"


class _Out:
    def __init__(self, raw):
        self.raw = raw


def test_guardrail_truth_table():
    ok, repaired = citations_repaired(_Out(Assessment.model_validate(assessment(LOOSE)).model_dump_json()))
    assert ok is True and REAL.lower() in repaired.lower()
    nothing = assessment("completely invented words that appear nowhere in the report text at all")
    assert citations_repaired(_Out(Assessment.model_validate(nothing).model_dump_json()))[0] is False
    assert citations_repaired(_Out("not json"))[0] is False


def test_v2_ignores_a_bare_no_from_the_challenger(use_stub):
    """approved=False with no concrete missing or unsupported practice must not block the brief (v2)."""
    def responder(messages, response_model):
        if response_model is Review:
            return {"approved": False, "issues": ["the description is vague"], "missing_practices": [], "unsupported_practices": []}
        return make_llm(quote=REAL).responder(messages, response_model)

    use_stub["llm"] = StubLLM(responder=responder)
    flow = AssessFlow()
    flow.kickoff(inputs={"use_case": "a chatbot"})
    assert flow.state.revisions == 0 and flow.state.route == "publish"
