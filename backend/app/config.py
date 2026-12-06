"""AI Video Hub 配置与路径唯一真源。"""

from __future__ import annotations

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.environ.get("AI_HUB_DATA_DIR", str(REPO_ROOT / "data"))).resolve()
INBOX_UPLOAD_DIR = DATA_DIR / "inbox"
OUTPUTS_DIR = DATA_DIR / "outputs"
CHARACTERS_DIR = DATA_DIR / "characters"
JOBS_INDEX_FILE = DATA_DIR / "jobs.jsonl"
STATIC_DIR = REPO_ROOT / "backend" / "static"

# 上游 VMD Studio 默认导出目录（只读扫描，绝不写回上游仓库）
DEFAULT_VMD_EXPORTS_DIR = Path(r"X:\ai_tool\vmd_studio_repo\data\renders")


def get_vmd_exports_dir() -> Path:
    raw = os.environ.get("VMD_STUDIO_EXPORTS_DIR", "").strip()
    return Path(raw).resolve() if raw else DEFAULT_VMD_EXPORTS_DIR


def ensure_data_dirs() -> None:
    for d in (DATA_DIR, INBOX_UPLOAD_DIR, OUTPUTS_DIR, CHARACTERS_DIR):
        d.mkdir(parents=True, exist_ok=True)


VIDEO_EXTS = {".mp4", ".mov", ".webm", ".mkv", ".avi", ".m4v"}
AUDIO_EXTS = {".wav", ".mp3", ".m4a", ".flac", ".ogg", ".aac"}
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}
