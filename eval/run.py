"""Run the three setups over the 25 use cases and save every result (resumable).

    python eval/run.py baseline            # one retrieval, one model call
    python eval/run.py crew                # four agents + guardrail + one revision pass
    python eval/run.py crew_no_challenger  # ablation: the same crew without the Challenger
    python eval/run.py crew --limit 3      # try three use cases first
    PROMPTS_VERSION=v1 python eval/run.py crew   # reproduce the first design (default is v2)
    python eval/run.py crew --set dev      # the separate tuning set

Set OPENROUTER_API_KEY (and ASSESSOR_MODEL for a paid model) in .env or the environment.
Stops early if --max-calls is reached, so a bad run cannot spend more than you intended.
"""
import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")
os.environ.setdefault("OTEL_SDK_DISABLED", "true")

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

from fsb_assessor.baseline import run_baseline  # noqa: E402
from fsb_assessor.llm import models_in_use  # noqa: E402
from fsb_assessor.main import AssessFlow  # noqa: E402

from fsb_assessor.version import prompts_version  # noqa: E402


def results_dir(case_set: str) -> Path:
    """eval/results/v1, eval/results/v2, and eval/results/dev_v2 for the tuning set."""
    return ROOT / "eval" / "results" / (prompts_version() if case_set == "main" else f"dev_{prompts_version()}")


def run_one(mode: str, use_case: str) -> dict:
    if mode == "baseline":
        r = run_baseline(use_case)
        return {
            "assessment": r.assessment.model_dump() if r.assessment else None,
            "calls": r.calls, "prompt_tokens": r.prompt_tokens, "completion_tokens": r.completion_tokens,
            "seconds": r.seconds, "route": "publish" if r.assessment else "failed", "error": r.error, "repair": r.repair,
        }
    flow = AssessFlow()
    flow.kickoff(inputs={"use_case": use_case, "with_challenger": mode == "crew"})
    s = flow.state
    return {
        "assessment": s.assessment.model_dump() if s.assessment else None,
        "review": s.review.model_dump() if s.review else None,
        "revisions": s.revisions, "route": s.route,
        "calls": s.calls, "prompt_tokens": s.prompt_tokens, "completion_tokens": s.completion_tokens,
        "seconds": s.seconds, "error": s.error, "repair": s.repair or None,
    }


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["baseline", "crew", "crew_no_challenger"])
    p.add_argument("--set", dest="case_set", choices=["main", "dev"], default="main",
                   help="main = the 25 scored use cases; dev = the separate set used only for tuning prompts")
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--max-calls", type=int, default=600, help="stop after this many model calls in this session")
    args = p.parse_args()

    cases = [json.loads(line) for line in (ROOT / "eval" / ("usecases.jsonl" if args.case_set == "main" else "devcases.jsonl")).read_text().splitlines() if line.strip()]
    if args.limit:
        cases = cases[: args.limit]
    RESULTS = results_dir(args.case_set)
    RESULTS.mkdir(parents=True, exist_ok=True)
    out = RESULTS / f"{args.mode}.jsonl"
    done = {json.loads(line)["id"] for line in out.read_text().splitlines()} if out.exists() else set()
    spent = 0
    with out.open("a") as f:
        for c in cases:
            if c["id"] in done:
                continue
            if spent >= args.max_calls:
                print(f"Stopped: {spent} calls used (--max-calls). Re-run to resume.")
                break
            row = {"id": c["id"], "mode": args.mode, "models": models_in_use(), **run_one(args.mode, c["use_case"])}
            spent += row["calls"]
            f.write(json.dumps(row) + "\n")
            f.flush()
            print(f"{c['id']}: route={row['route']} calls={row['calls']} {row['seconds']}s {row['error'][:80]}")


if __name__ == "__main__":
    main()
