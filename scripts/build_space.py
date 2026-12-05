"""Assemble the Hugging Face Space folder (./space) from this repository.

    python scripts/build_space.py [--rag-commit SHA]

The Space is a Docker Space: it runs app.py with the same source as this repo. The folder is generated and
git-ignored; upload it with `hf upload` (see the README).
"""
import argparse
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "space"
FSB_RAG_REPO = ROOT.parent / "FSB AI Assistant"


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--rag-commit", help="project 1 commit to pin; default is HEAD of ../FSB AI Assistant")
    args = p.parse_args()
    commit = args.rag_commit or subprocess.check_output(["git", "-C", str(FSB_RAG_REPO), "rev-parse", "HEAD"], text=True).strip()

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    for name in ("README.md", "requirements.txt"):
        shutil.copy(ROOT / "space_template" / name, OUT / name)
    (OUT / "Dockerfile").write_text((ROOT / "space_template" / "Dockerfile").read_text().replace("__FSB_RAG_COMMIT__", commit))
    shutil.copy(ROOT / "app.py", OUT / "app.py")
    shutil.copytree(ROOT / "src" / "fsb_assessor", OUT / "src" / "fsb_assessor", ignore=shutil.ignore_patterns("__pycache__"))
    results = OUT / "eval" / "results" / "v2"
    results.mkdir(parents=True)
    shutil.copy(ROOT / "eval" / "results" / "v2" / "summary.json", results / "summary.json")
    print(f"Space folder ready at {OUT} (project 1 pinned to {commit[:7]})")


if __name__ == "__main__":
    main()
