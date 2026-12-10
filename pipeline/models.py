"""Download local model weights (Kokoro TTS + faster-whisper).

    python -m pipeline.models --download
"""
from __future__ import annotations

import argparse
from pathlib import Path

import requests

from .core import ROOT, load_config

KOKORO_FILES = {
    "kokoro-v1.0.onnx": "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx",
    "voices-v1.0.bin": "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin",
}


def models_dir(cfg: dict | None = None) -> Path:
    cfg = cfg or load_config()
    d = ROOT / cfg["paths"]["models"]
    d.mkdir(parents=True, exist_ok=True)
    return d


def kokoro_paths(cfg: dict | None = None) -> tuple[Path, Path]:
    d = models_dir(cfg) / "kokoro"
    return d / "kokoro-v1.0.onnx", d / "voices-v1.0.bin"


def _download(url: str, dest: Path) -> None:
    if dest.exists() and dest.stat().st_size > 1000:
        print(f"have {dest.name}")
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    print(f"downloading {dest.name} ...")
    with requests.get(url, stream=True, timeout=60) as r:
        r.raise_for_status()
        tmp = dest.with_suffix(dest.suffix + ".part")
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
        tmp.replace(dest)


def download_all(cfg: dict | None = None) -> None:
    cfg = cfg or load_config()
    kdir = models_dir(cfg) / "kokoro"
    for name, url in KOKORO_FILES.items():
        _download(url, kdir / name)
    from faster_whisper import WhisperModel
    size = cfg["voice"]["whisper_model"]
    print(f"fetching faster-whisper '{size}' ...")
    WhisperModel(size, device="cpu", compute_type="int8", download_root=str(models_dir(cfg) / "whisper"))
    print("models ready")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--download", action="store_true")
    if ap.parse_args().download:
        download_all()
