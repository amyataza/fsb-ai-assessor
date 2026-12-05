import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "eval"))

from fsb_assessor.citations import invalid_citations  # noqa: E402
from fsb_assessor.models import Assessment, Citation, Finding  # noqa: E402
from fsb_assessor.render import render_brief  # noqa: E402
import score  # noqa: E402


def finding(practice=10, quote="mechanisms enabling human intervention to halt or constrain AI operations", page=55):
    return Finding(practice=practice, why_it_applies="x", status="partly_addressed", next_question="q",
                   citations=[Citation(page=page, quote=quote)])


def test_rubric_file_is_well_formed():
    rows = [json.loads(line) for line in (ROOT / "eval" / "usecases.jsonl").read_text().splitlines() if line.strip()]
    assert len(rows) == 25 and len({r["id"] for r in rows}) == 25
    for r in rows:
        assert set(r["core"]) <= set(range(1, 13)) and set(r["also_ok"]) <= set(range(1, 13))
        assert not set(r["core"]) & set(r["also_ok"]) and r["core"]


def test_real_quote_passes_and_fake_quote_fails():
    assert invalid_citations(Assessment(findings=[finding()], confidence=0.7)) == []
    bad = invalid_citations(Assessment(findings=[finding(quote="invented words that are not in the report at all")], confidence=0.7))
    assert len(bad) == 1


def test_nonexistent_page_fails():
    assert invalid_citations(Assessment(findings=[finding(page=500)], confidence=0.7))


def test_score_recall_and_precision():
    case = {"core": [1, 2], "also_ok": [3]}
    row = {"assessment": {"findings": [{"practice": 1}, {"practice": 3}, {"practice": 9}]}, "route": "publish", "calls": 4}
    s = score.score_case(case, row, lambda a: (3, 3))
    assert s["recall"] == 0.5 and s["precision"] == pytest.approx(2 / 3) and s["published"]


def test_failed_run_scores_zero_not_crash():
    s = score.score_case({"core": [1], "also_ok": []}, {"assessment": None, "route": "failed"}, lambda a: (0, 0))
    assert s["recall"] == 0 and s["precision"] == 0 and not s["produced"]


def test_brief_marks_human_review():
    a = Assessment(findings=[finding()], confidence=0.4)
    assert "Needs human review" in render_brief("uc", a, needs_review=True)
    assert "Needs human review" not in render_brief("uc", a, needs_review=False)


def test_roi_arithmetic():
    spec = importlib.util.spec_from_file_location("roi", ROOT / "scripts" / "roi.py")
    roi = importlib.util.module_from_spec(spec)
    sys.modules["roi"] = roi
    spec.loader.exec_module(roi)
    i = roi.Inputs(assessments_per_month=10, hours_manual=4, hours_assisted=1, usable_share=0.75, hourly_cost=100,
                   cost_per_assessment=1, build_hours=10, upkeep_hours_per_month=1, hosting_per_month=0)
    r = roi.compute(i)
    assert r["hours_saved_per_assessment"] == 2.0  # 4 - (1 + 0.25*4)
    assert r["monthly_saving"] == 2000.0
    assert r["monthly_run_cost"] == 110.0  # 10 model + 100 upkeep
    assert r["net_monthly_benefit"] == 1890.0
    assert r["payback_months"] == 0.5
