"""Visual style registry.

A style is a renderer component library + a guide the coder agent reads. To add one:
  1. build its components in renderer/src/<style>/ (see renderer/src/blocky for the pattern),
  2. write renderer/<STYLE>_GUIDE.md,
  3. register it below with enabled=True.
The picker weights enabled styles by past performance (median views from memory/performance.json).
"""
from __future__ import annotations

import random
import statistics
from dataclasses import dataclass


@dataclass(frozen=True)
class Style:
    id: str
    name: str
    library_dir: str      # renderer/src/<dir>
    guide: str            # renderer/<GUIDE>.md
    enabled: bool = True
    description: str = ""


STYLES: dict[str, Style] = {
    "blocky3d": Style("blocky3d", "Blocky 3D", "blocky", "BLOCKY_GUIDE.md", True,
                      "Chunky voxel worlds, flat colours, soft shadows, warm rim light."),
    # Future styles (disabled until their libraries exist):
    "cats": Style("cats", "Cat Explainers", "cats", "CATS_GUIDE.md", False, "Cartoon cats acting out the science."),
    "linocut": Style("linocut", "Linocut", "linocut", "LINOCUT_GUIDE.md", False, "Two-tone print texture, bold carved lines."),
    "stick": Style("stick", "Stick Figures", "stick", "STICK_GUIDE.md", False, "Minimal stick figures on paper."),
}


def enabled_styles() -> list[Style]:
    return [s for s in STYLES.values() if s.enabled]


def weights(performance: list[dict], styles: list[Style], explore: float = 0.15) -> dict[str, float]:
    """Weight = median views of the style's posts (styles with no data get the overall median),
    plus an exploration floor so a new style still gets picked sometimes."""
    views_by = {s.id: [p["views"] for p in performance if p.get("style") == s.id and p.get("views") is not None]
                for s in styles}
    all_views = [v for vs in views_by.values() for v in vs]
    base = statistics.median(all_views) if all_views else 1.0
    raw = {sid: (statistics.median(vs) if vs else base) for sid, vs in views_by.items()}
    total = sum(raw.values()) or 1.0
    n = len(styles)
    return {sid: (1 - explore) * v / total + explore / n for sid, v in raw.items()}


def pick(performance: list[dict], default: str = "blocky3d", rng: random.Random | None = None) -> tuple[Style, str]:
    styles = enabled_styles()
    if len(styles) == 1:
        return styles[0], "only enabled style"
    if not styles:
        return STYLES[default], "no styles enabled; using default"
    w = weights(performance, styles)
    rng = rng or random.Random()
    choice = rng.choices(styles, weights=[w[s.id] for s in styles])[0]
    return choice, f"weighted pick {({k: round(v, 3) for k, v in w.items()})}"
