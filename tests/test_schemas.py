import json
from pathlib import Path

import pytest

from pipeline.core import load_config
from pipeline.validate import SCHEMA_DIR, ValidationFailed, script_checks, validate

FIX = Path(__file__).resolve().parent.parent / "fixtures"
CFG = load_config()


@pytest.mark.parametrize("schema,fixture", [
    ("agent_research_tagger", "research-tagger"), ("agent_hook", "hook"), ("agent_strategy", "strategy"),
    ("agent_script", "script"), ("agent_factcheck", "factcheck"), ("agent_factcheck", "factcheck_pass"),
    ("agent_script_rewrite", "script_rewrite"), ("agent_coder", "coder"), ("agent_coder_review", "coder_review"),
    ("agent_cover_caption", "cover-caption"), ("agent_lesson", "lesson"), ("agent_hook_tester", "hook-tester"),
])
def test_fixtures_match_schemas(schema, fixture):
    validate(schema, json.loads((FIX / "agents" / f"{fixture}.json").read_text(encoding="utf-8")), CFG)


def test_demo_scripts_valid():
    for name in ("demo-moon", "demo-earth-stop"):
        validate("agent_script", json.loads((FIX / "demos" / f"{name}.json").read_text(encoding="utf-8")), CFG)


def test_all_schema_files_are_valid_json():
    for p in SCHEMA_DIR.glob("*.json"):
        assert json.loads(p.read_text(encoding="utf-8"))["type"] == "object"


def test_missing_field_rejected():
    with pytest.raises(ValidationFailed):
        validate("agent_strategy", {"topic": "x"})


def test_bad_enum_rejected():
    bad = json.loads((FIX / "agents" / "factcheck.json").read_text(encoding="utf-8"))
    bad["claims"][0]["verdict"] = "probably"
    with pytest.raises(ValidationFailed):
        validate("agent_factcheck", bad)


def _visual(**over):
    beats = [{"id": f"b{i}", "visual": "v", "duration_s": 4, "on_screen_text": "short card"} for i in range(1, 8)]
    d = {"mode": "visual", "beats": beats, "claims": []}
    d.update(over)
    return d


def test_semantic_visual_rules():
    assert script_checks(_visual(), CFG) == []
    long_card = _visual()
    long_card["beats"][0]["on_screen_text"] = "this card has far far too many words to read in time"
    assert any("too long" in e for e in script_checks(long_card, CFG))
    too_short = _visual(beats=_visual()["beats"][:3])
    assert any("total duration" in e for e in script_checks(too_short, CFG))
    narrated = _visual()
    narrated["beats"][1]["narration"] = "hello"
    assert any("must not have narration" in e for e in script_checks(narrated, CFG))


def test_semantic_voiceover_word_count():
    beats = [{"id": f"b{i}", "visual": "v", "narration": " ".join(["word"] * 20)} for i in range(1, 7)]
    assert script_checks({"mode": "voiceover", "beats": beats, "claims": []}, CFG) == []  # 120 words
    beats = beats[:2]
    assert any("words" in e for e in script_checks({"mode": "voiceover", "beats": beats, "claims": []}, CFG))


def test_claims_must_reference_real_beats():
    d = _visual(claims=[{"id": "c1", "text": "t", "beat_ids": ["b99"]}])
    assert any("unknown beat" in e for e in script_checks(d, CFG))
