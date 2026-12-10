"""Step 7 - Voice + timing. Builds timeline.json, the renderer's single input format.

voiceover: Kokoro TTS per beat -> voice.wav, faster-whisper word timestamps.
visual:    no TTS; beat durations -> timeline, text-card timings, music + SFX.
Audio paths in timeline.json are relative to renderer/public/ (render step copies files there).
"""
from __future__ import annotations

import re
from pathlib import Path

from ..core import RunContext, StepError
from ..logic import layout_text_cards
from ..validate import validate

NAME = "voice"
OUTPUTS = ["timeline.json"]

AUDIO_EXT = {".wav", ".mp3", ".ogg", ".m4a", ".aac", ".flac"}
MOOD_WORDS = {
    "epic": ["epic", "cinematic", "dramatic", "huge", "big", "intense", "powerful", "heroic"],
    "mysterious": ["myster", "eerie", "dark", "ominous", "suspense", "space", "ambient", "haunting"],
    "tense": ["tense", "urgent", "countdown", "danger", "panic", "thriller", "ticking"],
    "wonder": ["wonder", "awe", "calm", "beautiful", "dreamy", "hopeful", "gentle", "curious"],
    "upbeat": ["upbeat", "fun", "playful", "energetic", "light", "happy", "quirky"],
}
SFX_ALIASES = {"explosion": "boom", "crash": "impact", "thud": "impact", "swoosh": "whoosh", "swish": "whoosh",
               "earthquake": "rumble", "quake": "rumble", "ding": "chime", "bell": "chime", "click": "tick",
               "clock": "tick", "rise": "riser", "build": "riser", "ice": "freeze", "static": "glitch",
               "bang": "boom", "splash": "whoosh", "gust": "wind", "pop-in": "pop", "blip": "pop"}


def ensure_assets(ctx: RunContext) -> None:
    sfx = ctx.root / "assets" / "sfx"
    music = ctx.root / "assets" / "music"
    if not any(p.suffix in AUDIO_EXT for p in sfx.glob("*")) or not any(p.suffix in AUDIO_EXT for p in music.glob("*")):
        ctx.log.info("generating procedural music/SFX (assets folders empty)")
        from ..synth import generate
        generate()


def pick_music(ctx: RunContext, mood_text: str) -> str:
    files = [p for p in (ctx.root / "assets" / "music").glob("*") if p.suffix.lower() in AUDIO_EXT]
    if not files:
        raise StepError("no music in assets/music (visual mode requires music)")
    mt = (mood_text or "").lower()
    scores = {m: sum(w in mt for w in words) for m, words in MOOD_WORDS.items()}
    mood = max(scores, key=scores.get) if any(scores.values()) else "epic"
    def rank(p: Path):
        stem = p.stem.lower()
        return (mood in stem, not stem.startswith("gen_"), stem)  # prefer mood match, then real tracks
    best = sorted(files, key=rank, reverse=True)[0]
    return f"assets/music/{best.name}"


def level_music(ctx: RunContext, rel: str, window_s: float = 0.4) -> str:
    """Voiceover rule: make a copy of the music bed whose loudness is the same from start to end.

    Builds/swells inside the track are flattened with a smooth gain curve (RMS over ~0.4 s windows), so
    the music never gets louder in the gaps between spoken lines. Returns a path relative to renderer/public.
    """
    import numpy as np
    import soundfile as sf
    src = ctx.root / rel
    out_rel = f"assets/music/leveled/{src.stem}.wav"
    out = ctx.root / "renderer" / "public" / out_rel
    if out.exists() and out.stat().st_mtime >= src.stat().st_mtime:
        return out_rel
    a, sr = sf.read(src, always_2d=True)
    mono = a.mean(axis=1)
    n = max(1, int(sr * window_s))
    env = np.sqrt(np.convolve(mono ** 2, np.ones(n) / n, mode="same") + 1e-10)
    target = float(np.median(env[env > 1e-4])) if np.any(env > 1e-4) else 0.05
    gain = np.clip(target / env, 0.0, 4.0)          # never boost silence by more than +12 dB
    k = int(sr * 0.2)                               # smooth the gain so it doesn't pump
    gain = np.convolve(gain, np.ones(k) / k, mode="same")
    y = a * gain[:, None]
    y *= 0.5 / max(1e-6, float(np.max(np.abs(y))))
    out.parent.mkdir(parents=True, exist_ok=True)
    sf.write(out, y.astype("float32"), sr)
    return out_rel


def sfx_file(ctx: RunContext, cue: str) -> str | None:
    avail = {p.stem.lower(): p.name for p in (ctx.root / "assets" / "sfx").glob("*") if p.suffix.lower() in AUDIO_EXT}
    cue_l = cue.lower()
    for word in re.findall(r"[a-z\-]+", cue_l):
        name = SFX_ALIASES.get(word, word)
        if name in avail:
            return f"assets/sfx/{avail[name]}"
    for stem, fname in avail.items():
        if stem in cue_l:
            return f"assets/sfx/{fname}"
    return None


def sfx_events(ctx: RunContext, beats: list[dict]) -> list[dict]:
    out = []
    for b in beats:
        for i, cue in enumerate(b.get("sfx", []) or []):
            f = sfx_file(ctx, cue)
            if f:
                late = re.search(r"(end|after|then|later)", cue.lower())
                t = b["end"] - 0.6 if late else b["start"] + 0.05 + 0.15 * i
                out.append({"file": f, "start": round(max(0, t), 3), "volume": 0.75, "cue": cue, "beat_id": b["id"]})
    return out


