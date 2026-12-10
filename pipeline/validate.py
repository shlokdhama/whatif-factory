"""JSON-schema validation plus semantic checks for agent outputs."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import jsonschema

SCHEMA_DIR = Path(__file__).parent / "schemas"


class ValidationFailed(ValueError):
    def __init__(self, schema: str, errors: list[str]):
        self.schema = schema
        self.errors = errors
        super().__init__(f"{schema}: " + "; ".join(errors[:8]))


@lru_cache(maxsize=None)
def load_schema(name: str) -> dict:
    return json.loads((SCHEMA_DIR / f"{name}.json").read_text(encoding="utf-8"))


def schema_errors(name: str, data) -> list[str]:
    v = jsonschema.Draft202012Validator(load_schema(name))
    return [f"{'/'.join(map(str, e.absolute_path)) or '<root>'}: {e.message}" for e in v.iter_errors(data)]


def word_count(text: str) -> int:
    return len([w for w in (text or "").split() if any(c.isalnum() for c in w)])


def script_checks(data: dict, cfg: dict | None = None) -> list[str]:
    """Mode-specific rules the schema can't express."""
    cfg = cfg or {}
    sc = cfg.get("script", {})
    errs: list[str] = []
    beats = data.get("beats", [])
    ids = [b.get("id") for b in beats]
    if len(set(ids)) != len(ids):
        errs.append("beat ids must be unique")
    if data.get("mode") == "voiceover":
        lo, hi = sc.get("voiceover_words", [100, 140])
        missing = [b["id"] for b in beats if not (b.get("narration") or "").strip()]
        if missing:
            errs.append(f"voiceover beats need narration: {missing}")
        words = sum(word_count(b.get("narration", "")) for b in beats)
        # allow a little slack; the hard target is in the agent prompt
        if not (lo - 15 <= words <= hi + 15):
            errs.append(f"voiceover narration is {words} words; target {lo}-{hi}")
    elif data.get("mode") == "visual":
        lo, hi = sc.get("visual_seconds", [20, 45])
        max_words = sc.get("max_text_card_words", 8)
        no_dur = [b["id"] for b in beats if not b.get("duration_s")]
        if no_dur:
            errs.append(f"visual beats need duration_s: {no_dur}")
        total = sum(float(b.get("duration_s") or 0) for b in beats)
        if not (lo <= total <= hi):
            errs.append(f"visual total duration {total:.1f}s; target {lo}-{hi}s")
        long_cards = [b["id"] for b in beats if word_count(b.get("on_screen_text", "")) > max_words + 2]
        if long_cards:
            errs.append(f"on_screen_text too long (max ~{max_words} words) in beats {long_cards}")
        if any(b.get("narration") for b in beats):
            errs.append("visual mode must not have narration")
    claim_beats = {bid for c in data.get("claims", []) for bid in c.get("beat_ids", [])}
    unknown = claim_beats - set(ids)
    if unknown:
        errs.append(f"claims reference unknown beat ids {sorted(unknown)}")
    return errs


SEMANTIC = {"agent_script": script_checks}


def validate(name: str, data, cfg: dict | None = None) -> dict:
    errs = schema_errors(name, data)
    if not errs and name in SEMANTIC:
        errs = SEMANTIC[name](data, cfg)
    if errs:
        raise ValidationFailed(name, errs)
    return data
