"""Anthropic API fallback for when the `claude` CLI hits its usage limit.

Every call's estimated cost is logged to runs/api_spend.json. Once the total
passes config api_fallback.budget_usd, further calls are refused.
"""
from __future__ import annotations

import base64
import datetime as dt
import json
import time
from pathlib import Path

from .core import ROOT, RunContext, StepError, read_json, write_json


class BudgetExceeded(StepError):
    pass


def ledger_path(ctx: RunContext) -> Path:
    return ROOT / ctx.cfg["paths"]["runs"] / "api_spend.json"


def total_spend(ctx: RunContext) -> float:
    led = read_json(ledger_path(ctx), {"total_usd": 0.0, "calls": []})
    return float(led.get("total_usd", 0.0))


def estimate_cost(cfg: dict, alias: str, in_tok: int, out_tok: int, searches: int = 0) -> float:
    m = cfg["api_fallback"]["models"][alias]
    return (in_tok * m["input"] + out_tok * m["output"]) / 1e6 + searches * cfg["api_fallback"].get(
        "web_search_cost_per_1k", 10.0) / 1000


def record_spend(ctx: RunContext, entry: dict) -> float:
    path = ledger_path(ctx)
    led = read_json(path, {"total_usd": 0.0, "calls": []})
    led["calls"].append(entry)
    led["total_usd"] = round(float(led.get("total_usd", 0.0)) + entry["cost_usd"], 6)
    write_json(path, led)
    return led["total_usd"]


def _extract_json(text: str):
    from .claude_cli import _extract_json as ej
    return ej(text)


def call(ctx: RunContext, agent: str, alias: str, system: str, prompt: str, schema: dict, *,
         web_search: bool = False, images: list[Path] | None = None) -> dict:
    budget = float(ctx.cfg["api_fallback"]["budget_usd"])
    spent = total_spend(ctx)
    if spent >= budget:
        raise BudgetExceeded(f"API fallback budget exhausted (${spent:.2f} of ${budget:.2f})")
    if not ctx.env("ANTHROPIC_API_KEY"):
        raise StepError("claude CLI hit its usage limit and ANTHROPIC_API_KEY is not set")

    import anthropic

    alias = alias if alias in ctx.cfg["api_fallback"]["models"] else "sonnet"
    model_id = ctx.cfg["api_fallback"]["models"][alias]["id"]
    client = anthropic.Anthropic()

    content: list = []
    for p in images or []:
        content.append({"type": "image", "source": {"type": "base64", "media_type": "image/png" if str(p).endswith(".png") else "image/jpeg",
                                                    "data": base64.standard_b64encode(Path(p).read_bytes()).decode()}})
    content.append({"type": "text", "text": prompt + "\n\nReply with ONLY one JSON object (no prose, no code fence) matching this JSON Schema:\n"
                    + json.dumps(schema)})
    messages = [{"role": "user", "content": content}]
    tools = [{"type": "web_search_20260318", "name": "web_search", "max_uses": 8}] if web_search else []

    t0 = time.time()
    in_tok = out_tok = searches = 0
    text = ""
    for _ in range(4):  # handle pause_turn from server tools
        kwargs = dict(model=model_id, max_tokens=32000, system=system, messages=messages)
        if tools:
            kwargs["tools"] = tools
        try:
            with client.messages.stream(**kwargs) as stream:
                resp = stream.get_final_message()
        except anthropic.RateLimitError as e:
            raise StepError(f"API fallback rate limited: {e}") from e
        except anthropic.APIStatusError as e:
            raise StepError(f"API fallback error {e.status_code}: {e.message}") from e
        except anthropic.APIConnectionError as e:
            raise StepError(f"API fallback connection error: {e}") from e
        u = resp.usage
        in_tok += (u.input_tokens or 0) + (getattr(u, "cache_read_input_tokens", 0) or 0) + (getattr(u, "cache_creation_input_tokens", 0) or 0)
        out_tok += u.output_tokens or 0
        stu = getattr(u, "server_tool_use", None)
        searches += getattr(stu, "web_search_requests", 0) or 0 if stu else 0
        if resp.stop_reason == "refusal":
            raise StepError(f"API fallback refused ({agent})")
        text = "".join(b.text for b in resp.content if b.type == "text")
        if resp.stop_reason == "pause_turn":
            messages = messages + [{"role": "assistant", "content": resp.content}]
            continue
        break

    cost = estimate_cost(ctx.cfg, alias, in_tok, out_tok, searches)
    total = record_spend(ctx, {"at": dt.datetime.now().isoformat(timespec="seconds"), "date": ctx.date,
                               "agent": agent, "model": model_id, "input_tokens": in_tok,
                               "output_tokens": out_tok, "web_searches": searches, "cost_usd": round(cost, 6)})
    ctx.log.info("API fallback %s via %s: $%.4f (total $%.2f / $%.2f)", agent, model_id, cost, total, budget)
    try:
        data = _extract_json(text)
    except json.JSONDecodeError as e:
        raise StepError(f"API fallback returned non-JSON for {agent}: {text[:300]}") from e
    return {"data": data, "cost_usd": cost, "seconds": round(time.time() - t0, 1)}
