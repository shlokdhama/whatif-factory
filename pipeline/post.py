"""Step 11 - Poster job (every 30 min): read Telegram buttons, then post approved videos after posting time.

    python -m pipeline.post               # real
    python -m pipeline.post --dry-run --date 2026-12-10 --approve   # simulate a Post click
"""
from __future__ import annotations

import argparse
import datetime as dt
import traceback

from .core import ROOT, RunContext, load_config, now, setup_logging, today_str
from .instagram import Instagram
from .logic import should_post
from .telegram import Telegram, notify_failure
from .youtube import YouTube


def recent_dates(cfg: dict, days: int = 2) -> list[str]:
    today = now(cfg).date()
    return [(today - dt.timedelta(days=i)).isoformat() for i in range(days, -1, -1)]


def handle_buttons(cfg: dict, dry_run: bool, log) -> None:
    tg = Telegram(dry_run=dry_run, log=log)
    for u in tg.get_updates():
        cq = u.get("callback_query")
        if not cq:
            continue
        if str(cq.get("message", {}).get("chat", {}).get("id")) != str(tg.chat_id):
            continue  # only the owner's chat may approve
        try:
            action, date = cq["data"].split("|", 1)
        except ValueError:
            continue
        ctx = RunContext(date=date, dry_run=dry_run, cfg=cfg)
        apply_action(ctx, action, tg)
        tg.answer_callback(cq["id"], {"post": "Approved ✅", "skip": "Skipped", "redo": "Rewriting caption..."}.get(action, ""))


def apply_action(ctx: RunContext, action: str, tg: Telegram) -> None:
    appr = ctx.read("approval.json", {"status": "pending"})
    if ctx.read("posted.json", {}).get("instagram") and action != "skip":
        tg.send_message(f"{ctx.date} is already posted.")
        return
    stamp = now(ctx.cfg).isoformat(timespec="seconds")
    appr.setdefault("history", []).append({"action": action, "at": stamp})
    if action == "post":
        appr.update(status="approved", decided_at=stamp)
        ctx.write("approval.json", appr)
        tg.send_message(f"👍 {ctx.date} approved. It will post after {ctx.cfg['posting_time']} IST.")
    elif action == "skip":
        appr.update(status="skipped", decided_at=stamp)
        ctx.write("approval.json", appr)
        cmap = ctx.mem_read("content_map.json")
        tid = ctx.read("topic.json", {}).get("idea_id")
        for t in cmap["topics"]:
            if t["id"] == tid and t.get("status") == "in_progress":
                t["status"] = "skipped"
        ctx.mem_write("content_map.json", cmap)
        tg.send_message(f"⏭ {ctx.date} skipped.")
    elif action == "redo":
        appr.update(status="redo_caption")
        ctx.write("approval.json", appr)
        from .steps.approval import send_for_approval
        from .steps.cover import write_caption
        prev = ctx.read("caption.json", {})
        write_caption(ctx, note=f"Write a clearly different caption and title from the previous one: {prev.get('ig_caption', '')[:300]} / {prev.get('yt_title', '')}")
        send_for_approval(ctx)


