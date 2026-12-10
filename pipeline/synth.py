"""Procedural music beds and sound effects (numpy only), so the pipeline never depends on
third-party audio. Everything generated here is original and released CC0.

    python -m pipeline.synth       # (re)generate assets/music/gen_*.wav and assets/sfx/*.wav
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import soundfile as sf

from .core import ROOT

SR = 44100
rng = np.random.default_rng(7)


def t_axis(sec: float) -> np.ndarray:
    return np.arange(int(sec * SR)) / SR


def env_adsr(n: int, a=0.01, d=0.1, s=0.7, r=0.2) -> np.ndarray:
    a, d, r = int(a * SR), int(d * SR), int(r * SR)
    sus = max(n - a - d - r, 0)
    e = np.concatenate([np.linspace(0, 1, a, endpoint=False), np.linspace(1, s, d, endpoint=False),
                        np.full(sus, s), np.linspace(s, 0, r)])
    return np.pad(e, (0, max(0, n - len(e))))[:n]


def lowpass(x: np.ndarray, cutoff: float) -> np.ndarray:
    """One-pole low-pass (cheap, fine for pads/noise)."""
    a = np.exp(-2 * np.pi * cutoff / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):  # small buffers only
        acc = (1 - a) * x[i] + a * acc
        y[i] = acc
    return y


def lowpass_fast(x: np.ndarray, cutoff: float) -> np.ndarray:
    """FFT brick-ish low-pass with a soft roll-off; fast for long buffers."""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    X *= 1 / (1 + (f / cutoff) ** 4)
    return np.fft.irfft(X, n=len(x))


def bandpass_fast(x, lo, hi):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    X *= (1 / (1 + (f / hi) ** 4)) * (1 / (1 + (lo / np.maximum(f, 1)) ** 4))
    return np.fft.irfft(X, n=len(x))


def reverb(x: np.ndarray, seconds=2.2, mix=0.35) -> np.ndarray:
    n = int(seconds * SR)
    ir = rng.standard_normal(n) * np.exp(-np.linspace(0, 7, n))
    ir = lowpass_fast(ir, 5000)
    ir /= np.sqrt(np.sum(ir ** 2))
    wet = np.fft.irfft(np.fft.rfft(x, len(x) + n) * np.fft.rfft(ir, len(x) + n))[: len(x)]
    return (1 - mix) * x + mix * wet


def norm(x: np.ndarray, peak=0.9) -> np.ndarray:
    m = np.max(np.abs(x)) or 1
    return x / m * peak


def midi(n: float) -> float:
    return 440 * 2 ** ((n - 69) / 12)


def saw_soft(freq, t, harmonics=12):
    y = np.zeros_like(t)
    for k in range(1, harmonics + 1):
        y += np.sin(2 * np.pi * freq * k * t) / k * (0.85 ** k)
    return y


def pad_chord(notes, t, detune=0.12):
    y = np.zeros_like(t)
    for n in notes:
        for d in (-detune, 0, detune):
            y += saw_soft(midi(n + d * 0.1), t, 8)
    return y


def stereo(x: np.ndarray, width=0.15) -> np.ndarray:
    d = int(0.011 * SR)
    left = x
    right = np.concatenate([x[d:], np.zeros(d)]) * (1 - width) + x * width
    return np.stack([left, right], axis=1)


# ---------------- music ----------------
def music_bed(progression, bpm, seconds, arp=True, pulse=True, bass=True, bright=2400, arp_oct=12) -> np.ndarray:
    t_total = t_axis(seconds)
    out = np.zeros_like(t_total)
    beat = 60 / bpm
    bar = beat * 4
    chord_len = bar * 2
    i = 0
    pos = 0.0
    while pos < seconds:
        notes = progression[i % len(progression)]
        n = int(min(chord_len, seconds - pos) * SR)
        t = np.arange(n) / SR
        seg = pad_chord(notes, t) * env_adsr(n, 0.8, 0.5, 0.8, 0.9) * 0.18
        if bass:
            b = np.sin(2 * np.pi * midi(notes[0] - 12) * t) + 0.3 * np.sin(2 * np.pi * midi(notes[0] - 12) * 2 * t)
            seg += b * env_adsr(n, 0.05, 0.3, 0.75, 0.5) * 0.35
        if arp:
            step = beat / 2
            k = 0
            while k * step < n / SR:
                s0 = int(k * step * SR)
                ln = int(step * 0.9 * SR)
                if s0 + ln > n:
                    break
                note = notes[k % len(notes)] + arp_oct + (12 if (k // len(notes)) % 2 else 0)
                tt = np.arange(ln) / SR
                tone = (np.sin(2 * np.pi * midi(note) * tt) + 0.25 * np.sin(2 * np.pi * midi(note) * 3 * tt))
                seg[s0:s0 + ln] += tone * np.exp(-tt * 9) * 0.10
                k += 1
        if pulse:
            k = 0
            while k * beat < n / SR:
                s0 = int(k * beat * SR)
                ln = min(int(0.25 * SR), n - s0)
                tt = np.arange(ln) / SR
                kick = np.sin(2 * np.pi * (50 + 90 * np.exp(-tt * 30)) * tt) * np.exp(-tt * 12)
                seg[s0:s0 + ln] += kick * 0.35
                k += 1
        a = int(pos * SR)
        out[a:a + n] += seg[: len(out) - a]
        pos += chord_len
        i += 1
    out = lowpass_fast(out, bright)
    out = reverb(out, 2.5, 0.3)
    fade = int(1.5 * SR)
    out[:fade] *= np.linspace(0, 1, fade)
    out[-fade:] *= np.linspace(1, 0, fade)
    return stereo(norm(out, 0.8))


MUSIC = {
    # name: (progression as midi chords, bpm, options)
    "epic":       ([[45, 52, 57, 60], [41, 48, 53, 57], [48, 55, 60, 64], [43, 50, 55, 59]], 96, {}),
    "mysterious": ([[45, 52, 55, 60], [44, 51, 55, 60], [41, 48, 53, 56], [40, 47, 52, 56]], 80, {"pulse": False, "bright": 1800}),
    "tense":      ([[40, 47, 52, 55], [40, 46, 52, 55], [41, 48, 51, 56], [39, 46, 51, 54]], 120, {"bright": 2000}),
    "wonder":     ([[48, 55, 60, 64], [45, 52, 57, 60], [41, 48, 53, 57], [43, 50, 55, 62]], 88, {"pulse": False, "bright": 3200}),
    "upbeat":     ([[48, 55, 60, 64], [43, 50, 55, 59], [45, 52, 57, 60], [41, 48, 53, 57]], 112, {"bright": 3500}),
}


# ---------------- sfx ----------------
def sfx_whoosh(sec=0.9):
    t = t_axis(sec)
    noise = rng.standard_normal(len(t))
    out = np.zeros_like(t)
    # sweep band through chunks
    chunks = 24
    L = len(t) // chunks
    for c in range(chunks):
        f = 300 + 3500 * np.sin(np.pi * c / chunks)
        seg = bandpass_fast(noise[c * L:(c + 1) * L + 512], f * 0.6, f * 1.4)[:L]
        out[c * L:c * L + len(seg)] = seg
    out *= np.sin(np.pi * t / sec) ** 2
    return norm(reverb(out, 0.8, 0.2), 0.8)


def sfx_rumble(sec=3.0):
    t = t_axis(sec)
    x = lowpass_fast(rng.standard_normal(len(t)), 90) * 6
    x += 0.4 * np.sin(2 * np.pi * 38 * t) * (1 + 0.3 * np.sin(2 * np.pi * 3 * t))
    x *= env_adsr(len(t), 0.4, 0.3, 0.9, 0.9)
    return norm(x, 0.9)


def sfx_impact(sec=1.6):
    t = t_axis(sec)
    thump = np.sin(2 * np.pi * (40 + 120 * np.exp(-t * 18)) * t) * np.exp(-t * 4)
    crack = bandpass_fast(rng.standard_normal(len(t)), 800, 6000) * np.exp(-t * 25) * 0.6
    debris = lowpass_fast(rng.standard_normal(len(t)), 1500) * np.exp(-t * 3) * 0.6
    return norm(reverb(thump + crack + debris, 1.6, 0.25), 0.95)


def sfx_boom(sec=3.0):
    t = t_axis(sec)
    x = np.sin(2 * np.pi * (30 + 60 * np.exp(-t * 6)) * t) * np.exp(-t * 1.4)
    x += lowpass_fast(rng.standard_normal(len(t)), 400) * 3 * np.exp(-t * 1.8)
    return norm(reverb(x, 2.5, 0.3), 0.95)


def sfx_pop(sec=0.18):
    t = t_axis(sec)
    x = np.sin(2 * np.pi * (500 + 900 * np.exp(-t * 60)) * t) * np.exp(-t * 35)
    return norm(x, 0.7)


def sfx_tick(sec=0.08):
    t = t_axis(sec)
    x = bandpass_fast(rng.standard_normal(len(t)), 2000, 7000) * np.exp(-t * 120)
    x += np.sin(2 * np.pi * 1800 * t) * np.exp(-t * 90) * 0.5
    return norm(x, 0.6)


def sfx_wind(sec=4.0):
    t = t_axis(sec)
    noise = rng.standard_normal(len(t))
    x = bandpass_fast(noise, 200, 1200) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.35 * t + 1))
    x += bandpass_fast(noise, 900, 2500) * 0.3 * (0.5 + 0.5 * np.sin(2 * np.pi * 0.6 * t))
    x *= env_adsr(len(t), 0.8, 0.2, 1.0, 1.0)
    return norm(x, 0.7)


def sfx_riser(sec=2.5):
    t = t_axis(sec)
    f = 200 * (2 ** (t / sec * 3))
    phase = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(phase) * 0.4 + bandpass_fast(rng.standard_normal(len(t)), 1000, 8000) * (t / sec) * 0.6
    x *= (t / sec) ** 1.5
    return norm(reverb(x, 1.2, 0.25), 0.8)


def sfx_chime(sec=2.0):
    t = t_axis(sec)
    x = sum(np.sin(2 * np.pi * midi(n) * t) * np.exp(-t * (2 + i)) for i, n in enumerate([84, 88, 91, 96]))
    return norm(reverb(x, 2.0, 0.4), 0.6)


def sfx_glitch(sec=0.5):
    t = t_axis(sec)
    x = np.sign(np.sin(2 * np.pi * 220 * t * (1 + 3 * (rng.random(len(t)) > 0.97))))
    x *= (rng.random(len(t)) > 0.5) * np.exp(-t * 6)
    return norm(lowpass_fast(x, 6000), 0.5)


def sfx_freeze(sec=1.5):
    t = t_axis(sec)
    x = sum(np.sin(2 * np.pi * f * t) for f in (2637, 3136, 3951)) * np.exp(-t * 3)
    x += bandpass_fast(rng.standard_normal(len(t)), 4000, 12000) * np.exp(-t * 4) * 0.5
    return norm(reverb(x, 1.5, 0.4), 0.6)


SFX = {"whoosh": sfx_whoosh, "rumble": sfx_rumble, "impact": sfx_impact, "boom": sfx_boom, "pop": sfx_pop,
       "tick": sfx_tick, "wind": sfx_wind, "riser": sfx_riser, "chime": sfx_chime, "glitch": sfx_glitch,
       "freeze": sfx_freeze}


def generate(music_seconds: float = 75.0) -> None:
    mdir, sdir = ROOT / "assets" / "music", ROOT / "assets" / "sfx"
    mdir.mkdir(parents=True, exist_ok=True)
    sdir.mkdir(parents=True, exist_ok=True)
    for name, fn in SFX.items():
        sf.write(str(sdir / f"{name}.wav"), fn(), SR, subtype="PCM_16")
        print("sfx", name)
    for name, (prog, bpm, opts) in MUSIC.items():
        sf.write(str(mdir / f"gen_{name}.wav"), music_bed(prog, bpm, music_seconds, **opts), SR, subtype="PCM_16")
        print("music", name)


if __name__ == "__main__":
    generate()
