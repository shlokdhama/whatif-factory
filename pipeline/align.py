"""faster-whisper (CPU, int8) word timestamps, aligned back onto the script's own words."""
from __future__ import annotations

import difflib
import re
from pathlib import Path

from .models import models_dir

_models: dict = {}


def _model(cfg: dict, size: str | None = None):
    size = size or cfg["voice"]["whisper_model"]
    if size not in _models:
        from faster_whisper import WhisperModel
        _models[size] = WhisperModel(size, device="cpu", compute_type="int8",
                                     download_root=str(models_dir(cfg) / "whisper"))
    return _models[size]


def transcribe_words(cfg: dict, audio: Path, max_seconds: float | None = None) -> list[dict]:
    kwargs = {"word_timestamps": True, "vad_filter": False, "language": "en", "beam_size": 5}
    if max_seconds:
        kwargs["clip_timestamps"] = [0, max_seconds]
    segments, _ = _model(cfg).transcribe(str(audio), **kwargs)
    words = []
    for seg in segments:
        for w in seg.words or []:
            if max_seconds and w.start >= max_seconds:
                continue
            words.append({"text": w.word.strip(), "start": round(w.start, 3), "end": round(w.end, 3)})
    return words


def transcribe_text(cfg: dict, audio: Path, max_seconds: float | None = None) -> str:
    return " ".join(w["text"] for w in transcribe_words(cfg, audio, max_seconds)).strip()


def _norm(w: str) -> str:
    return re.sub(r"[^a-z0-9]", "", w.lower())


def align_script_words(script_words: list[str], heard: list[dict], line_spans: list[tuple[float, float, int]] | None = None) -> list[dict]:
    """Give every script word a time, using whisper's words where they match.

    Unmatched script words are interpolated between their matched neighbours, so the
    captions always show the script's exact spelling (numbers, names) with real timing.
    """
    a = [_norm(w) for w in script_words]
    b = [_norm(w["text"]) for w in heard]
    times: list[tuple[float, float] | None] = [None] * len(script_words)
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                times[i1 + k] = (heard[j1 + k]["start"], heard[j1 + k]["end"])
        elif tag == "replace" and j2 > j1:
            # spread the heard span evenly over the script words ("1,000" vs "one thousand")
            s, e = heard[j1]["start"], heard[j2 - 1]["end"]
            n = i2 - i1
            for k in range(n):
                times[i1 + k] = (s + (e - s) * k / n, s + (e - s) * (k + 1) / n)
    # interpolate gaps
    n = len(times)
    i = 0
    while i < n:
        if times[i] is not None:
            i += 1
            continue
        j = i
        while j < n and times[j] is None:
            j += 1
        left = times[i - 1][1] if i > 0 else (heard[0]["start"] if heard else 0.0)
        right = times[j][0] if j < n else (heard[-1]["end"] if heard else left + 0.3 * (j - i))
        if right <= left:
            right = left + 0.25 * (j - i)
        step = (right - left) / (j - i)
        for k in range(i, j):
            times[k] = (left + step * (k - i), left + step * (k - i + 1))
        i = j
    out = [{"text": w, "start": round(t[0], 3), "end": round(max(t[1], t[0] + 0.05), 3)}
           for w, t in zip(script_words, times)]
    # monotonic
    for k in range(1, len(out)):
        if out[k]["start"] < out[k - 1]["start"]:
            out[k]["start"] = out[k - 1]["start"]
            out[k]["end"] = max(out[k]["end"], out[k]["start"] + 0.05)
    return out
