"""Kokoro TTS (kokoro-onnx, local, free). One WAV for the whole narration."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import soundfile as sf

from .models import kokoro_paths

_kokoro = None


def _engine(cfg: dict):
    global _kokoro
    if _kokoro is None:
        from kokoro_onnx import Kokoro
        model, voices = kokoro_paths(cfg)
        if not model.exists():
            raise FileNotFoundError("Kokoro model missing. Run: python -m pipeline.models --download")
        _kokoro = Kokoro(str(model), str(voices))
    return _kokoro


def synthesize_lines(cfg: dict, lines: list[str], out_wav: Path, gap_s: float = 0.22,
                     lead_in_s: float = 0.15, tail_s: float = 0.6) -> list[dict]:
    """Synthesize each line, join them with short pauses, write one WAV.

    Returns per-line spans: [{index, start, end}] in seconds.
    """
    k = _engine(cfg)
    voice, speed = cfg["voice"]["voice"], float(cfg["voice"].get("speed", 1.0))
    chunks, spans, t, sr = [], [], 0.0, 24000
    chunks.append(np.zeros(int(lead_in_s * sr), dtype=np.float32))
    t += lead_in_s
    for i, line in enumerate(lines):
        samples, sr = k.create(line, voice=voice, speed=speed, lang="en-us")
        samples = np.asarray(samples, dtype=np.float32)
        dur = len(samples) / sr
        spans.append({"index": i, "start": round(t, 3), "end": round(t + dur, 3)})
        chunks.append(samples)
        t += dur
        pause = gap_s * (2.0 if line.rstrip().endswith(("?", "!", ".")) else 1.0)
        chunks.append(np.zeros(int(pause * sr), dtype=np.float32))
        t += pause
    chunks.append(np.zeros(int(tail_s * sr), dtype=np.float32))
    audio = np.concatenate(chunks)
    peak = float(np.max(np.abs(audio))) or 1.0
    audio = audio / peak * 0.89  # about -1 dBFS
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_wav), audio, sr, subtype="PCM_16")
    return spans
