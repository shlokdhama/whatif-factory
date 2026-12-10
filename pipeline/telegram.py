"""Minimal Telegram Bot API client (plain HTTPS via requests).

    python -m pipeline.telegram --chat-id     # print chat ids that messaged your bot
    python -m pipeline.telegram --test        # send a test message
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import requests

from .core import ROOT, load_config, load_env, read_json, write_json

API = "https://api.telegram.org/bot{token}/{method}"
STATE = ROOT / "runs" / "telegram_state.json"


class Telegram:
    def __init__(self, dry_run: bool = False, log=None):
        load_env()
        self.dry_run = dry_run
        self.token = os.environ.get("TELEGRAM_BOT_TOKEN")
        self.chat_id = os.environ.get("TELEGRAM_CHAT_ID")
        self.log = log
        self.enabled = bool(self.token and self.chat_id) and not dry_run

    def _call(self, method: str, data: dict | None = None, files: dict | None = None, timeout: int = 60) -> dict:
        if not self.enabled:
            msg = f"[telegram {'dry-run' if self.dry_run else 'disabled'}] {method} {json.dumps(data or {}, ensure_ascii=False)[:300]}"
            if self.log:
                self.log.info(msg)
            else:
                print(msg)
            return {"ok": True, "result": {"message_id": 0}, "mock": True}
        r = requests.post(API.format(token=self.token, method=method), data=data, files=files, timeout=timeout)
        body = r.json()
        if not body.get("ok"):
            raise RuntimeError(f"Telegram {method} failed: {body.get('description')}")
        return body

    def send_message(self, text: str, buttons: list[list[dict]] | None = None) -> dict:
        data = {"chat_id": self.chat_id, "text": text[:4096], "disable_web_page_preview": "true"}
        if buttons:
            data["reply_markup"] = json.dumps({"inline_keyboard": buttons})
        return self._call("sendMessage", data)

    def send_photo(self, path: Path, caption: str = "") -> dict:
        if not self.enabled:
            return self._call("sendPhoto", {"photo": str(path), "caption": caption[:200]})
        with open(path, "rb") as f:
            return self._call("sendPhoto", {"chat_id": self.chat_id, "caption": caption[:1024]}, {"photo": f})

    def send_video(self, path: Path, caption: str = "", buttons: list[list[dict]] | None = None) -> dict:
        data = {"chat_id": self.chat_id, "caption": caption[:1024], "supports_streaming": "true"}
        if buttons:
            data["reply_markup"] = json.dumps({"inline_keyboard": buttons})
        if not self.enabled:
            return self._call("sendVideo", {"video": str(path), **data})
        with open(path, "rb") as f:
            return self._call("sendVideo", data, {"video": f}, timeout=300)

    def get_updates(self) -> list[dict]:
        if not self.enabled:
            return []
        state = read_json(STATE, {"offset": 0})
        body = self._call("getUpdates", {"offset": state["offset"], "timeout": 0,
                                         "allowed_updates": json.dumps(["callback_query", "message"])})
        updates = body.get("result", [])
        if updates:
            state["offset"] = updates[-1]["update_id"] + 1
            write_json(STATE, state)
        return updates

    def answer_callback(self, callback_id: str, text: str = "") -> None:
        self._call("answerCallbackQuery", {"callback_query_id": callback_id, "text": text})


def notify_failure(step: str, error: str, log_path: Path | None, dry_run: bool = False, log=None) -> None:
    try:
        Telegram(dry_run=dry_run, log=log).send_message(
            f"❌ whatif-factory: step '{step}' failed\n{error[:600]}\nLog: {log_path or '-'}")
    except Exception as e:  # never let notification failure hide the real error
        if log:
            log.error("could not send Telegram failure message: %s", e)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--chat-id", action="store_true", help="print chat ids that have messaged the bot")
    ap.add_argument("--test", action="store_true")
    a = ap.parse_args()
    load_env()
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        raise SystemExit("Set TELEGRAM_BOT_TOKEN in .env first")
    if a.chat_id:
        r = requests.get(API.format(token=token, method="getUpdates"), timeout=30).json()
        seen = {}
        for u in r.get("result", []):
            chat = (u.get("message") or {}).get("chat")
            if chat:
                seen[chat["id"]] = chat.get("username") or chat.get("first_name")
        if not seen:
            print("No messages yet. Open your bot in Telegram, send it 'hi', then run this again.")
        for cid, name in seen.items():
            print(f"TELEGRAM_CHAT_ID={cid}   ({name})")
    if a.test:
        Telegram().send_message("✅ whatif-factory test message")
        print("sent")


if __name__ == "__main__":
    main()
