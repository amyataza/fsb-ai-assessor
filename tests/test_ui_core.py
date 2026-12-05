"""Offline tests for the UI's guards and cost maths. No model call and no Gradio import."""
import pytest

from fsb_assessor import ui_core as core


def test_clean_rejects_short_and_long():
    with pytest.raises(core.InputRefused):
        core.clean("too short")
    with pytest.raises(core.InputRefused):
        core.clean("x " * (core.MAX_CHARS))
    assert core.clean("  A chatbot   that explains\nloan declines  ") == "A chatbot that explains loan declines"


def test_run_budget(monkeypatch):
    monkeypatch.setattr(core, "MAX_RUNS", 2)
    core.reset_runs()
    core.reserve_run()
    core.reserve_run()
    with pytest.raises(core.InputRefused):
        core.reserve_run()
    core.reset_runs()


def test_cost_uses_list_prices(monkeypatch):
    monkeypatch.setattr(core, "PRICE_IN", 0.05)
    monkeypatch.setattr(core, "PRICE_OUT", 0.48)
    assert core.cost_usd(1_000_000, 1_000_000) == pytest.approx(0.53)


def test_stats_line_marks_review():
    o = core.Outcome("b", "human_review", 7, 33220, 28.7, 0.0041)
    assert "Needs human review" in o.stats_line() and "7 model calls" in o.stats_line()
    assert "always publishes" in core.Outcome("b", "single_call", 1, 3634, 7.5, 0.0008).stats_line()
