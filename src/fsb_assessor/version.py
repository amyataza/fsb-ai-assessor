"""Which prompt set runs. v1 is the first design, kept so its results can be reproduced; v2 is the tuned one."""
import os


def prompts_version() -> str:
    v = os.getenv("PROMPTS_VERSION", "v2").strip().lower()
    if v not in ("v1", "v2"):
        raise ValueError(f"PROMPTS_VERSION must be v1 or v2, got {v!r}")
    return v
