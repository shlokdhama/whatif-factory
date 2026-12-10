"""Pipeline steps. Each module exposes NAME, OUTPUTS and run(ctx)."""
from . import (approval, cover, factcheck, hook, render, research, script, strategy, style,
               voice)

# Daily build order (the Post / Analytics / Learn steps run as separate scheduled jobs).
BUILD_STEPS = [research, hook, strategy, script, factcheck, style, voice, render, cover, approval]
BY_NAME = {m.NAME: m for m in BUILD_STEPS}
