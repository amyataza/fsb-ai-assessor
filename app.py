"""Local web UI: run the single call and the crew on one use case and compare them.

    pip install -e ".[ui]"
    PYTHONPATH=src python app.py          # http://127.0.0.1:7860

Each assessment spends a little on the model provider (about $0.001 for the single call, $0.004 for the crew at the
prices in the README). Do not enter confidential data: the provider logs prompts.
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))  # lets `python app.py` work with no PYTHONPATH, as on a Space
os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")
os.environ.setdefault("OTEL_SDK_DISABLED", "true")
if os.environ.get("SPACE_ID"):  # running on a Hugging Face Space: public, so spending is capped
    os.environ.setdefault("ASSESSOR_MODEL", "deepseek/deepseek-v4.1-flash")
    os.environ.setdefault("CREWAI_STORAGE_DIR", "/tmp/crewai")
    os.environ.setdefault("UI_MAX_RUNS", "60")
    os.environ.setdefault("UI_PER_CLIENT_HOURLY", "4")

import gradio as gr  # noqa: E402

from fsb_assessor import ui_core as core  # noqa: E402
MODES = ["Compare both", "Single call only", "Full crew only"]
NOTICE = (
    "Unofficial and non-commercial; not affiliated with or endorsed by the FSB. "
    "Quotes come from the FSB report *Sound Practices for Responsible Adoption of AI*. "
    "The model provider logs prompts: do not enter confidential data."
)


def client_id(request: gr.Request | None) -> str:
    """Behind a proxy the real visitor address is the first X-Forwarded-For entry."""
    if request is None:
        return "local"
    fwd = (request.headers or {}).get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "local")


def assess(use_case: str, mode: str, request: gr.Request):
    """A generator: the single call shows as soon as it finishes, then the crew."""
    blank = ("", "")
    try:
        text = core.clean(use_case)
        core.reserve_run(client_id(request))
    except core.InputRefused as e:
        raise gr.Error(str(e))
    left = right = blank
    if mode in ("Compare both", "Single call only"):
        yield ("*Running the single call…*", "", *right)
        try:
            o = core.run_single(text)
            left = (o.brief, o.stats_line())
        except Exception as e:  # show the failure; do not hide it
            left = (f"The single call failed: {type(e).__name__}: {str(e)[:200]}", "")
    if mode in ("Compare both", "Full crew only"):
        yield (*left, "*Running the crew: about seven model calls, roughly half a minute…*", "")
        try:
            o = core.run_crew(text)
            right = (o.brief, o.stats_line())
        except Exception as e:
            right = (f"The crew failed: {type(e).__name__}: {str(e)[:200]}", "")
    yield (*left, *right)


def saved_results():
    path = ROOT / "eval" / "results" / "v2" / "summary.json"
    if not path.exists():
        return []
    s = json.loads(path.read_text())
    rows = [("Recall of core practices", "recall", "{:.3f}"), ("Precision (core + acceptable)", "precision", "{:.3f}"),
            ("Published without human review", "published_without_human", "{}"), ("Model calls per case", "avg_calls", "{}"),
            ("Seconds per case", "avg_seconds", "{}"), ("Cost per case (USD)", "avg_cost_usd", "{:.4f}")]
    names = {"baseline": "Single call", "crew_no_challenger": "Crew without Challenger", "crew": "Full crew"}
    return [[label, *[fmt.format(s[m][key]) for m in names]] for label, key, fmt in rows]


with gr.Blocks(title="Crew or single prompt? FSB use-case assessment") as demo:
    gr.Markdown(
        "# Does a crew of AI agents beat one good prompt?\n"
        "Describe an AI use case. Both setups check it against the FSB's 12 sound practices and cite the report. "
        "On 25 test cases they found the right practices about equally often; the crew cost about 5 times more.\n\n" + NOTICE
    )
    with gr.Tab("Assess a use case"):
        use_case = gr.Textbox(label="Use case", lines=3, max_lines=8, placeholder="e.g. A chatbot that explains loan declines to customers")
        mode = gr.Radio(MODES, value=MODES[0], label="Run")
        go = gr.Button("Assess", variant="primary")
        gr.Examples(core.EXAMPLES, inputs=use_case, label="Try one")
        with gr.Row(equal_height=False):
            with gr.Column():
                gr.Markdown("## Single call")
                left_stats = gr.Markdown()
                left = gr.Markdown()
            with gr.Column():
                gr.Markdown("## Full crew")
                right_stats = gr.Markdown()
                right = gr.Markdown()
        go.click(assess, [use_case, mode], [left, left_stats, right, right_stats])
    with gr.Tab("Saved results (25 cases)"):
        gr.Markdown(
            "Measured on 25 use cases, one run each, against an expert-style rubric drafted with Claude. "
            "A tie on recall is the headline; see the README for limits."
        )
        gr.Dataframe(saved_results(), headers=["", "Single call", "Crew without Challenger", "Full crew"], interactive=False)

if __name__ == "__main__":
    demo.queue(default_concurrency_limit=2).launch(
        server_name=os.environ.get("GRADIO_SERVER_NAME", "127.0.0.1"), server_port=int(os.environ.get("GRADIO_SERVER_PORT", "7860")), theme=gr.themes.Soft()
    )
