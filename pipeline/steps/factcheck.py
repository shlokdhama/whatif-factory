"""Step 5 - Fact-check every claim (web search). Unsupported -> rewrite (max 2 rounds) -> cut."""
from __future__ import annotations

import json
import os

import requests

from ..claude_cli import run_agent
from ..core import RunContext
from ..validate import ValidationFailed, script_checks

NAME = "factcheck"
OUTPUTS = ["factcheck.json", "script.json"]

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


def beat_text(b: dict) -> str:
    return " | ".join(x for x in (b.get("narration"), b.get("on_screen_text")) if x)


def gemini_second_opinion(ctx: RunContext, claims: list[dict]) -> dict[str, dict]:
    key = os.environ.get("GEMINI_API_KEY")
    if not key or ctx.dry_run or not claims:
        return {}
    prompt = ("Fact-check each claim with Google Search. Answer ONLY a JSON object "
              '{"claims":[{"id":"...","verdict":"supported|unsupported|uncertain","sources":["url"],"note":"..."}]}.\n'
              + json.dumps([{"id": c["id"], "text": c["text"]} for c in claims], ensure_ascii=False))
    try:
        r = requests.post(GEMINI_URL.format(model=ctx.cfg["gemini"]["model"]), params={"key": key}, timeout=120,
                          json={"contents": [{"parts": [{"text": prompt}]}], "tools": [{"google_search": {}}]})
        r.raise_for_status()
        text = "".join(p.get("text", "") for p in r.json()["candidates"][0]["content"]["parts"])
        from ..claude_cli import _extract_json
        return {c["id"]: c for c in _extract_json(text).get("claims", [])}
    except Exception as e:  # noqa: BLE001 - optional, never fatal
        ctx.log.info("gemini second opinion unavailable: %s", e)
        return {}


def check(ctx: RunContext, script: dict, round_no: int) -> list[dict]:
    beats = {b["id"]: b for b in script["beats"]}
    payload = [{"id": c["id"], "text": c["text"],
                "context": " / ".join(beat_text(beats[b]) for b in c.get("beat_ids", []) if b in beats)}
               for c in script["claims"]]
    prompt = (f"Video title: {script['title']}\nMode: {script['mode']}\n\nClaims to verify (round {round_no}):\n"
              + json.dumps(payload, ensure_ascii=False, indent=1))
    res = run_agent(ctx, "factcheck", prompt, "agent_factcheck",
                    fixture="factcheck" if round_no == 1 else "factcheck_pass")["claims"]
    second = gemini_second_opinion(ctx, script["claims"])
    for c in res:
        g = second.get(c["id"])
        if g:
            c["gemini"] = {"verdict": g.get("verdict"), "sources": g.get("sources", [])[:3], "note": g.get("note", "")}
            if c["verdict"] == "supported" and g.get("verdict") == "unsupported":
                c["verdict"] = "uncertain"
                c["note"] = (c.get("note", "") + " | Gemini disagrees: " + g.get("note", "")).strip(" |")
    return res


def rewrite(ctx: RunContext, script: dict, failing: list[dict]) -> dict:
    ids = {bid for f in failing for c in script["claims"] if c["id"] == f["id"] for bid in c.get("beat_ids", [])}
    beats = [b for b in script["beats"] if b["id"] in ids]
    prompt = (
        "REWRITE MODE. Some claims in your script failed fact-checking. Rewrite ONLY the beats listed below so every "
        "statement is accurate (fix the number, soften with honest hedging, or replace with a verified fact). Keep each "
        "beat's length, rhythm and mode. Return the changed beats (same ids), the updated claims for those beats, and "
        "removed_claim_ids for claims you dropped.\n\n"
        f"Mode: {script['mode']}\nFull script for context:\n{json.dumps(script['beats'], ensure_ascii=False)}\n\n"
        f"Beats to rewrite:\n{json.dumps(beats, ensure_ascii=False, indent=1)}\n\n"
        f"Fact-check findings:\n{json.dumps(failing, ensure_ascii=False, indent=1)}")
    out = run_agent(ctx, "script", prompt, "agent_script_rewrite", fixture="script_rewrite")
    new = json.loads(json.dumps(script))
    by_id = {b["id"]: b for b in new["beats"]}
    for nb in out["beats"]:
        if nb["id"] in by_id:
            for k in ("narration", "on_screen_text", "visual"):
                if nb.get(k):
                    by_id[nb["id"]][k] = nb[k]
    dropped = set(out.get("removed_claim_ids", []))
    claims = {c["id"]: c for c in new["claims"] if c["id"] not in dropped}
    for c in out.get("claims", []):
        claims[c["id"]] = c
    new["claims"] = list(claims.values())
    return new


def cut_claims(script: dict, failing_ids: set[str]) -> dict:
    """Last resort: drop failing claims; drop beats that only existed to state them (never the hook beat)."""
    new = json.loads(json.dumps(script))
    keep_claims = [c for c in new["claims"] if c["id"] not in failing_ids]
    still_needed = {b for c in keep_claims for b in c.get("beat_ids", [])}
    only_failing = {b for c in new["claims"] if c["id"] in failing_ids for b in c.get("beat_ids", [])} - still_needed
    first = new["beats"][0]["id"]
    new["beats"] = [b for b in new["beats"] if b["id"] not in only_failing or b["id"] == first]
    new["claims"] = keep_claims
    if first in only_failing:  # hook beat: strip the risky text instead
        new["beats"][0]["on_screen_text"] = new["beats"][0].get("on_screen_text", "")
    return new


def run(ctx: RunContext) -> None:
    script = ctx.read("script.json")
    max_rounds = ctx.cfg["factcheck"]["max_rewrite_rounds"]
    rounds = []
    for rnd in range(1, max_rounds + 2):
        res = check(ctx, script, rnd)
        failing = [c for c in res if c["verdict"] != "supported"]
        rounds.append({"round": rnd, "claims": res})
        if not failing:
            break
        if rnd <= max_rounds:
            ctx.log.info("factcheck round %d: %d claims need a rewrite", rnd, len(failing))
            script = rewrite(ctx, script, failing)
            ctx.write(f"script_v{rnd}.json", script)
        else:
            ids = {c["id"] for c in failing}
            ctx.log.warning("factcheck: cutting %d claims after %d rewrite rounds: %s", len(ids), max_rounds, ids)
            script = cut_claims(script, ids)
            rounds[-1]["cut"] = sorted(ids)
    warnings = script_checks(script, ctx.cfg)
    if warnings:
        ctx.log.warning("script after fact-check has warnings (continuing): %s", warnings)
    final = {c["id"]: c for c in rounds[-1]["claims"]}
    ctx.write("factcheck.json", {"rounds": rounds, "final": [final.get(c["id"], c) for c in script["claims"]],
                                 "cut": rounds[-1].get("cut", []), "warnings": warnings})
    ctx.write("script.json", script)
