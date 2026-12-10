"""ffmpeg helpers. Uses system ffmpeg if on PATH, else the binary bundled with imageio-ffmpeg."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path


def ffmpeg_exe() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def run_ffmpeg(args: list[str], timeout: int = 900) -> str:
    r = subprocess.run([ffmpeg_exe(), "-hide_banner", "-y", *args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {r.stderr[-1500:]}")
    return r.stderr


def duration_s(path: Path) -> float:
    """Media duration from ffmpeg's banner (no ffprobe needed)."""
    r = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", str(path)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", r.stderr)
    if not m:
        raise RuntimeError(f"could not read duration of {path}")
    h, mnt, s = m.groups()
    return int(h) * 3600 + int(mnt) * 60 + float(s)


def probe(path: Path) -> dict:
    r = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", str(path)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    info = {"duration_s": duration_s(path)}
    m = re.search(r"Video: (\w+).*?(\d{3,5})x(\d{3,5})", r.stderr)
    if m:
        info.update(codec=m.group(1), width=int(m.group(2)), height=int(m.group(3)))
    m = re.search(r"bitrate: (\d+) kb/s", r.stderr)
    if m:
        info["bitrate_kbps"] = int(m.group(1))
    m = re.search(r"(\d+(?:\.\d+)?) fps", r.stderr)
    if m:
        info["fps"] = float(m.group(1))
    info["hdr"] = any(k in r.stderr for k in ("bt2020", "smpte2084", "arib-std-b67"))
    return info


def extract_frames(video: Path, times: list[float], out_dir: Path, prefix: str = "frame",
                   width: int = 540) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for i, t in enumerate(times):
        p = out_dir / f"{prefix}_{i}.jpg"
        run_ffmpeg(["-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1", "-vf", f"scale={width}:-2",
                    "-q:v", "3", str(p)])
        paths.append(p)
    return paths


def extract_full_frame(video: Path, t: float, out: Path) -> Path:
    run_ffmpeg(["-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1", "-q:v", "2", str(out)])
    return out


def make_preview(video: Path, out: Path, max_mb: int = 45) -> Path:
    """Telegram bots can upload at most 50 MB: make a smaller preview copy."""
    dur = max(duration_s(video), 1)
    kbps = int(max_mb * 8 * 1024 / dur * 0.9) - 128
    kbps = max(800, min(kbps, 4000))
    run_ffmpeg(["-i", str(video), "-vf", "scale=720:-2", "-c:v", "libx264", "-b:v", f"{kbps}k",
                "-maxrate", f"{kbps}k", "-bufsize", f"{2 * kbps}k", "-c:a", "aac", "-b:a", "128k",
                "-movflags", "+faststart", str(out)])
    return out


def cut_audio(src: Path, out: Path, seconds: float) -> Path:
    run_ffmpeg(["-i", str(src), "-t", str(seconds), "-vn", "-ac", "1", "-ar", "16000", str(out)])
    return out


def loudnorm(video: Path, target_lufs: float = -14.0) -> Path:
    """Normalise audio loudness in place (video stream copied, not re-encoded)."""
    tmp = video.with_name(video.stem + ".norm.mp4")
    run_ffmpeg(["-i", str(video), "-c:v", "copy", "-af", f"loudnorm=I={target_lufs}:TP=-1.5:LRA=11",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", str(tmp)])
    tmp.replace(video)
    return video
