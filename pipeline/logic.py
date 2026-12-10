"""Pure functions (no IO). Everything here is unit-tested in tests/."""
from __future__ import annotations

import datetime as dt
import statistics


# ---------- research ----------
def media_metric(m: dict) -> tuple[float | None, str]:
    """The number used to rank a reel: view_count if present, else likes + comments."""
    if m.get("view_count") is not None:
        return float(m["view_count"]), "views"
    if m.get("like_count") is not None or m.get("comments_count") is not None:
        return float((m.get("like_count") or 0) + (m.get("comments_count") or 0)), "engagement"
    return None, "none"


def median_or_none(values: list[float]) -> float | None:
    vals = [v for v in values if v is not None]
    return float(statistics.median(vals)) if vals else None


def find_outliers(media: list[dict], multiplier: float = 10.0) -> tuple[float | None, str, list[dict]]:
    """Return (median, metric_name, outliers). An outlier has metric >= multiplier x median.

    Uses views when every reel has view_count; otherwise falls back to likes+comments for all,
    so the comparison is apples to apples.
    """
    reels = [m for m in media if m.get("media_product_type", "REELS") == "REELS" or m.get("media_type") == "VIDEO"]
    if not reels:
        return None, "none", []
    use_views = all(m.get("view_count") is not None for m in reels)
    def metric(m):
        if use_views:
            return float(m["view_count"])
        return float((m.get("like_count") or 0) + (m.get("comments_count") or 0))
    values = [metric(m) for m in reels]
    med = median_or_none(values)
    name = "views" if use_views else "engagement"
    if not med:
        return med, name, []
    out = []
    for m, v in zip(reels, values):
        if v >= multiplier * med:
            out.append({**m, "_metric": v, "multiple": round(v / med, 2)})
    out.sort(key=lambda m: -m["multiple"])
    return med, name, out


# ---------- analytics ----------
def classify(views: float, history: list[float], hit_mult: float = 1.5, flop_mult: float = 0.6,
             window: int = 15) -> tuple[str, float | None]:
    """Classify a post against the median of the previous `window` posts' views.

    Returns (label, median) with label in {"hit", "flop", "normal", "baseline"}; "baseline"
    when there is no history yet.
    """
    recent = [h for h in history if h is not None][-window:]
    med = median_or_none(recent)
    if not med:
        return "baseline", med
    if views >= hit_mult * med:
        return "hit", med
    if views <= flop_mult * med:
        return "flop", med
    return "normal", med


def due_for_measurement(posted_at: str, now: dt.datetime, hours: int = 72) -> bool:
    t = dt.datetime.fromisoformat(posted_at)
    if t.tzinfo is None:
        t = t.replace(tzinfo=now.tzinfo)
    return now - t >= dt.timedelta(hours=hours)


def mode_comparison(posts: list[dict], min_each: int = 5) -> dict | None:
    by = {"voiceover": [], "visual": []}
    for p in posts:
        if p.get("mode") in by and p.get("views") is not None:
            by[p["mode"]].append(float(p["views"]))
    if any(len(v) < min_each for v in by.values()):
        return None
    vo, vi = statistics.median(by["voiceover"]), statistics.median(by["visual"])
    return {"voiceover": {"n": len(by["voiceover"]), "median_views": vo},
            "visual": {"n": len(by["visual"]), "median_views": vi},
            "leader": "voiceover" if vo >= vi else "visual",
            "ratio": round(max(vo, vi) / max(min(vo, vi), 1), 2)}


# ---------- scheduling ----------
def parse_hhmm(s: str) -> dt.time:
    h, m = s.split(":")
    return dt.time(int(h), int(m))


def should_post(approval: dict | None, posted: dict | None, now: dt.datetime, posting_time: str) -> tuple[bool, str]:
    if posted and posted.get("instagram") and posted.get("youtube"):
        return False, "already posted"
    if not approval or approval.get("status") != "approved":
        return False, f"not approved ({(approval or {}).get('status', 'no approval yet')})"
    if now.time() < parse_hhmm(posting_time):
        return False, f"before posting time {posting_time}"
    return True, "ok"


# ---------- script ----------
def mode_streak(history_modes: list[str]) -> tuple[str | None, int]:
    """(mode, length) of the current run of identical modes at the end of history."""
    if not history_modes:
        return None, 0
    last, n = history_modes[-1], 0
    for m in reversed(history_modes):
        if m != last:
            break
        n += 1
    return last, n


def forced_mode(history_modes: list[str], max_streak: int = 3) -> str | None:
    """If the last `max_streak` posts all share a mode, return the other mode."""
    mode, n = mode_streak(history_modes)
    if mode and n >= max_streak:
        return "visual" if mode == "voiceover" else "voiceover"
    return None


def text_card_seconds(text: str, per_word: float = 0.3, minimum: float = 1.2) -> float:
    n = len([w for w in text.split() if w.strip()])
    return round(max(minimum, n * per_word), 2)


def layout_text_cards(beats: list[dict], per_word: float = 0.3, minimum: float = 1.2) -> list[dict]:
    """Visual mode: place each beat's on_screen_text inside its beat.

    The card shows for max(min, words x per_word) seconds, starting slightly after the beat
    starts, clamped so it never runs past the beat's end (beats are lengthened if too short).
    """
    events, t = [], 0.0
    for b in beats:
        dur = float(b["duration_s"])
        text = (b.get("on_screen_text") or "").strip()
        need = text_card_seconds(text, per_word, minimum) + 0.3 if text else 0
        if need > dur:
            dur = need
        b["start"], b["end"] = round(t, 3), round(t + dur, 3)
        if text:
            start = t + min(0.15, dur * 0.1)
            show = max(text_card_seconds(text, per_word, minimum), min(dur - 0.3, dur * 0.85))
            events.append({"text": text, "start": round(start, 3), "end": round(min(start + show, t + dur - 0.05), 3),
                           "beat_id": b["id"], "kind": "card"})
        t += dur
    return events
