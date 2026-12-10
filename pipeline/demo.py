"""Build the two demo episodes' timelines with the real voice step (Kokoro + whisper for the voiceover one).

    python -m pipeline.demo            # writes renderer/src/episodes/demo-*/timeline.json (+ voice.wav)
    python -m pipeline.steps.render --episode demo-moon --out out/demo_voiceover.mp4
    python -m pipeline.steps.render --episode demo-earth-stop --out out/demo_visual.mp4
"""
from __future__ import annotations

from .core import FIXTURES, RunContext, read_json, setup_logging, load_config
from .steps import voice
from .steps.render import install_timeline

DEMOS = ["demo-moon", "demo-earth-stop"]


def build(name: str) -> None:
    ctx = RunContext(date=name)
    ctx.write("script.json", read_json(FIXTURES / "demos" / f"{name}.json"))
    voice.run(ctx)
    tl = ctx.read("timeline.json")
    install_timeline(name, tl, ctx.path("voice.wav") if tl["audio"].get("voice") else None)
    print(f"{name}: {tl['mode']} {tl['duration_s']}s")


if __name__ == "__main__":
    setup_logging(load_config(), "demo", "demo")
    for d in DEMOS:
        build(d)