def post_one(ctx: RunContext, tg: Telegram) -> None:
    from .steps.cover import ig_caption_text
    cap = ctx.read("caption.json")
    posted = ctx.read("posted.json", {})
    video = ctx.path("video.mp4")
    links = []
    if not posted.get("instagram"):
        try:
            posted["instagram"] = Instagram(ctx.dry_run, ctx.log).publish_reel(video, ig_caption_text(cap), cap.get("thumb_offset_ms", 0))
            posted["instagram"]["posted_at"] = now(ctx.cfg).isoformat(timespec="seconds")
            ctx.write("posted.json", posted)
        except Exception as e:  # noqa: BLE001 - retry next tick
            ctx.log.error("Instagram post failed: %s", e)
            notify_failure("post/instagram", str(e), ctx.log_path, ctx.dry_run, ctx.log)
    if not posted.get("youtube"):
        try:
            yt = YouTube(ctx.dry_run, ctx.log)
            posted["youtube"] = yt.upload_short(video, cap["yt_title"], cap["yt_description"], cap.get("yt_tags", []),
                                                privacy=ctx.cfg["youtube"]["privacy"], category_id=ctx.cfg["youtube"]["category_id"],
                                                thumbnail=ctx.path("cover.jpg"))
            posted["youtube"]["posted_at"] = now(ctx.cfg).isoformat(timespec="seconds")
            ctx.write("posted.json", posted)
        except Exception as e:  # noqa: BLE001
            ctx.log.error("YouTube upload failed: %s", e)
            notify_failure("post/youtube", str(e), ctx.log_path, ctx.dry_run, ctx.log)
    for k in ("instagram", "youtube"):
        if posted.get(k):
            links.append(f"{k}: {posted[k].get('permalink') or posted[k].get('url')}")
    if posted.get("instagram") and posted.get("youtube") and not posted.get("recorded"):
        record_post(ctx, posted)
        posted["recorded"] = True
        ctx.write("posted.json", posted)
        tg.send_message(f"🚀 Posted {ctx.date}\n" + "\n".join(links)
                        + ("\n⚠️ YouTube kept it private (unverified API project)." if posted["youtube"].get("privacy") == "private" and ctx.cfg["youtube"]["privacy"] != "private" else ""))


def record_post(ctx: RunContext, posted: dict) -> None:
    script, topic = ctx.read("script.json"), ctx.read("topic.json")
    style = ctx.read("style.json", {}).get("style", "blocky3d")
    perf = ctx.mem_read("performance.json", {"posts": []})
    if not any(p["date"] == ctx.date for p in perf["posts"]):
        perf["posts"].append({
            "date": ctx.date, "topic": topic["question"], "idea_id": topic.get("idea_id"), "mode": script["mode"], "style": style,
            "hook_pattern": script["hook"]["pattern"], "hook_text": script["hook"]["text"],
            "instagram_id": posted["instagram"]["id"], "youtube_id": posted["youtube"]["id"],
            "posted_at": posted["instagram"]["posted_at"], "measured": False})
        ctx.mem_write("performance.json", perf)
    bank = ctx.mem_read("hook_bank.json", {"patterns": []})
    for p in bank["patterns"]:
        if p["id"] == script["hook"]["pattern"] or p["name"] == script["hook"]["pattern"]:
            p["uses"] = p.get("uses", 0) + 1
    ctx.mem_write("hook_bank.json", bank)
    cmap = ctx.mem_read("content_map.json")
    for t in cmap["topics"]:
        if t["id"] == topic.get("idea_id"):
            t.update(status="done", date=ctx.date, mode=script["mode"],
                     links={"instagram": posted["instagram"].get("permalink"), "youtube": posted["youtube"].get("url")})
    ctx.mem_write("content_map.json", cmap)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--date", help="only consider this run date")
    ap.add_argument("--approve", action="store_true", help="(dry-run helper) mark --date as approved")
    ap.add_argument("--ignore-time", action="store_true", help="post now even if before posting time")
    a = ap.parse_args()
    cfg = load_config()
    log_path = setup_logging(cfg, "post", today_str(cfg))
    import logging
    log = logging.getLogger("post")
    try:
        if a.approve and a.date:
            ctx = RunContext(date=a.date, dry_run=a.dry_run, cfg=cfg)
            apply_action(ctx, "post", Telegram(dry_run=a.dry_run, log=log))
        handle_buttons(cfg, a.dry_run, log)
        tg = Telegram(dry_run=a.dry_run, log=log)
        for date in ([a.date] if a.date else recent_dates(cfg)):
            if not (ROOT / cfg["paths"]["runs"] / date / "approval.json").exists():
                continue
            ctx = RunContext(date=date, dry_run=a.dry_run, cfg=cfg, log_path=log_path)
            ok, why = should_post(ctx.read("approval.json"), ctx.read("posted.json", {}), now(cfg), "00:00" if a.ignore_time else cfg["posting_time"])
            log.info("%s: %s", date, why)
            if ok:
                post_one(ctx, tg)
    except Exception as e:  # noqa: BLE001
        log.error("poster failed: %s", traceback.format_exc())
        notify_failure("post", str(e), log_path, a.dry_run, log)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
