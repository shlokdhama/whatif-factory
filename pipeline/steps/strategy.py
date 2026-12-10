"""Step 3 - Strategy: pick ONE topic that has not been made yet."""
from __future__ import annotations

import json
import re

from ..claude_cli import run_agent
from ..core import RunContext, StepError

NAME = "strategy"
OUTPUTS = ["topic.json"]


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", s.lower()).strip()


def bank_summary(bank: dict, n: int = 15) -> list[dict]:
    return [{"id": p["id"], "name": p["name"], "description": p["description"], "status": p.get("status"),
             "mode_fit": p.get("mode_fit"), "hits": p.get("hits", 0), "flops": p.get("flops", 0)}
            for p in bank.get("patterns", [])[:n]]


def run(ctx: RunContext) -> None:
    cmap = ctx.mem_read("content_map.json")
    bank = ctx.mem_read("hook_bank.json", {"patterns": []})
    outliers = ctx.read("outliers.json", {"outliers": []}).get("outliers", [])
    done = [t for t in cmap["topics"] if t.get("status") in ("done", "in_progress")]
    ideas = [t for t in cmap["topics"] if t.get("status") == "idea"]
    prompt = "\n\n".join([
        f"Today is {ctx.date}.",
        "ALREADY MADE OR IN PROGRESS (never repeat these, or near-duplicates):\n"
        + json.dumps([{"question": t["question"], "date": t.get("date"), "result": t.get("result")} for t in done], ensure_ascii=False),
        "QUEUED IDEAS (prefer one of these unless an outlier suggests something clearly better; give idea_id if you use one):\n"
        + json.dumps([{"id": t["id"], "question": t["question"], "notes": t.get("notes", "")} for t in ideas], ensure_ascii=False),
        "LESSONS LEARNED (follow them):\n" + json.dumps(cmap.get("lessons", []), ensure_ascii=False),
        "MODE COMPARISON SO FAR:\n" + json.dumps(cmap.get("mode_comparison"), ensure_ascii=False),
        "TODAY'S OUTLIER REELS FROM SIMILAR ACCOUNTS:\n"
        + json.dumps([{k: o.get(k) for k in ("topic", "tags", "multiple", "caption")} for o in outliers], ensure_ascii=False),
        "HOOK BANK (top patterns):\n" + json.dumps(bank_summary(bank), ensure_ascii=False),
    ])
    out = run_agent(ctx, "strategy", prompt, "agent_strategy")
    if norm(out["question"]) in {norm(t["question"]) for t in done}:
        raise StepError(f"strategy picked a topic that was already made: {out['question']}")
    # mark it in progress so a re-run tomorrow doesn't pick it again
    hit = next((t for t in cmap["topics"] if t["id"] == out.get("idea_id")), None)
    if hit is None:
        hit = {"id": f"t{len(cmap['topics']) + 1:03d}", "question": out["question"], "status": "idea"}
        cmap["topics"].append(hit)
        out["idea_id"] = hit["id"]
    hit.update(status="in_progress", date=ctx.date)
    ctx.mem_write("content_map.json", cmap)
    ctx.write("topic.json", out)
    ctx.log.info("strategy: %s", out["question"])
