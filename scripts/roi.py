"""Back-of-envelope ROI for an AI use-case assessment assistant (a first draft for an expert to review).

Every default is a HYPOTHETICAL input except the model cost per assessment (0.004 USD), which is measured: the
full crew, prompts v2, 25 use cases, DeepSeek V4.1 Flash at list prices (eval/results/v2/summary.json). Replace it
with your own figure if you use a different model.

    python scripts/roi.py
    python scripts/roi.py --assessments 40 --cost-per-assessment 0.35
    python scripts/roi.py --json
"""
import argparse
import json
from dataclasses import asdict, dataclass


@dataclass
class Inputs:
    assessments_per_month: float = 30  # hypothetical: AI use cases a bank's risk team reviews a month
    hours_manual: float = 3.0  # hypothetical: expert hours to read the report and write a first assessment
    hours_assisted: float = 0.75  # hypothetical: expert hours to check the brief and its citations
    usable_share: float = 0.8  # hypothetical: share of briefs usable after review (rest redone by hand)
    hourly_cost: float = 90.0  # hypothetical loaded cost of an expert hour, USD
    wrong_cost: float = 0.0  # cost of an unnoticed wrong assessment
    wrong_prob: float = 0.0  # chance a brief is wrong AND unnoticed after review
    cost_per_assessment: float = 0.004  # MEASURED: full crew, v2, 25 cases, DeepSeek V4.1 Flash at list prices (eval/results/v2/summary.json)
    build_hours: float = 120.0  # hypothetical
    upkeep_hours_per_month: float = 6.0  # hypothetical
    hosting_per_month: float = 20.0  # hypothetical


def compute(i: Inputs) -> dict:
    hours_eff = i.hours_assisted + (1 - i.usable_share) * i.hours_manual
    saved_hours = i.hours_manual - hours_eff
    saving_each = saved_hours * i.hourly_cost - i.wrong_prob * i.wrong_cost
    monthly_saving = i.assessments_per_month * saving_each
    fixed = i.hosting_per_month + i.upkeep_hours_per_month * i.hourly_cost
    monthly_run = i.assessments_per_month * i.cost_per_assessment + fixed
    net = monthly_saving - monthly_run
    build = i.build_hours * i.hourly_cost
    margin = saving_each - i.cost_per_assessment
    return {
        "hours_saved_per_assessment": round(saved_hours, 2),
        "monthly_saving": round(monthly_saving, 2),
        "monthly_run_cost": round(monthly_run, 2),
        "net_monthly_benefit": round(net, 2),
        "build_cost": round(build, 2),
        "payback_months": round(build / net, 1) if net > 0 else None,
        "break_even_assessments_per_month": round(fixed / margin) if margin > 0 else None,
    }


def money(x: float) -> str:
    return f"-${-x:,.2f}" if x < 0 else f"${x:,.2f}"


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    d = Inputs()
    flags = {
        "assessments": "assessments_per_month", "hours-manual": "hours_manual", "hours-assisted": "hours_assisted",
        "usable": "usable_share", "hourly": "hourly_cost", "wrong-cost": "wrong_cost", "wrong-prob": "wrong_prob",
        "cost-per-assessment": "cost_per_assessment", "build-hours": "build_hours",
        "upkeep-hours": "upkeep_hours_per_month", "hosting": "hosting_per_month",
    }
    for flag, field in flags.items():
        p.add_argument(f"--{flag}", dest=field, type=float, default=getattr(d, field), help=f"default {getattr(d, field):g}")
    p.add_argument("--json", action="store_true")
    args = vars(p.parse_args())
    as_json = args.pop("json")
    i = Inputs(**args)
    r = compute(i)
    if as_json:
        print(json.dumps({"inputs": asdict(i), "results": r}, indent=2))
        return
    pb = "never at these inputs" if r["payback_months"] is None else f"{r['payback_months']} months"
    be = "not reachable" if r["break_even_assessments_per_month"] is None else str(r["break_even_assessments_per_month"])
    print(f"Hours saved per assessment      {r['hours_saved_per_assessment']}")
    print(f"Labour saved per month          {money(r['monthly_saving'])}")
    print(f"Running cost per month          {money(r['monthly_run_cost'])}")
    print(f"Net benefit per month           {money(r['net_monthly_benefit'])}")
    print(f"One-off build cost              {money(r['build_cost'])}")
    print(f"Payback                         {pb}")
    print(f"Break-even assessments a month  {be}")


if __name__ == "__main__":
    main()
