"""Step 4 - Script: choose voiceover vs visual mode, write beats + claims."""
from __future__ import annotations

import json

from ..claude_cli import run_agent
from ..core import RunContext, StepError
from ..logic import forced_mode
from .strategy import bank_summary

NAME = "script"
OUTPUTS = ["script.json"]


def mode_history(ctx: RunContext) -> list[str]:
    cmap = ctx.mem_read("content_map.json")
    made = [t for t in cmap["topics"] if t.get("mode") and t.get("status") in ("done", "in_progress")
            and t.get("date") and t["date"] < ctx.date]
    made.sort(key=lambda t: t["date"])
    return [t["mode"] for t in made]


def build_prompt(ctx: RunContext, forced: str | None) -> str:
    sc = ctx.cfg["script"]
    topic = ctx.read("topic.json")
    cmap = ctx.mem_read("content_map.json")
    bank = ctx.mem_read("hook_bank.json", {"patterns": []})
    outliers = ctx.read("outliers.json", {"outliers": []}).get("outliers", [])
    hist = mode_history(ctx)
    parts = [
        "TOPIC:\n" + json.dumps(topic, ensure_ascii=False, indent=1),
        f"RECENT MODES (oldest first): {hist[-10:] or 'none yet'}",
        (f"CONSTRAINT: the last {sc['max_same_mode_streak']} videos were all '{('visual' if forced == 'voiceover' else 'voiceover')}'. "
         f"You MUST use mode '{forced}' today unless a lesson below explicitly says otherwise.") if forced else "",
        "LESSONS (follow them):\n" + json.dumps(cmap.get("lessons", []), ensure_ascii=False),
        "MODE COMPARISON:\n" + json.dumps(cmap.get("mode_comparison"), ensure_ascii=False),
        "HOOK BANK (build the hook on one of these; prefer 'proven' patterns with hits, sometimes try a 'testing' one):\n"
        + json.dumps(bank_summary(bank, 20), ensure_ascii=False),
        "OUTLIER REELS TODAY (what is working for similar accounts):\n"
        + json.dumps([{k: o.get(k) for k in ("topic", "multiple", "hook_transcript", "caption")} for o in outliers[:6]], ensure_ascii=False),
        f"TARGETS: voiceover = {sc['voiceover_words'][0]}-{sc['voiceover_words'][1]} words "
        f"({sc['voiceover_seconds'][0]}-{sc['voiceover_seconds'][1]} s). visual = {sc['visual_seconds'][0]}-{sc['visual_seconds'][1]} s total, "
        f"on_screen_text max ~{sc['max_text_card_words']} words per beat.",
        "The renderer's scene vocabulary (every beat's `visual` must be buildable from these):\n" + _guide_vocab(ctx),
    ]
    return "\n\n".join(p for p in parts if p)


def _guide_vocab(ctx: RunContext) -> str:
    guide = (ctx.root / "renderer" / "BLOCKY_GUIDE.md")
    if not guide.exists():
        return "(guide missing)"
    text = guide.read_text(encoding="utf-8")
    # only the beat-vocabulary section keeps the prompt small
    start = text.find("## Scene vocabulary")
    end = text.find("\n## ", start + 5)
    return text[start:end] if start != -1 else text[:4000]


def run(ctx: RunContext) -> None:
    forced = forced_mode(mode_history(ctx), ctx.cfg["script"]["max_same_mode_streak"])
    prompt = build_prompt(ctx, forced)
    out = run_agent(ctx, "script", prompt, "agent_script")
    if forced and out["mode"] != forced:
        ctx.log.warning("script ignored forced mode %s; re-asking once", forced)
        out = run_agent(ctx, "script", prompt + f"\n\nYou chose '{out['mode']}', but today MUST be '{forced}'. Rewrite in '{forced}' mode.",
                        "agent_script")
        if out["mode"] != forced:
            raise StepError(f"script agent refused forced mode {forced}")
    ctx.write("script_v0.json", out)
    ctx.write("script.json", out)
    cmap = ctx.mem_read("content_map.json")
    tid = ctx.read("topic.json").get("idea_id")
    for t in cmap["topics"]:
        if t["id"] == tid:
            t["mode"] = out["mode"]
    ctx.mem_write("content_map.json", cmap)
    ctx.log.info("script: mode=%s, %d beats, %d claims", out["mode"], len(out["beats"]), len(out["claims"]))
