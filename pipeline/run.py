"""Daily build orchestrator: research -> ... -> approval (posting/analytics are separate jobs).

    python -m pipeline.run                       # today, resume where it stopped
    python -m pipeline.run --from script         # re-run from a step (inclusive)
    python -m pipeline.run --only factcheck      # one step
    python -m pipeline.run --dry-run             # fixtures for every agent + social API
    python -m pipeline.run --dry-run --no-render # ...and skip the Remotion render (placeholder video)
    python -m pipeline.run --date 2026-12-24
"""
from __future__ import annotations

import argparse
import logging
import sys
import time
import traceback

from .core import RunContext, StepError, load_config, now, setup_logging, today_str
from .steps import BUILD_STEPS, BY_NAME
from .telegram import notify_failure


def plan(start: str | None, stop: str | None, only: str | None) -> list:
    names = [s.NAME for s in BUILD_STEPS]
    for n in (start, stop, only):
        if n and n not in names:
            raise SystemExit(f"unknown step '{n}'. Steps: {', '.join(names)}")
    if only:
        return [BY_NAME[only]]
    i = names.index(start) if start else 0
    j = names.index(stop) + 1 if stop else len(names)
    return BUILD_STEPS[i:j]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--date")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-render", action="store_true", help="with --dry-run: don't run Remotion")
    ap.add_argument("--mock-social", action="store_true", help="real Claude agents, fixture Instagram/YouTube, scratch memory")
    ap.add_argument("--from", dest="start", help="re-run from this step (inclusive)")
    ap.add_argument("--to", dest="stop", help="stop after this step")
    ap.add_argument("--only")
    a = ap.parse_args(argv)

    cfg = load_config()
    date = a.date or today_str(cfg)
    log_path = setup_logging(cfg, "build" + ("-dry" if a.dry_run else "-mock" if a.mock_social else ""), date)
    log = logging.getLogger("run")
    ctx = RunContext(date=date, dry_run=a.dry_run, no_render=a.no_render, cfg=cfg, log_path=log_path, mock_social=a.mock_social)
    state = ctx.read("state.json", {"done": {}})
    forced = bool(a.start or a.only)
    steps = plan(a.start, a.stop, a.only)
    log.info("run %s%s: %s", date, " (dry-run)" if a.dry_run else "", " -> ".join(s.NAME for s in steps))

    for step in steps:
        done = step.NAME in state["done"] and all(ctx.has(o) for o in step.OUTPUTS)
        if done and not forced:
            log.info("skip %s (done %s)", step.NAME, state["done"][step.NAME])
            continue
        t0 = time.time()
        log.info("== %s ==", step.NAME)
        try:
            step.run(ctx)
        except Exception as e:  # noqa: BLE001 - every failure is reported
            err = str(e) if isinstance(e, StepError) else f"{type(e).__name__}: {e}"
            log.error("step %s failed: %s\n%s", step.NAME, err, traceback.format_exc())
            state.setdefault("failures", []).append({"step": step.NAME, "error": err[:2000], "at": now(cfg).isoformat(timespec="seconds")})
            ctx.write("state.json", state)
            notify_failure(step.NAME, err, log_path, a.dry_run, log)
            return 1
        state["done"][step.NAME] = now(cfg).isoformat(timespec="seconds")
        ctx.write("state.json", state)
        log.info("%s ok in %.0fs", step.NAME, time.time() - t0)
    log.info("build finished: %s", ctx.run_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
