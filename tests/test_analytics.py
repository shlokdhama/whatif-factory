import datetime as dt
from zoneinfo import ZoneInfo

from pipeline.logic import classify, due_for_measurement, mode_comparison

IST = ZoneInfo("Asia/Kolkata")


def test_baseline_without_history():
    assert classify(1000, []) == ("baseline", None)


def test_hit_flop_normal_thresholds():
    hist = [100] * 15
    assert classify(150, hist)[0] == "hit"      # exactly 1.5x
    assert classify(149, hist)[0] == "normal"
    assert classify(60, hist)[0] == "flop"      # exactly 0.6x
    assert classify(61, hist)[0] == "normal"


def test_median_uses_last_window_only():
    hist = [10_000] * 10 + [100] * 15
    label, med = classify(160, hist, window=15)
    assert med == 100 and label == "hit"


def test_custom_thresholds():
    assert classify(200, [100] * 5, hit_mult=2.5)[0] == "normal"
    assert classify(80, [100] * 5, flop_mult=0.8)[0] == "flop"


def test_due_after_72h():
    posted = dt.datetime(2026, 12, 10, 19, 0, tzinfo=IST).isoformat()
    assert not due_for_measurement(posted, dt.datetime(2026, 12, 13, 18, 59, tzinfo=IST))
    assert due_for_measurement(posted, dt.datetime(2026, 12, 13, 19, 0, tzinfo=IST))


def test_mode_comparison_needs_five_each():
    posts = [{"mode": "voiceover", "views": 100}] * 5 + [{"mode": "visual", "views": 300}] * 4
    assert mode_comparison(posts) is None
    posts.append({"mode": "visual", "views": 300})
    comp = mode_comparison(posts)
    assert comp["leader"] == "visual" and comp["ratio"] == 3.0
