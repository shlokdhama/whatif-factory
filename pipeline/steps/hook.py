"""Step 2 - Hook: turn outlier openings into reusable patterns; merge into the hook bank."""
from __future__ import annotations

import json
import re

from ..claude_cli import run_agent
from ..core import RunContext

NAME = "hook"
OUTPUTS = ["hooks.json"]
MAX_BANK = 60


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:48]


def merge_into_bank(bank: dict, patterns: list[dict], outliers: dict[str, dict], date: str) -> int:
    by_id = {p["id"]: p for p in bank["patterns"]}
    added = 0
    for p in patterns:
        pid = slug(p["pattern_name"])
        o = outliers.get(p.get("outlier_id"), {})
        src = {"outlier_id": p.get("outlier_id"), "account": o.get("account"), "multiple": o.get("multiple"),
               "metric": o.get("metric"), "hook_confidence": o.get("hook_confidence"), "date": date}
        if pid in by_id:
            entry = by_id[pid]
            if not any(s.get("outlier_id") == src["outlier_id"] for s in entry.get("sources", [])):
                entry.setdefault("sources", []).append(src)
        else:
            entry = {"id": pid, "name": p["pattern_name"], "description": p["description"],
                     "opening_template": p["opening_template"], "why_it_works": p.get("why_it_works", ""),
                     "mode_fit": p.get("mode_fit", "both"), "status": "proven", "sources": [src],
                     "uses": 0, "hits": 0, "flops": 0, "added": date}
            bank["patterns"].append(entry)
            by_id[pid] = entry
            added += 1
    # keep the bank small: best-evidenced first, testing variants always kept
    def score(e):
        best = max([s.get("multiple") or 0 for s in e.get("sources", [])] or [0])
        return (e.get("status") == "testing", e.get("hits", 0) - e.get("flops", 0), best)
    bank["patterns"].sort(key=score, reverse=True)
    bank["patterns"] = bank["patterns"][:MAX_BANK]
    return added


def run(ctx: RunContext) -> None:
    outl = ctx.read("outliers.json")
    outliers = outl.get("outliers", [])
    bank = ctx.mem_read("hook_bank.json", {"patterns": []})
    if not outliers:
        ctx.write("hooks.json", {"patterns": [], "added": 0, "note": "no outliers today"})
        return
    prompt = (
        "Outlier reels (performance is relative to each account's median):\n"
        + json.dumps([{k: o.get(k) for k in ("id", "account", "multiple", "metric", "caption", "hook_transcript",
                                             "hook_confidence", "topic")} for o in outliers], ensure_ascii=False, indent=1)
        + "\n\nPatterns already in the hook bank (reuse the same pattern_name when it is the same pattern):\n"
        + json.dumps([{"name": p["name"], "description": p["description"]} for p in bank["patterns"]], ensure_ascii=False)
    )
    out = run_agent(ctx, "hook", prompt, "agent_hook")
    added = merge_into_bank(bank, out["patterns"], {o["id"]: o for o in outliers}, ctx.date)
    ctx.mem_write("hook_bank.json", bank)
    ctx.write("hooks.json", {"patterns": out["patterns"], "added": added})
    ctx.log.info("hook: %d patterns, %d new in bank", len(out["patterns"]), added)