def split_words(text: str) -> list[str]:
    return [w for w in text.split() if w.strip()]


def build_voiceover(ctx: RunContext, script: dict) -> dict:
    beats = [dict(b) for b in script["beats"]]
    lines = [b["narration"].strip() for b in beats]
    fps = ctx.cfg["render"]["fps"]
    pub_rel = f"episodes/{ctx.date}/voice.wav"
    wav = ctx.path("voice.wav")
    fake = False
    try:
        from ..tts import synthesize_lines
        spans = synthesize_lines(ctx.cfg, lines, wav)
    except FileNotFoundError:
        if not ctx.dry_run:
            raise
        fake = True
    if fake:  # dry run without models: 2.6 words/s, silent
        t, spans = 0.15, []
        for i, line in enumerate(lines):
            d = len(split_words(line)) / 2.6
            spans.append({"index": i, "start": round(t, 3), "end": round(t + d, 3)})
            t += d + 0.3
        words = []
        for s, line in zip(spans, lines):
            ws = split_words(line)
            step = (s["end"] - s["start"]) / max(len(ws), 1)
            words += [{"text": w, "start": round(s["start"] + k * step, 3), "end": round(s["start"] + (k + 1) * step, 3)}
                      for k, w in enumerate(ws)]
        total = spans[-1]["end"] + 0.6
        voice_path = None
    else:
        from ..align import align_script_words, transcribe_words
        from ..media import duration_s
        heard = transcribe_words(ctx.cfg, wav)
        script_words = [w for line in lines for w in split_words(line)]
        words = align_script_words(script_words, heard)
        # keep each word inside its own line's TTS span (fixes drift across pauses)
        k = 0
        for s, line in zip(spans, lines):
            n = len(split_words(line))
            seg = words[k:k + n]
            if seg and (seg[0]["start"] < s["start"] - 0.4 or seg[-1]["end"] > s["end"] + 0.4):
                step = (s["end"] - s["start"]) / n
                for j, w in enumerate(seg):
                    w["start"], w["end"] = round(s["start"] + j * step, 3), round(s["start"] + (j + 1) * step, 3)
            k += n
        total = duration_s(wav)
        voice_path = pub_rel
    for i, b in enumerate(beats):
        b["start"] = 0.0 if i == 0 else spans[i]["start"] - 0.1
        b["end"] = spans[i + 1]["start"] - 0.1 if i + 1 < len(beats) else total
    for b in beats:
        b["start"], b["end"] = round(max(0, b["start"]), 3), round(b["end"], 3)
    music = {"file": level_music(ctx, pick_music(ctx, script.get("music_mood", ""))), "volume": 0.5,
             "duck_volume": round(0.5 * 10 ** (ctx.cfg["voice"]["music_duck_db"] / 20), 4),
             "fade_in": 0.5, "fade_out": 1.5}
    return {"mode": "voiceover", "fps": fps, "duration_s": round(total, 3), "duration_frames": int(round(total * fps)),
            "title": script["title"], "hook": script["hook"],
            "beats": [{k: b.get(k) for k in ("id", "start", "end", "visual", "narration", "on_screen_text") if b.get(k) is not None} for b in beats],
            "words": words, "text_events": [],
            "audio": {"voice": voice_path, "music": music, "sfx": constant_sfx(ctx, sfx_events(ctx, beats)),
                      "sfx_volume": ctx.cfg["voice"]["sfx_volume"]}}


def constant_sfx(ctx: RunContext, events: list[dict]) -> list[dict]:
    """Voiceover rule: every SFX plays at the same level (no per-cue boosts)."""
    return [{**e, "volume": ctx.cfg["voice"]["sfx_volume"]} for e in events]


def build_visual(ctx: RunContext, script: dict) -> dict:
    tc = ctx.cfg["text_cards"]
    fps = ctx.cfg["render"]["fps"]
    beats = [dict(b) for b in script["beats"]]
    events = layout_text_cards(beats, tc["seconds_per_word"], tc["min_seconds"])
    total = beats[-1]["end"] + 0.8  # short tail for the music fade
    music = {"file": pick_music(ctx, script.get("music_mood", "")), "volume": 0.8, "duck_volume": None,
             "fade_in": 0.2, "fade_out": 1.2}
    return {"mode": "visual", "fps": fps, "duration_s": round(total, 3), "duration_frames": int(round(total * fps)),
            "title": script["title"], "hook": script["hook"],
            "beats": [{k: b.get(k) for k in ("id", "start", "end", "visual", "on_screen_text", "music_cue") if b.get(k) is not None} for b in beats],
            "words": [], "text_events": events,
            "audio": {"voice": None, "music": music, "sfx": sfx_events(ctx, beats)}}


def run(ctx: RunContext) -> None:
    ensure_assets(ctx)
    script = ctx.read("script.json")
    tl = build_voiceover(ctx, script) if script["mode"] == "voiceover" else build_visual(ctx, script)
    ctx.write("timeline.json", validate("timeline", tl))
    ctx.log.info("timeline: %s, %.1fs, %d beats, %d words, %d cards, %d sfx", tl["mode"], tl["duration_s"],
                 len(tl["beats"]), len(tl["words"]), len(tl["text_events"]), len(tl["audio"]["sfx"]))
