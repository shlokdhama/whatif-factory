import datetime as dt
from zoneinfo import ZoneInfo

from pipeline.logic import forced_mode, mode_streak, should_post

IST = ZoneInfo("Asia/Kolkata")
T = lambda h, m=0: dt.datetime(2026, 12, 10, h, m, tzinfo=IST)


def test_not_before_posting_time():
    ok, why = should_post({"status": "approved"}, {}, T(18, 59), "19:00")
    assert not ok and "before" in why


def test_posts_when_approved_and_time_passed():
    assert should_post({"status": "approved"}, None, T(19, 0), "19:00") == (True, "ok")


def test_needs_approval():
    assert not should_post({"status": "pending"}, {}, T(20), "19:00")[0]
    assert not should_post({"status": "skipped"}, {}, T(20), "19:00")[0]
    assert not should_post(None, {}, T(20), "19:00")[0]


def test_not_twice_but_retries_partial():
    done = {"instagram": {"id": "1"}, "youtube": {"id": "2"}}
    assert not should_post({"status": "approved"}, done, T(20), "19:00")[0]
    assert should_post({"status": "approved"}, {"instagram": {"id": "1"}}, T(20), "19:00")[0]


def test_mode_streak_and_forcing():
    assert mode_streak([]) == (None, 0)
    assert mode_streak(["visual", "voiceover", "voiceover"]) == ("voiceover", 2)
    assert forced_mode(["voiceover"] * 3) == "visual"
    assert forced_mode(["visual"] * 3) == "voiceover"
    assert forced_mode(["visual", "visual", "voiceover"]) is None
    assert forced_mode(["visual"] * 2) is None
