"""VMD Studio 交付包收件箱服务（仅只读扫描上游导出目录，零代码耦合）。"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from app.config import AUDIO_EXTS, INBOX_UPLOAD_DIR, VIDEO_EXTS, get_vmd_exports_dir


def _safe_filename(name: str) -> str:
    s = Path(name).name
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", s).strip(" .")
    return s or "video.mp4"


def _find_paired_audio(video_path: Path) -> Path | None:
    """按 VMD Studio 命名规则寻找同目录同区间音轨（支持 `foo.mp4.wav` 与 `foo.wav` 两种形式）。"""
    for ext in (".wav", ".mp3", ".m4a", ".flac", ".aac", ".ogg"):
        c1 = video_path.with_name(video_path.name + ext)
        if c1.is_file():
            return c1
        c2 = video_path.with_suffix(ext)
        if c2.is_file():
            return c2
    return None


def _read_bundle_meta(video_path: Path) -> dict[str, Any]:
    for cand in (
        video_path.with_suffix(".bundle.json"),
        video_path.with_name(video_path.stem + "_bundle.json"),
    ):
        if cand.is_file():
            try:
                return json.loads(cand.read_text("utf-8"))
            except (OSError, json.JSONDecodeError):
                pass
    return {}


def scan_vmd_exports(
    *,
    exports_dir: Path | None = None,
    limit: int = 30,
) -> list[dict[str, Any]]:
    """只读扫描 VMD Studio 导出目录（含 white/color 子桶），按修改时间倒序返回最近导出包。"""
    root = exports_dir or get_vmd_exports_dir()
    if not root.is_dir():
        return []

    found: list[tuple[float, Path]] = []
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        if p.suffix.lower() not in VIDEO_EXTS:
            continue
        # 跳过内部隐藏/临时缓存目录
        if any(part.startswith("_") for part in p.relative_to(root).parts[:-1]):
            continue
        try:
            found.append((p.stat().st_mtime, p))
        except OSError:
            continue

    found.sort(key=lambda x: x[0], reverse=True)
    items: list[dict[str, Any]] = []
    for mtime, vp in found[: max(1, min(limit, 100))]:
        audio_p = _find_paired_audio(vp)
        meta = _read_bundle_meta(vp)
        rel = vp.relative_to(root).as_posix()
        bucket = vp.parent.name if vp.parent != root else "root"
        items.append(
            {
                "id": hashlib.md5(str(vp.resolve()).encode("utf-8")).hexdigest()[:10],
                "name": vp.name,
                "bucket": bucket,
                "video_path": str(vp.resolve()),
                "rel_path": rel,
                "audio_path": str(audio_p.resolve()) if audio_p else None,
                "audio_name": audio_p.name if audio_p else None,
                "size_bytes": vp.stat().st_size,
                "updated_at": datetime.fromtimestamp(mtime).isoformat(timespec="seconds"),
                "bundle_meta": meta,
            }
        )
    return items


def save_uploaded_media(
    filename: str,
    content: bytes,
    *,
    upload_dir: Path | None = None,
) -> dict[str, Any]:
    """保存用户直接拖入的外部参考视频或音轨（支持抖音真人视频等非 VMD 来源）。"""
    target_dir = upload_dir or INBOX_UPLOAD_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    clean = _safe_filename(filename)
    ext = Path(clean).suffix.lower()
    if ext not in VIDEO_EXTS and ext not in AUDIO_EXTS:
        raise ValueError(f"不支持的媒体格式: {ext}")
    digest = hashlib.sha256(content).hexdigest()[:8]
    stored_name = f"{Path(clean).stem[:40]}_{digest}{ext}"
    dest = (target_dir / stored_name).resolve()
    dest.write_bytes(content)
    kind = "video" if ext in VIDEO_EXTS else "audio"
    return {
        "kind": kind,
        "name": clean,
        "stored_name": stored_name,
        "path": str(dest),
        "size_bytes": len(content),
    }


def import_vmd_bundle_to_inbox(
    video_path: str,
    audio_path: str | None = None,
    *,
    upload_dir: Path | None = None,
) -> dict[str, Any]:
    """登记 VMD Studio 导出包（默认直接引用原路径不重复拷贝，节省磁盘）。"""
    vp = Path(video_path).resolve()
    if not vp.is_file():
        raise FileNotFoundError(f"参考视频不存在: {video_path}")
    ap = Path(audio_path).resolve() if audio_path else _find_paired_audio(vp)
    if ap is not None and not ap.is_file():
        ap = None
    return {
        "video_path": str(vp),
        "video_name": vp.name,
        "audio_path": str(ap) if ap else None,
        "audio_name": ap.name if ap else None,
        "bundle_meta": _read_bundle_meta(vp),
    }
