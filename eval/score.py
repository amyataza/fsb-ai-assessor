"""Score saved runs against the rubric in usecases.jsonl.

    python eval/score.py                        # all modes that have results
    python eval/score.py --price-in 0.10 --price-out 0.50   # USD per million tokens, check the provider first

Per use case: recall of the core practices, precision against core + also_ok, share of citations whose quote
is really on the cited page. Cost needs prices you supply; none are assumed.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

MODES = ["baseline", "crew_no_challenger", "crew"]


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.exists() else []


def score_case(case: dict, row: dict, citation_check) -> dict:
    a = row.get("assessment")
    got = {f["practice"] for f in a["findings"]} if a else set()
    core, ok = set(case["core"]), set(case["core"]) | set(case["also_ok"])
    valid, total = citation_check(a) if a else (0, 0)
    return {
        "recall": len(got & core) / len(core),
        "precision": (len(got & ok) / len(got)) if got else 0.0,
        "cites_valid": valid, "cites_total": total,
        "produced": a is not None,
        "published": row.get("route") == "publish",
        "calls": row.get("calls", 0), "prompt": row.get("prompt_tokens", 0), "completion": row.get("completion_tokens", 0),
        "seconds": row.get("seconds", 0.0),
        "repaired": (row.get("repair") or {}).get("repaired", 0),
        "dropped": (row.get("repair") or {}).get("dropped_citations", 0),
    }


def summarise(scores: list[dict], price_in: float | None, price_out: float | None) -> dict:
    n = len(scores)
    cites = sum(s["cites_total"] for s in scores)
    out = {
        "n": n,
        "produced": sum(s["produced"] for s in scores),
        "published_without_human": sum(s["published"] for s in scores),
        "recall": round(sum(s["recall"] for s in scores) / n, 3),
        "precision": round(sum(s["precision"] for s in scores) / n, 3),
        "citation_validity": round(sum(s["cites_valid"] for s in scores) / cites, 3) if cites else None,
        # v2 repairs quotes in code, so validity after repair is 100% by construction. This is the share that
        # were verbatim BEFORE repair: (kept - repaired) / (kept + dropped).
        "citation_validity_before_repair": round((cites - sum(s["repaired"] for s in scores)) / (cites + sum(s["dropped"] for s in scores)), 3) if cites else None,
        "citations_repaired": sum(s["repaired"] for s in scores),
        "citations_dropped": sum(s["dropped"] for s in scores),
        "avg_calls": round(sum(s["calls"] for s in scores) / n, 1),
        "avg_tokens": round(sum(s["prompt"] + s["completion"] for s in scores) / n),
        "avg_seconds": round(sum(s["seconds"] for s in scores) / n, 1),
    }
    if price_in is not None and price_out is not None:
        cost = sum(s["prompt"] * price_in + s["completion"] * price_out for s in scores) / 1_000_000
        out["avg_cost_usd"] = round(cost / n, 4)
    return out


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--version", choices=["v1", "v2"], default="v2")
    p.add_argument("--set", dest="case_set", choices=["main", "dev"], default="main")
    p.add_argument("--price-in", type=float)
    p.add_argument("--price-out", type=float)
    args = p.parse_args()
    from fsb_assessor.citations import citation_stats
    from fsb_assessor.models import Assessment

    cases = {c["id"]: c for c in load(ROOT / "eval" / ("usecases.jsonl" if args.case_set == "main" else "devcases.jsonl"))}
    folder = ROOT / "eval" / "results" / (args.version if args.case_set == "main" else f"dev_{args.version}")
    summary = {}
    for mode in MODES:
        rows = load(folder / f"{mode}.jsonl")
        if not rows:
            continue
        scores = [
            score_case(cases[r["id"]], r, lambda a: citation_stats(Assessment.model_validate(a))) for r in rows if r["id"] in cases
        ]
        summary[mode] = summarise(scores, args.price_in, args.price_out)
    (folder / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
