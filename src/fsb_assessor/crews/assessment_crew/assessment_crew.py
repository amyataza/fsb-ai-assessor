from typing import Any

from crewai import Agent, Crew, Process, Task, TaskOutput
from crewai.agents.agent_builder.base_agent import BaseAgent
from crewai.project import CrewBase, agent, crew, task

from ...citations import invalid_citations, repair_citations
from ...llm import get_llm
from ...models import Assessment, Review, UseCase
from ...tools.fsb_search import FsbSearchTool
from ...version import prompts_version

VERSION = prompts_version()


def citations_are_real(output: TaskOutput) -> tuple[bool, Any]:
    """Guardrail: every quote must appear on its cited page, or the assessor must try again."""
    try:
        assessment = Assessment.model_validate_json(output.raw)
    except Exception as e:
        return False, f"The output is not a valid assessment: {str(e)[:300]}"
    bad = invalid_citations(assessment)
    if bad:
        return False, "Fix these citations (copy the phrase exactly from the evidence): " + " | ".join(bad[:5])
    return True, output.raw


def citations_repaired(output: TaskOutput) -> tuple[bool, Any]:
    """v2 guardrail: make every quote verbatim from its page (or drop it) instead of failing the task."""
    try:
        assessment = Assessment.model_validate_json(output.raw)
    except Exception as e:
        return False, f"The output is not a valid assessment: {str(e)[:300]}"
    repaired = repair_citations(assessment)
    if not repaired.findings:
        return False, "No finding has a citation that can be found on its page. Cite exact phrases from the evidence."
    return True, repaired.model_dump_json()


@CrewBase
class AssessmentCrew:
    """Scoper -> Retriever -> Assessor -> Challenger. Set with_challenger=False for the ablation."""

    agents: list[BaseAgent]
    tasks: list[Task]

    agents_config = f"config/agents_{VERSION}.yaml"
    tasks_config = f"config/tasks_{VERSION}.yaml"

    def __init__(self, with_challenger: bool = True):
        self.with_challenger = with_challenger

    @agent
    def scoper(self) -> Agent:
        return Agent(config=self.agents_config["scoper"], llm=get_llm(role="scoper"), allow_delegation=False)  # type: ignore[index]

    @agent
    def retriever(self) -> Agent:
        return Agent(
            config=self.agents_config["retriever"],  # type: ignore[index]
            llm=get_llm(role="retriever"),
            tools=[FsbSearchTool()],
            allow_delegation=False,
            max_iter=8,
        )

    @agent
    def assessor(self) -> Agent:
        return Agent(config=self.agents_config["assessor"], llm=get_llm(3000, role="assessor"), allow_delegation=False)  # type: ignore[index]

    @agent
    def challenger(self) -> Agent:
        return Agent(config=self.agents_config["challenger"], llm=get_llm(role="challenger"), allow_delegation=False)  # type: ignore[index]

    @task
    def scope_task(self) -> Task:
        return Task(config=self.tasks_config["scope_task"], output_pydantic=UseCase)  # type: ignore[index]

    @task
    def evidence_task(self) -> Task:
        return Task(config=self.tasks_config["evidence_task"])  # type: ignore[index]

    @task
    def assess_task(self) -> Task:
        return Task(
            config=self.tasks_config["assess_task"],  # type: ignore[index]
            output_pydantic=Assessment,
            guardrail=citations_repaired if VERSION == "v2" else citations_are_real,
            guardrail_max_retries=2,
        )

    @task
    def challenge_task(self) -> Task:
        return Task(config=self.tasks_config["challenge_task"], output_pydantic=Review)  # type: ignore[index]

    @crew
    def crew(self) -> Crew:
        tasks = self.tasks if self.with_challenger else [t for t in self.tasks if t.name != "challenge_task"]
        agents = self.agents if self.with_challenger else [a for a in self.agents if a.role.strip() != "Sceptical reviewer"]
        return Crew(agents=agents, tasks=tasks, process=Process.sequential, verbose=False)
