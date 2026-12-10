"""Shared plumbing: config, paths, run context, JSON IO, logging."""
from __future__ import annotations

import datetime as dt
import json
import logging
import os
import sys
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import yaml

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "fixtures"


def load_env() -> None:
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
    except ImportError:  # pragma: no cover
        pass


def load_config(path: Path | None = None) -> dict:
    with open(path or ROOT / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def read_json(path: Path, default: Any = None) -> Any:
    path = Path(path)
    if not path.exists():
        if default is not None:
            return default
        raise FileNotFoundError(path)
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_json(path: Path, data: Any) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)
    return path


def tz(cfg: dict) -> ZoneInfo:
    return ZoneInfo(cfg.get("timezone", "Asia/Kolkata"))


def now(cfg: dict) -> dt.datetime:
    return dt.datetime.now(tz(cfg))


def today_str(cfg: dict) -> str:
    return now(cfg).strftime("%Y-%m-%d")


def setup_logging(cfg: dict, job: str, date: str) -> Path:
    log_dir = ROOT / cfg["paths"]["runs"] / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f"{date}-{job}.log"
    root = logging.getLogger()
    root.handlers.clear()
    root.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    fh = logging.FileHandler(log_path, encoding="utf-8")
    fh.setFormatter(fmt)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    root.addHandler(fh)
    root.addHandler(sh)
    return log_path


class StepError(RuntimeError):
    """A step failed in a way the orchestrator should report."""


class RunContext:
    """Everything a step needs: the date, its run folder, config, mode flags."""

    def __init__(self, date: str | None = None, dry_run: bool = False, cfg: dict | None = None,
                 no_render: bool = False, log_path: Path | None = None, mock_social: bool = False):
        load_env()
        self.cfg = cfg or load_config()
        self.date = date or today_str(self.cfg)
        self.dry_run = dry_run
        self.no_render = no_render
        # mock_social: real Claude agents, but Instagram/YouTube calls use fixtures (phase C testing)
        self.mock_social = mock_social or dry_run
        self.log_path = log_path
        self.root = ROOT
        self.run_dir = ROOT / self.cfg["paths"]["runs"] / self.date
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.memory_dir = ROOT / self.cfg["paths"]["memory"]
        if dry_run or mock_social:
            # Test runs never touch real memory: work on a copy inside the run folder.
            self.memory_dir = self.run_dir / "_memory"
            if not self.memory_dir.exists():
                import shutil
                shutil.copytree(ROOT / self.cfg["paths"]["memory"], self.memory_dir)
        self.log = logging.getLogger("pipeline")

    # run-folder files
    def path(self, name: str) -> Path:
        return self.run_dir / name

    def has(self, name: str) -> bool:
        return self.path(name).exists()

    def read(self, name: str, default: Any = None) -> Any:
        return read_json(self.path(name), default)

    def write(self, name: str, data: Any) -> Path:
        return write_json(self.path(name), data)

    # memory files
    def mem_path(self, name: str) -> Path:
        return self.memory_dir / name

    def mem_read(self, name: str, default: Any = None) -> Any:
        return read_json(self.mem_path(name), default)

    def mem_write(self, name: str, data: Any) -> Path:
        return write_json(self.mem_path(name), data)

    def env(self, key: str, required: bool = False) -> str | None:
        val = os.environ.get(key) or None
        if required and not val:
            raise StepError(f"Missing {key} in .env (see .env.example)")
        return val

    def fixture(self, *parts: str) -> Any:
        return read_json(FIXTURES.joinpath(*parts))
