# Does a crew of AI agents beat one good prompt? Assessing AI use cases against the FSB sound practices

**Short answer, measured: not on this task.** On 25 use cases, a four-agent CrewAI crew matched a single well-prompted model call on finding the right practices (recall 0.942 vs 0.939), at about 5 times the cost and 4 times the time. The crew's one clear advantage in v1, 100% verbatim quotes, disappeared once the single call got the same deterministic citation repair. What the experiment is for is knowing that before a team builds the complicated version.

Give it a plain-language AI use case, such as *"a chatbot that explains loan declines to customers"*. It returns a one-page brief: which of the 12 sound practices in the Financial Stability Board's report *Sound Practices for Responsible Adoption of AI* apply, how far the description already addresses each, what evidence is missing, the best next question, and an exact quote with its page for every claim. When confidence is low, or the reviewing agent names a concrete gap, it marks the brief **needs human review** instead of publishing.

> **Unofficial and non-commercial.** Not affiliated with or endorsed by the FSB. Quotes come from the FSB report, with page and link. The model provider logs prompts: do not enter confidential data. No live demo: a crew run makes about 7 model calls, so this ships as code, saved results and a calculator.

**Three inputs worth trying** (there is no hosted demo, so run them in the local web UI or the command line; see [Run it](#run-it)):
1. *A chatbot that explains loan declines to customers.* A clear, common case.
2. *A model that scores the sentiment of news about listed companies and feeds a trading desk.* Same family of problem, different words and different risks.
3. *We want to use AI somewhere in our compliance function but have not decided where.* Deliberately vague, to see how it behaves with thin input. This is one of the six tuning cases.

## How to judge this project in 60 seconds

| The question | What was done | Where to see it |
| --- | --- | --- |
| **Does it work?** | A CrewAI Flow with four agents, a citation guardrail, a revision pass and routing to human review; 18 offline tests with a stub model. | [`src/fsb_assessor/`](src/fsb_assessor), [`tests/`](tests) |
| **Is it measured?** | 25 use cases with an expected-practices rubric written before any run; three setups; two prompt versions; a separate 6-case set used only for tuning. | [Results](#results), [`eval/`](eval) |
| **Are the limits stated?** | Rubric drafted with Claude, single runs, repaired quotes not checked for meaning, and more. | [Honest limits](#honest-limits) |
| **Does it pay?** | A calculator with a measured model cost and hypothetical labour inputs, plus the volume below which it does not pay. | [ROI](#roi-what-this-would-be-worth), [`scripts/roi.py`](scripts/roi.py) |

## The problem it solves

A team proposing an AI use case in a regulated firm is usually asked, late, whether it meets the supervisor's expectations. Someone then reads a long report against the proposal, by hand, and the questions the team should have answered at the start surface at the end. Reading takes expert time. Skipping it risks a project that stalls at review.

The brief is built to make that first pass cheap and checkable. Every claim carries a page and an exact quote, so a reader can verify it in one click, and a brief with low confidence or a named gap is held back for a person. Those controls are the point. A fast answer that cannot be checked is worth little here.

## The result, in one sentence

We would know the crew was worth building if its recall of the practices an expert calls core rose clearly above a single prompt's 0.939 on 25 use cases. It reached 0.942, a tie, at about 5 times the cost (single run, rubric drafted with Claude).

## Why a crew, and when not to build one

Multi-agent designs are easy to build and hard to justify. The comparison below is the reason this project exists.

| | Single call | Four-agent crew |
| --- | --- | --- |
| Recall of core practices | 0.939 | 0.942 |
| Cost per case | $0.0008 | $0.0041 |
| Time per case | 7.5 s | 28.7 s |
| Can route a weak case to a person | No | Yes, but flagged only 2 of 25 |
| Moving parts to maintain | 1 prompt | 4 agents, 4 tasks, a flow, a guardrail |

The single call won on cost, speed and simplicity, and tied on quality. I would build the crew only if the Challenger's routing were shown to catch real errors, or if the task needed tools and steps a single call cannot hold. Neither is shown here.

## The three setups

| Setup | What it is |
| --- | --- |
| `baseline` | One search over the report, one model call, same output format |
| `crew_no_challenger` | Scoper, Retriever (4 to 6 focused searches) and Assessor, with a citation guardrail |
| `crew` | The above plus a Challenger agent that reviews the assessment, one revision pass, and routing to human review |

```
use case ─► Scoper ─► Retriever (project 1's hybrid search over the report) ─► Assessor ──► Challenger
                                                                                │              │ names concrete missing / irrelevant practices
                        citation guardrail: every quote made verbatim or dropped ◄┘              ▼
                                   Flow router: none named and confidence ≥ 0.6 ─► brief   else ─► "needs human review" (after one revision)
```

Each agent can use its own model (`MODEL_SCOPER`, `MODEL_RETRIEVER`, `MODEL_ASSESSOR`, `MODEL_CHALLENGER`; default `ASSESSOR_MODEL`). All results below use one model for everything: `deepseek/deepseek-v4.1-flash` via OpenRouter, reasoning switched off, temperature 0.

## Results

### v2, the frozen design, on the 25 scored use cases

| | Baseline | Crew without Challenger | Full crew |
| --- | --- | --- | --- |
| Assessments produced | 25 of 25 | 25 of 25 | 25 of 25 |
| Recall of the practices an expert would call core | 0.939 | 0.868 | **0.942** |
| Precision (core plus acceptable practices) | 0.877 | 0.867 | 0.880 |
| Precision (core practices only) | 0.499 | 0.464 | 0.444 |
| Practices listed per case (core is 3.9) | 7.6 | 7.5 | 8.8 |
| Quotes verbatim before repair | 93.5% | 89.4% | 88.5% |
| Quotes repaired in code | 14 | 21 | 33 |
| Published without human review | 25 (never flags) | 24 | 23 |
| Model calls per case | 1.0 | 5.0 | 7.4 |
| Time per case | 7.5 s | 22.3 s | 28.7 s |
| Model cost per case (list prices) | $0.0008 | $0.0029 | $0.0041 |

What this says:
- **No measured quality gain from the crew.** Recall is a tie with the baseline. Core-only precision is slightly worse because the crew lists more practices.
- **The Challenger helped a little.** Adding it lifted recall from 0.868 to 0.942 for $0.0012 more per case. On 25 cases and one run, I would not call that proven.
- **Human-review routing is weak.** It flagged 2 of 25 cases. A control that almost never fires is not much of a control yet.
- **The crew was worse at quoting verbatim** (88.5% before repair, against 93.5% for the baseline). Repair in code is what makes every published quote exact, for every setup.

### v1, the first design, on the same 25 use cases

| | Baseline | Crew without Challenger | Full crew |
| --- | --- | --- | --- |
| Assessments produced | 25 of 25 | 18 of 25 | 19 of 25 |
| Recall | 0.935 | 0.459 | 0.492 |
| Precision (core plus acceptable) | 0.825 | 0.655 | 0.689 |
| Quotes verbatim | 98.1% | 100% | 100% |
| Published without human review | 25 | 10 | **0** |
| Model cost per case | $0.0007 | $0.0018 | $0.0040 |

In v1 the citation guardrail made the Assessor retry and often fail (6 to 7 runs produced nothing), and the Challenger rejected every case. The v1 numbers are kept unchanged in [`eval/results/v1/`](eval/results/v1); `PROMPTS_VERSION=v1` reproduces them.

### What changed from v1 to v2, and how it was tuned

- **Tuned on a separate set.** I wrote 6 new use cases ([`eval/devcases.jsonl`](eval/devcases.jsonl)), tuned on them in two rounds, froze the prompts, then ran the 25 once. Round 1 and round 2 results are in `eval/results/dev_v2/`. On the dev set the full crew went from 0 to 4 of 6 published after the Challenger fix.
- **Citation repair instead of retry.** A loose quote is snapped to the exact words on its cited page, or dropped. The baseline gets the same repair so the comparison stays fair.
- **The Challenger's yes/no flag was replaced by its concrete lists.** In v1 it said "not approved" while its own notes conceded the issue was "a missing-evidence matter, not a concrete error". Now only a named missing or irrelevant practice blocks a brief.
- **Practice descriptions.** The Assessor, Challenger and baseline now see one-line summaries of each practice from the report's Annex, not just titles.
- Most of the v1 to v2 gain came from these prompt and repair changes. They helped the baseline too (core-only precision 0.413 to 0.499).

## ROI: what this would be worth

The calculator (`python scripts/roi.py`) uses one measured input, the model cost of a full-crew assessment ($0.0041, rounded to 0.004 in the script), and hypothetical labour inputs: 30 assessments a month, 3 expert hours by hand, 0.75 hours to check a brief, 80% of briefs usable, $90 an hour, 120 build hours, 6 upkeep hours a month, $20 hosting.

| Output | Value |
| --- | --- |
| Hours saved per assessment (after redoing 20% by hand) | 1.65 |
| Labour saved per month | $4,455 |
| Running cost per month (model, hosting, upkeep) | $560 |
| Net benefit per month | $3,895 |
| One-off build cost | $10,800 |
| **Payback** | **2.8 months** |
| Break-even volume (monthly saving covers running cost) | 4 assessments a month |

- **The labour figures are hypothetical.** I would not use them in a real engagement; the first task would be timing 20 real assessments.
- **Volume decides it.** At 10 assessments a month payback is about 12 months; at 5 it is about 59.
- **Model cost is not the lever.** At 30 assessments a month the model costs about 12 cents, and the crew costs about 10 cents more than the baseline. Upkeep hours cost far more than either.
- **So the crew-or-baseline choice is a quality and trust decision, not a cost one.** The quality is a tie, so on this evidence the simpler single call is the better first build. I would revisit the crew if its human-review routing proved to catch real errors, which it has not yet.

## The four questions applied

| Question | Answer in this project |
| --- | --- |
| **Opportunity** | A repeated, document-heavy first pass with a checkable answer. Tested against a single call, not assumed. |
| **Business case** | Measured model cost ($0.0041), hypothetical labour inputs, and a break-even of 4 assessments a month under those inputs. Volume decides. |
| **Governance** | Every claim quoted from a named page; low confidence or a named gap goes to human review; prompt versions and results are frozen and kept; no confidential data. |
| **Adoption** | The brief ends in a next question per practice, so the team has something to answer rather than a verdict to dispute. Not tested with real users. |

## How this was built

- **Measured before tuning.** The rubric of expected practices was written before any run. Prompts were tuned only on 6 separate cases, then frozen, then run once on the 25.
- **Reported the result that does not flatter the design.** v1 lost badly to the baseline and both runs are kept. v2 ties it.
- **Gave the baseline the same help.** When citation repair improved the crew, the single call got it too.
- **Corrections are on the record.** The Challenger's yes/no flag was replaced by its concrete lists after it contradicted itself, and the v1 results stayed unchanged.
- **Assumptions are labelled.** Labour figures in the ROI are hypothetical; the rubric is mine.

## Honest limits

- **The rubric was drafted with Claude and not reviewed by an independent expert.** "Core" and "acceptable" practices are my judgement. Recall and precision depend on them.
- **Single run per setup, 25 cases, no confidence intervals.** Differences of a few points are noise. The Challenger's +0.074 recall is suggestive, not shown.
- **Repaired quotes are not checked for meaning.** Repair makes a quote verbatim from the cited page; it does not prove the passage supports the claim. 14 to 33 quotes per setup were repaired and I did not store the originals, so I cannot audit them. A person must still read the citations.
- **The baseline always publishes.** It has no routing, so "published without human review: 25" is not a strength.
- **Recall is partly shotgun.** The setups list 7.6 to 8.8 practices where about 4 are core, so recall benefits from listing more. Core-only precision shows the cost.
- **Prompts were tuned on 6 dev cases.** The 25 were not used for tuning, but 6 is small and the dev rubric is also mine.
- **One model for all agents.** The per-agent model feature is built and tested but not evaluated; a stronger or different-family Challenger is the obvious next experiment.
- **Per CrewAI's own `design-agent` guidance**, agents that share a persona, tools and model are effectively one agent. Scoper, Assessor and Challenger share a model here, which is consistent with the result.
- **Prices:** model cost uses OpenRouter's listed DeepSeek V4.1 Flash prices on the day of the run ($0.05 in, $0.48 out per million tokens); they change.

## Run it

```bash
uv venv && uv pip install crewai pytest
uv pip install -e "../FSB AI Assistant"        # project 1: the report index
cp .env.example .env                            # add OPENROUTER_API_KEY and ASSESSOR_MODEL
uv pip install -e ".[ui]"                       # optional: the local web UI
PYTHONPATH=src python app.py                    # http://127.0.0.1:7860, runs the single call and the crew side by side
PYTHONPATH=src python -m fsb_assessor.main "A chatbot that explains loan declines to customers"
PYTHONPATH=src python eval/run.py crew --limit 3          # PROMPTS_VERSION=v1 to reproduce v1; --set dev for the tuning set
PYTHONPATH=src python eval/score.py --version v2 --price-in 0.05 --price-out 0.48
PYTHONPATH=src python -m pytest                           # 18 tests, no model calls
python scripts/roi.py
```

### The local web UI

![The comparison view: the single call and the crew side by side on the same use case, with route, model calls, tokens, time and cost](docs/ui-compare.png)

`app.py` is a Gradio app with two tabs. *Assess a use case* runs the single call, the crew, or both side by side on the same input, and shows each brief with its route, model calls, tokens, time and estimated cost. *Saved results* shows the 25-case table. Each click spends real model money (about $0.0007 for the single call and $0.003 to $0.004 for the crew in my runs), so it is local only: inputs are limited to 1,500 characters and a server stops after 40 assessments a day (`UI_MAX_RUNS`). Cost uses the list prices above; set `PRICE_IN` and `PRICE_OUT` if you change the model. The screenshot above is a real run (single call 1 call, 6.5 s, about $0.0008; crew 7 calls, 28.3 s, about $0.0037). The saved-results tab is in [`docs/ui-saved-results.png`](docs/ui-saved-results.png). The caps and input checks are covered by offline tests.

**Why it is not hosted.** Peak memory during one comparison was about 530 MB (145 MB idle), above Render's 512 MB free tier, and Hugging Face now requires a paid plan for Gradio and Docker Spaces. A Docker Space bundle is built by `scripts/build_space.py` and tested locally, but I have not deployed it, and I could not test its Docker image build.

## CrewAI skills for coding agents

`.claude/skills/` holds the ten official skills from [crewAIInc/skills](https://github.com/crewAIInc/skills), installed with `npx skills add crewaiinc/skills`: `getting-started`, `design-agent`, `design-task`, `build-flow`, `connect-tools-and-mcp`, `check-crewai-api`, `test-crewai-project`, `ask-docs`, `deploy-to-amp`, `call-deployed-crew`. [`AGENTS.md`](AGENTS.md) makes using them strict for every change in this project.

## Have an AI idea or a document problem you are weighing?

Bring it to a 30-minute coffee chat: https://calendly.com/alimyataza/coffee-chat · https://amyataza.github.io
