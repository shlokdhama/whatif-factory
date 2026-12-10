import random

from pipeline.api_fallback import estimate_cost
from pipeline.core import load_config
from pipeline.steps.cover import candidate_times
from pipeline.steps.hook import merge_into_bank, slug
from styles.registry import STYLES, Style, pick, weights

CFG = load_config()


def test_style_picker_single_enabled():
    style, why = pick([])
    assert style.id == "blocky3d"


def test_style_weights_favour_performance():
    styles = [STYLES["blocky3d"], Style("cats", "Cats", "cats", "CATS.md", True)]
    perf = [{"style": "blocky3d", "views": 1000}] * 3 + [{"style": "cats", "views": 100}] * 3
    w = weights(perf, styles)
    assert w["blocky3d"] > w["cats"] > 0
    assert abs(sum(w.values()) - 1) < 1e-9


def test_cost_estimate():
    assert round(estimate_cost(CFG, "sonnet", 1_000_000, 100_000), 2) == 3.0
    assert round(estimate_cost(CFG, "haiku", 1_000_000, 0, searches=10), 2) == 0.2


def test_cover_candidates_avoid_edges():
    t = candidate_times(40)
    assert len(t) == 6 and t[0] > 0 and t[-1] < 40 and t == sorted(t)


def test_hook_bank_merge_dedupes():
    bank = {"patterns": []}
    pats = [{"outlier_id": "1", "pattern_name": "Countdown Hook", "description": "d", "opening_template": "t", "mode_fit": "visual"}]
    outl = {"1": {"account": "a", "multiple": 12}}
    assert merge_into_bank(bank, pats, outl, "2026-12-10") == 1
    assert merge_into_bank(bank, pats, outl, "2026-12-11") == 0
    assert len(bank["patterns"]) == 1 and len(bank["patterns"][0]["sources"]) == 1
    assert slug("Countdown Hook!") == "countdown-hook"
