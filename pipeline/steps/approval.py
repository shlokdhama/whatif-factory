"""Step 10 - Approval: send video + cover + caption to Telegram with Post / Skip / Redo caption buttons."""
from __future__ import annotations

from ..core import RunContext, now
from ..telegram import Telegram
from .cover import ig_caption_text

NAME = "approval"
OUTPUTS = ["approval.json"]


def buttons(date: str) -> list[list[dict]]:
    return [[{"text": "✅ Post", "callback_data": f"post|{date}"},
             {"text": "⏭ Skip", "callback_data": f"skip|{date}"},
             {"text": "✍️ Redo caption", "callback_data": f"redo|{date}"}]]


def summary(ctx: RunContext) -> str:
    script, cap = ctx.read("script.json"), ctx.read("caption.json")
    fc = ctx.read("factcheck.json", {"final": [], "cut": []})
    ok = sum(1 for c in fc.get("final", []) if c.get("verdict") == "supported")
    return (f"🎬 {ctx.date} · {script['title']}\nMode: {script['mode']} · posts at {ctx.cfg['posting_time']} IST once approved\n"
            f"Fact-check: {ok}/{len(fc.get('final', []))} supported" + (f", cut {fc['cut']}" if fc.get("cut") else "") + "\n\n"
            f"— Instagram —\n{ig_caption_text(cap)}\n\n— YouTube —\n{cap['yt_title']}")


def send_for_approval(ctx: RunContext) -> dict:
    from ..media import make_preview
    tg = Telegram(dry_run=ctx.dry_run, log=ctx.log)
    preview = ctx.path("preview.mp4")
    if not preview.exists() or preview.stat().st_mtime < ctx.path("video.mp4").stat().st_mtime:
        make_preview(ctx.path("video.mp4"), preview)
    tg.send_photo(ctx.path("cover.jpg"), caption="Cover")
    res = tg.send_video(preview, caption=summary(ctx)[:1024], buttons=buttons(ctx.date))
    if len(summary(ctx)) > 1024:  # full text if the caption got truncated
        tg.send_message(summary(ctx), buttons=buttons(ctx.date))
    state = {"status": "pending", "sent_at": now(ctx.cfg).isoformat(timespec="seconds"),
             "message_id": res.get("result", {}).get("message_id"), "history": ctx.read("approval.json", {}).get("history", [])}
    ctx.write("approval.json", state)
    return state


def run(ctx: RunContext) -> None:
    send_for_approval(ctx)
