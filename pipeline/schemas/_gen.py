"""Generates the JSON schema files in this folder. Run: python pipeline/schemas/_gen.py"""
import json
from pathlib import Path

S = lambda **kw: {"type": "string", **kw}
N = {"type": "number"}
I = {"type": "integer"}
B = {"type": "boolean"}
def A(items, **kw): return {"type": "array", "items": items, **kw}
def O(props, req=None, extra=True):
    d = {"type": "object", "properties": props, "required": req if req is not None else list(props)}
    if not extra: d["additionalProperties"] = False
    return d

MODE = S(enum=["voiceover", "visual"])

schemas = {
 # ---------- agent outputs ----------
 "agent_research_tagger": O({"tags": A(O({"id": S(), "topic": S(), "tags": A(S())}))}),
 "agent_hook": O({"patterns": A(O({
     "outlier_id": S(), "pattern_name": S(), "description": S(),
     "opening_template": S(description="abstract template with placeholders, never the creator's words"),
     "why_it_works": S(), "mode_fit": S(enum=["voiceover", "visual", "both"])}))}),
 "agent_strategy": O({
     "topic": S(), "question": S(description="the 'What if...?' question as it will appear"),
     "idea_id": {"type": ["string", "null"]}, "reason": S(),
     "suggested_hook_pattern": S(), "visual_potential": S()}),
 "agent_script": O({
     "mode": MODE, "mode_reason": S(), "title": S(),
     "hook": O({"pattern": S(), "text": S(), "visual": S()}),
     "music_mood": S(),
     "beats": A(O({
         "id": S(), "visual": S(),
         "narration": S(), "on_screen_text": S(),
         "duration_s": N, "sfx": A(S()), "music_cue": S()},
         req=["id", "visual"]), minItems=3),
     "claims": A(O({"id": S(), "text": S(), "beat_ids": A(S())}))}),
 "agent_factcheck": O({"claims": A(O({
     "id": S(), "text": S(), "verdict": S(enum=["supported", "unsupported", "uncertain"]),
     "sources": A(S()), "note": S(), "suggested_fix": S()},
     req=["id", "text", "verdict", "sources", "note"]))}),
 "agent_script_rewrite": O({"beats": A(O({"id": S(), "narration": S(), "on_screen_text": S(), "visual": S()}, req=["id"])),
                            "claims": A(O({"id": S(), "text": S(), "beat_ids": A(S())})),
                            "removed_claim_ids": A(S())}),
 "agent_coder": O({"code": S(minLength=200), "notes": S()}),
 "agent_coder_review": O({"ok": B, "problems": A(S()), "code": S()}, req=["ok", "problems"]),
 "agent_cover_caption": O({
     "cover_index": I, "ig_caption": S(), "hashtags": A(S(), maxItems=15),
     "yt_title": S(maxLength=100), "yt_description": S(), "yt_tags": A(S())}),
 "agent_lesson": O({"lesson": S(), "applies_to": S(enum=["strategy", "script", "hook", "mode", "style", "general"]),
                    "evidence": S()}),
 "agent_hook_tester": O({"variants": A(O({"pattern_name": S(), "description": S(),
                         "opening_template": S(), "based_on": S()}), minItems=1, maxItems=5)}),

 # ---------- step files ----------
 "outliers": O({"date": S(), "accounts": A(O({"username": S(), "median_views": {"type": ["number", "null"]},
               "media_count": I, "metric": S()}, req=["username"])),
               "outliers": A(O({"id": S(), "account": S(), "view_count": {"type": ["number", "null"]},
               "multiple": N, "caption": S(), "hook_confidence": S(enum=["high", "low"])},
               req=["id", "account", "multiple", "hook_confidence"]))}),
 "timeline": O({
     "mode": MODE, "fps": I, "duration_s": N, "duration_frames": I,
     "beats": A(O({"id": S(), "start": N, "end": N, "visual": S()}, req=["id", "start", "end", "visual"])),
     "words": A(O({"text": S(), "start": N, "end": N})),
     "text_events": A(O({"text": S(), "start": N, "end": N, "beat_id": S(), "kind": S()}, req=["text", "start", "end"])),
     "audio": O({"voice": {"type": ["string", "null"]},
                 "music": {"type": ["object", "null"]},
                 "sfx": A(O({"file": S(), "start": N, "volume": N}, req=["file", "start"]))})}),
 "approval": O({"status": S(enum=["pending", "approved", "skipped", "redo_caption"])}, req=["status"]),
}

out = Path(__file__).parent
for name, schema in schemas.items():
    schema = {"$schema": "https://json-schema.org/draft/2020-12/schema", "title": name, **schema}
    (out / f"{name}.json").write_text(json.dumps(schema, indent=2), encoding="utf-8")
print(f"wrote {len(schemas)} schemas")
