"""Run a Claude agent headless through the `claude` CLI, with API fallback.

Each agent is a markdown file in .claude/agents/<name>.md:

    ---
    name: script
    description: ...
    model: opus
    tools: WebSearch, WebFetch      # optional; default is no tools
    ---
    <system prompt>

Flags used (verified with `claude --help`, Claude Code 2.1.x):
  -p, --model, --system-prompt, --output-format json, --json-schema,
  --tools, --allowed-tools, --add-dir, --no-session-persistence, --safe-mode
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import time
from pathlib import Path

from .core import ROOT, RunContext, StepError
from .validate import ValidationFailed, load_schema, validate

AGENTS_DIR = ROOT / ".claude" / "agents"

USAGE_LIMIT_RE = re.compile(
    r"usage limit|limit reached|rate.?limit|quota|out of (extra )?usage|"
    r"5-hour limit|weekly limit|credit balance|overloaded|429", re.I)


class UsageLimitError(RuntimeError):
    pass


def load_agent(name: str) -> tuple[dict, str]:
    text = (AGENTS_DIR / f"{name}.md").read_text(encoding="utf-8")
    meta: dict = {}
    body = text
    if text.startswith("---"):
        _, fm, body = text.split("---", 2)
        for line in fm.strip().splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip()
    return meta, body.strip()


def _tool_list(meta: dict, override: list[str] | None) -> list[str]:
    if override is not None:
        return override
    raw = meta.get("tools", "")
    return [t.strip() for t in raw.split(",") if t.strip()]


def _log_call(ctx: RunContext, record: dict) -> None:
    with open(ctx.path("agent_calls.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def _extract_json(text: str):
    text = text.strip()
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S)
    if m:
        text = m.group(1)
    else:
        a, b = text.find("{"), text.rfind("}")
        if a != -1 and b != -1:
            text = text[a:b + 1]
    return json.loads(text)


def _cli_call(ctx: RunContext, model: str, system: str, prompt: str, schema: dict,
              tools: list[str], add_dirs: list[Path]) -> dict:
    exe = shutil.which(ctx.cfg["claude"].get("cli", "claude"))
    if not exe:  # Task Scheduler may have a thinner PATH; try the default install location
        cand = Path.home() / ".local" / "bin" / "claude.exe"
        exe = str(cand) if cand.exists() else None
    if not exe:
        raise UsageLimitError("claude CLI not found on PATH")
    cmd = [exe, "-p", "--safe-mode", "--model", model, "--system-prompt", system,
           "--output-format", "json", "--json-schema", json.dumps(schema),
           "--no-session-persistence", "--tools", ",".join(tools)]
    if tools:
        cmd += ["--allowed-tools", ",".join(tools)]
    for d in add_dirs:
        cmd += ["--add-dir", str(d)]
    t0 = time.time()
    try:
        r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, encoding="utf-8",
                           cwd=ROOT, timeout=ctx.cfg["claude"].get("timeout_s", 900))
    except subprocess.TimeoutExpired as e:
        raise StepError(f"claude CLI timed out after {e.timeout}s") from e
    out = (r.stdout or "").strip()
    try:
        res = json.loads(out.splitlines()[-1]) if out else {}
    except json.JSONDecodeError:
        res = {}
    err_text = " ".join([r.stderr or "", str(res.get("result", "")) if res.get("is_error") else "",
                         str(res.get("api_error_status") or "")])
    if r.returncode != 0 or res.get("is_error") or not res:
        if USAGE_LIMIT_RE.search(err_text) or res.get("api_error_status") == 429:
            raise UsageLimitError(err_text.strip()[:500])
        raise StepError(f"claude CLI failed (exit {r.returncode}): {err_text.strip()[:800] or out[:800]}")
    data = res.get("structured_output")
    if data is None:
        data = _extract_json(res.get("result", ""))
    return {"data": data, "cost_usd": res.get("total_cost_usd"), "seconds": round(time.time() - t0, 1)}


def run_agent(ctx: RunContext, agent: str, prompt: str, schema_name: str, *,
              model: str | None = None, tools: list[str] | None = None,
              add_dirs: list[Path] | None = None, images: list[Path] | None = None,
              fixture: str | None = None) -> dict:
    """Run an agent and return its validated JSON output.

    On invalid output, re-asks once with the validation errors, then raises.
    On a usage-limit error from the CLI, retries through the Anthropic API.
    """
    meta, system = load_agent(agent)
    model = model or ctx.cfg["claude"]["models"].get(agent) or meta.get("model", "sonnet")
    tools = _tool_list(meta, tools)
    schema = load_schema(schema_name)
    schema_for_cli = {k: v for k, v in schema.items() if k not in ("$schema", "title")}

    if ctx.dry_run:
        data = ctx.fixture("agents", f"{fixture or agent}.json")
        _log_call(ctx, {"agent": agent, "model": model, "via": "fixture"})
        return validate(schema_name, data, ctx.cfg)

    if images:
        prompt += "\n\nImages to inspect (open each with the Read tool):\n" + "\n".join(str(p) for p in images)
        if "Read" not in tools:
            tools = tools + ["Read"]
        add_dirs = (add_dirs or []) + list({p.parent for p in images})

    attempt_prompt = prompt
    last_err: ValidationFailed | None = None
    for attempt in range(2):
        via = "cli"
        try:
            res = _cli_call(ctx, model, system, attempt_prompt, schema_for_cli, tools, add_dirs or [])
        except UsageLimitError as e:
            if not ctx.cfg.get("api_fallback", {}).get("enabled", True):
                raise StepError(f"claude CLI usage limit and API fallback disabled: {e}") from e
            ctx.log.warning("claude CLI unavailable (%s); falling back to API", e)
            from . import api_fallback
            via = "api"
            res = api_fallback.call(ctx, agent, model, system, attempt_prompt, schema_for_cli,
                                    web_search=any(t in tools for t in ("WebSearch", "WebFetch")),
                                    images=images)
        _log_call(ctx, {"agent": agent, "model": model, "via": via, "attempt": attempt + 1,
                        "cost_usd": res.get("cost_usd"), "seconds": res.get("seconds")})
        try:
            return validate(schema_name, res["data"], ctx.cfg)
        except ValidationFailed as e:
            last_err = e
            ctx.log.warning("agent %s output invalid (attempt %d): %s", agent, attempt + 1, e)
            attempt_prompt = (prompt + "\n\n---\nYour previous answer was rejected by the validator:\n- "
                              + "\n- ".join(e.errors[:15])
                              + "\nPrevious answer:\n" + json.dumps(res["data"], ensure_ascii=False)[:20000]
                              + "\n\nFix every problem and return the complete corrected JSON.")
    raise StepError(f"agent {agent} returned invalid output twice: {last_err}")
