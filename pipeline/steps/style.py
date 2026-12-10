"""Step 6 - Style: pick the visual style (always blocky3d for now)."""
from __future__ import annotations

from styles.registry import pick

from ..core import RunContext

NAME = "style"
OUTPUTS = ["style.json"]


def run(ctx: RunContext) -> None:
    perf = ctx.mem_read("performance.json", {"posts": []}).get("posts", [])
    style, reason = pick(perf, ctx.cfg["style"]["default"])
    ctx.write("style.json", {"style": style.id, "library_dir": style.library_dir, "guide": style.guide, "reason": reason})
