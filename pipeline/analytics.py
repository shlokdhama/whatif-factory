"""Steps 12 + 13 - Analytics (daily) and the learning loop.

For every post >= 72 h old and not yet measured: pull Instagram insights + YouTube stats, classify as
hit / flop / normal vs the median of the previous 15 posts, then learn:
  hit  -> hook-tester proposes 3 variants (hook bank, status "testing")
  flop -> lesson agent writes ONE lesson into content_map.json
Also keeps the voiceover-vs-visual comparison once each mode has >= 5 posts.

    python -m pipeline.analytics [--dry-run --date RUNDATE] [--now 2026-12-20T10:00]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import traceback

from .claude_cli import run_agent
from .core import RunContext, load_config, now, setup_logging, today_str
from .steps.hook import slug
from .instagram import Instagram
from .logic import classify, due_for_measurement, mode_comparison
from .telegram import Telegram, notify_failure
from .youtube import YouTube


def measure(ctx: RunContext, post: dict) -> dict:
    ig = Instagram(ctx.dry_run, ctx.log).insights(post["instagram_id"])
    yt = YouTube(ctx.dry_run, ctx.log).stats(post["youtube_id"])
    views = ig.get("views")
    if views is None:
        views = ig.get("plays") or ig.get("reach")
    return {"views": views, "instagram": ig, "youtube": yt,
            "unavailable": sorted(set(ig.get("_unavailable", [])) | {f"youtube.{m}" for m in yt.get("_unavailable", [])})}


def learn_from_hit(ctx: RunContext, post: dict) -> list[dict]:
    bank = ctx.mem_read("hook_bank.json", {"patterns": []})
    prompt = ("HIT POST:\n" + json.dumps({k: post.get(k) for k in ("topic", "mode", "style", "hook_pattern", "hook_text", "views", "baseline_median")}, ensure_ascii=False)
              + "\n\nHOOK BANK:\n" + json.dumps([{"id": p["id"], "name": p["name"], "description": p["description"]} for p in bank["patterns"]], ensure_ascii=False))
    out = run_agent(ctx, "hook-tester", prompt, "agent_hook_tester")
    existing = {p["id"] for p in bank["patterns"]}
    added = []
    for v in out["variants"][:3]:
        pid = slug(v["pattern_name"])
        if pid in existing:
            continue
        entry = {"id": pid, "name": v["pattern_name"], "description": v["description"], "opening_template": v["opening_template"],
                 "why_it_works": f"variant of {v['based_on']} after a hit on {post['date']}", "mode_fit": "both", "status": "testing",
                 "sources": [{"from_post": post["date"]}], "uses": 0, "hits": 0, "flops": 0, "added": today_str(ctx.cfg)}
        bank["patterns"].append(entry)
        added.append(entry)
    ctx.mem_write("hook_bank.json", bank)
    return added


def learn_from_flop(ctx: RunContext, post: dict, posts: list[dict]) -> dict:
    cmap = ctx.mem_read("content_map.json")
    measured = [p for p in posts if p.get("measured") and p["date"] != post["date"]]
    prompt = ("FLOPPED POST:\n" + json.dumps({k: post.get(k) for k in ("date", "topic", "mode", "style", "hook_pattern", "hook_text", "views", "baseline_median", "instagram_metrics")}, ensure_ascii=False)
              + "\n\nOTHER RECENT POSTS (label, views):\n" + json.dumps([{k: p.get(k) for k in ("date", "topic", "mode", "hook_pattern", "views", "label")} for p in measured[-15:]], ensure_ascii=False)
              + "\n\nEXISTING LESSONS:\n" + json.dumps(cmap.get("lessons", []), ensure_ascii=False))
    out = run_agent(ctx, "lesson", prompt, "agent_lesson")
    lesson = {**out, "date": today_str(ctx.cfg), "from_post": post["date"]}
    cmap.setdefault("lessons", []).append(lesson)
    ctx.mem_write("content_map.json", cmap)
    return lesson


def bump_pattern(ctx: RunContext, pattern: str, label: str) -> None:
    bank = ctx.mem_read("hook_bank.json", {"patterns": []})
    for p in bank["patterns"]:
        if p["id"] == pattern or p["name"] == pattern:
            if label == "hit":
                p["hits"] = p.get("hits", 0) + 1
                if p.get("status") == "testing":
                    p["status"] = "proven"
            elif label == "flop":
                p["flops"] = p.get("flops", 0) + 1
    ctx.mem_write("hook_bank.json", bank)


def run(ctx: RunContext, at: dt.datetime) -> list[dict]:
    a = ctx.cfg["analytics"]
    perf = ctx.mem_read("performance.json", {"posts": []})
    posts = sorted(perf["posts"], key=lambda p: p["date"])
    results = []
    for post in posts:
        if post.get("measured") or not due_for_measurement(post["posted_at"], at, a["measure_after_hours"]):
            continue
        m = measure(ctx, post)
        history = [p["views"] for p in posts if p.get("measured") and p["date"] < post["date"] and p.get("views") is not None]
        label, med = classify(m["views"] or 0, history, a["hit_multiplier"], a["flop_multiplier"], a["median_window"])
        post.update(measured=True, measured_at=at.isoformat(timespec="seconds"), views=m["views"], label=label,
                    baseline_median=med, instagram_metrics=m["instagram"], youtube_metrics=m["youtube"], unavailable=m["unavailable"])
        perf["posts"] = posts
        ctx.mem_write("performance.json", perf)  # save before learning so a learning failure never re-measures
        bump_pattern(ctx, post.get("hook_pattern", ""), label)
        learned = None
        if label == "hit":
            learned = {"hook_variants": [v["name"] for v in learn_from_hit(ctx, post)]}
        elif label == "flop":
            learned = {"lesson": learn_from_flop(ctx, post, posts)["lesson"]}
        post["learned"] = learned
        results.append(post)
    perf["posts"] = posts
    ctx.mem_write("performance.json", perf)
    comp = mode_comparison([p for p in posts if p.get("measured")], a["min_posts_per_mode_for_comparison"])
    cmap = ctx.mem_read("content_map.json")
    if comp:
        cmap["mode_comparison"] = {**comp, "updated": at.date().isoformat()}
    for post in results:
        for t in cmap["topics"]:
            if t.get("date") == post["date"] and t.get("status") == "done":
                t["result"] = {"label": post["label"], "views": post["views"]}
    ctx.mem_write("content_map.json", cmap)
    return results


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--date", help="dry-run: which run folder's memory copy to use")
    ap.add_argument("--now", help="pretend it is this time (ISO), e.g. to test the 72 h window")
    a = ap.parse_args()
    cfg = load_config()
    log_path = setup_logging(cfg, "analytics", today_str(cfg))
    log = logging.getLogger("analytics")
    at = dt.datetime.fromisoformat(a.now).replace(tzinfo=now(cfg).tzinfo) if a.now else now(cfg)
    try:
        ctx = RunContext(date=a.date or today_str(cfg), dry_run=a.dry_run, cfg=cfg, log_path=log_path)
        res = run(ctx, at)
        log.info("measured %d posts", len(res))
        if res:
            lines = [f"{p['date']}: {p['label'].upper()} · {p['views']} views (median {p['baseline_median']})"
                     + (f"\n   ↳ {p['learned']}" if p.get("learned") else "") for p in res]
            Telegram(dry_run=a.dry_run, log=log).send_message("📊 Analytics\n" + "\n".join(lines))
    except Exception as e:  # noqa: BLE001
        log.error("analytics failed: %s", traceback.format_exc())
        notify_failure("analytics", str(e), log_path, a.dry_run, log)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
