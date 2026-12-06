"""FFmpeg 快速音视频合轨服务（无损复制视频流，对齐同区间音轨）。"""

from __future__ import annotations

import glob
import shutil
import subprocess
from pathlib import Path


def find_ffmpeg() -> str:
    found = shutil.which("ffmpeg")
    if found:
        return found
    cands = glob.glob(
        r"C:\Users\*\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_*\ffmpeg-*\bin\ffmpeg.exe"
    )
    return sorted(cands)[-1] if cands else "ffmpeg"


def mux_video_and_audio(video_path: Path, audio_path: Path, output_path: Path) -> Path:
    if not video_path.is_file():
        raise FileNotFoundError(f"视频不存在: {video_path}")
    if not audio_path.is_file():
        raise FileNotFoundError(f"音频不存在: {audio_path}")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    ff = find_ffmpeg()
    cmd = [
        ff,
        "-y",
        "-i",
        str(video_path),
        "-i",
        str(audio_path),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-shortest",
        str(output_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180, check=False)
    if proc.returncode != 0 or not output_path.is_file():
        raise RuntimeError(f"FFmpeg 合成音轨失败: {(proc.stderr or proc.stdout)[-300:]}")
    return output_path
