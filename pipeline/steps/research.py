"""Step 1 - Research: find outlier reels from reference accounts and transcribe their hooks."""
from __future__ import annotations

import json

import requests

from ..claude_cli import run_agent
from ..core import RunContext
from ..instagram import Instagram, InstagramError
from ..logic import find_outliers
from ..validate import validate

NAME = "research"
OUTPUTS = ["outliers.json"]
MAX_OUTLIERS = 12


def _hook_transcript(ctx: RunContext, m: dict) -> tuple[str, str]:
    if ctx.mock_social:
        t = m.get("_hook_transcript")
        return (t, "high") if t else ("", "low")
    url = m.get("media_url")
    if not url:
        return "", "low"
    d = ctx.path("research")
    d.mkdir(exist_ok=True)
    vid = d / f"{m['id']}.mp4"
    try:
        with requests.get(url, stream=True, timeout=60) as r:
            r.raise_for_status()
            with open(vid, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
        from ..align import transcribe_text
        from ..media import cut_audio
        secs = ctx.cfg["research"]["hook_seconds"]
        wav = cut_audio(vid, d / f"{m['id']}_hook.wav", secs)
        text = transcribe_text(ctx.cfg, wav, max_seconds=secs)
        return text, "high" if text else "low"
    except Exception as e:  # noqa: BLE001 - research is best effort
        ctx.log.info("no hook transcript for %s: %s", m["id"], e)
        return "", "low"
    finally:
        vid.unlink(missing_ok=True)  # never keep other creators' videos


def run(ctx: RunContext) -> None:
    rc = ctx.cfg["research"]
    accounts = [a for a in ctx.mem_read("accounts.json")["accounts"]
                if a.get("username") and not a["username"].startswith("<") and a.get("enabled", True)]
    ig = Instagram(dry_run=ctx.mock_social, log=ctx.log)
    result = {"date": ctx.date, "accounts": [], "outliers": [], "notes": []}

    if not ctx.mock_social and not (ig.token and ig.user_id):
        result["notes"].append("skipped: IG_ACCESS_TOKEN / IG_USER_ID not set")
        ctx.log.warning("research skipped: no Instagram credentials yet")
        ctx.write("outliers.json", validate("outliers", result))
        return

    found = []
    for acc in accounts:
        try:
            bd = ig.business_discovery(acc["username"], rc["media_per_account"])
        except InstagramError as e:
            result["accounts"].append({"username": acc["username"], "error": str(e)[:200]})
            ctx.log.warning("business_discovery %s failed: %s", acc["username"], e)
            continue
        media = (bd.get("media") or {}).get("data", [])
        med, metric, outs = find_outliers(media, rc["outlier_multiplier"])
        result["accounts"].append({"username": acc["username"], "median_views": med,
                                   "media_count": len(media), "metric": metric,
                                   "followers": bd.get("followers_count")})
        for m in outs:
            found.append({**m, "account": acc["username"], "metric": metric})

    found.sort(key=lambda m: -m["multiple"])
    for m in found[:MAX_OUTLIERS]:
        transcript, conf = _hook_transcript(ctx, m)
        result["outliers"].append({
            "id": m["id"], "account": m["account"], "permalink": m.get("permalink", ""),
            "caption": (m.get("caption") or "")[:600], "view_count": m.get("view_count"),
            "like_count": m.get("like_count"), "comments_count": m.get("comments_count"),
            "timestamp": m.get("timestamp", ""), "metric": m["metric"], "multiple": m["multiple"],
            "hook_transcript": transcript, "hook_confidence": conf})

    if result["outliers"]:
        prompt = ("Tag each outlier reel with a short topic (what the 'what if' is about) and 2-5 tags.\n"
                  + json.dumps([{"id": o["id"], "caption": o["caption"], "hook": o["hook_transcript"]}
                                for o in result["outliers"]], ensure_ascii=False))
        tags = {t["id"]: t for t in run_agent(ctx, "research-tagger", prompt, "agent_research_tagger")["tags"]}
        for o in result["outliers"]:
            t = tags.get(o["id"], {})
            o["topic"], o["tags"] = t.get("topic", ""), t.get("tags", [])
    ctx.log.info("research: %d accounts, %d outliers", len(result["accounts"]), len(result["outliers"]))
    ctx.write("outliers.json", validate("outliers", result))
