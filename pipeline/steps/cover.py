"""Step 9 - Cover + caption: ~6 candidate frames -> agent picks the cover and writes captions."""
from __future__ import annotations

import json

from ..claude_cli import run_agent
from ..core import RunContext

NAME = "cover"
OUTPUTS = ["cover.jpg", "caption.json"]
N_CANDIDATES = 6


def candidate_times(duration: float, n: int = N_CANDIDATES) -> list[float]:
    """Evenly spread, skipping the first 8% (fade-in/hook text) and last 8% (fade-out)."""
    return [round(duration * (0.08 + 0.84 * i / (n - 1)), 2) for i in range(n)]


def write_caption(ctx: RunContext, note: str = "") -> dict:
    from ..media import duration_s, extract_frames, extract_full_frame
    video = ctx.path("video.mp4")
    times = candidate_times(duration_s(video))
    frames = extract_frames(video, times, ctx.path("cover_candidates"), prefix="cand", width=540)
    script = ctx.read("script.json")
    fc = ctx.read("factcheck.json", {"final": []})
    sources = [u for c in fc.get("final", []) if c.get("verdict") == "supported" for u in c.get("sources", [])][:6]
    prompt = (
        f"Title: {script['title']}\nMode: {script['mode']}\nHook: {script['hook']['text']}\n"
        f"Script beats:\n{json.dumps([{k: b.get(k) for k in ('narration', 'on_screen_text', 'visual') if b.get(k)} for b in script['beats']], ensure_ascii=False)}\n"
        f"Fact-check source URLs you may cite: {json.dumps(sources)}\n"
        f"There are {len(frames)} candidate cover frames, numbered 0..{len(frames) - 1} in time order."
        + (f"\n\nNOTE FROM THE OWNER: {note}" if note else ""))
    out = run_agent(ctx, "cover-caption", prompt, "agent_cover_caption", images=frames)
    idx = max(0, min(len(times) - 1, int(out["cover_index"])))
    extract_full_frame(video, times[idx], ctx.path("cover.jpg"))
    out.update(cover_time_s=times[idx], thumb_offset_ms=int(times[idx] * 1000),
               hashtags=[h.lstrip("#").replace(" ", "") for h in out["hashtags"]])
    ctx.write("caption.json", out)
    return out


def ig_caption_text(caption: dict) -> str:
    return caption["ig_caption"].strip() + "\n\n" + " ".join(f"#{h}" for h in caption["hashtags"])


def run(ctx: RunContext) -> None:
    write_caption(ctx)
