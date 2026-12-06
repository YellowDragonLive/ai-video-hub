"""角色人设与参考图库存储服务（纯文件持久化，支持兼容导入 VMD Studio 角色目录）。"""

from __future__ import annotations

import hashlib
import json
import re
import secrets
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from app.config import CHARACTERS_DIR, IMAGE_EXTS


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _safe_name(name: str) -> str:
    s = Path(name).name
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", s).strip(" .")
    return s or "image.png"


class CharacterStore:
    def __init__(self, root_dir: Path | None = None) -> None:
        self.root_dir = root_dir or CHARACTERS_DIR

    def _char_dir(self, char_id: str) -> Path:
        return self.root_dir / char_id

    def _meta_file(self, char_id: str) -> Path:
        return self._char_dir(char_id) / "character.json"

    def list_characters(self) -> list[dict[str, Any]]:
        if not self.root_dir.is_dir():
            return []
        out: list[dict[str, Any]] = []
        for sub in sorted(self.root_dir.iterdir()):
            mf = sub / "character.json"
            if sub.is_dir() and mf.is_file():
                try:
                    data = json.loads(mf.read_text("utf-8"))
                    out.append(data)
                except (OSError, json.JSONDecodeError):
                    continue
        out.sort(key=lambda c: c.get("updated_at") or "", reverse=True)
        return out

    def get_character(self, char_id: str) -> dict[str, Any] | None:
        mf = self._meta_file(char_id)
        if not mf.is_file():
            return None
        try:
            return json.loads(mf.read_text("utf-8"))
        except (OSError, json.JSONDecodeError):
            return None

    def create_character(
        self,
        *,
        name: str,
        bio: str = "",
        color: str = "#60a5fa",
        tags: list[str] | None = None,
    ) -> dict[str, Any]:
        cid = "ch_" + secrets.token_hex(4)
        cdir = self._char_dir(cid)
        (cdir / "assets").mkdir(parents=True, exist_ok=True)
        now = _now()
        data = {
            "id": cid,
            "name": name.strip() or "未命名角色",
            "bio": bio.strip(),
            "color": color.strip() or "#60a5fa",
            "tags": list(tags or []),
            "assets": [],
            "created_at": now,
            "updated_at": now,
        }
        self._meta_file(cid).write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8", newline="\n")
        return data

    def add_asset(
        self,
        char_id: str,
        *,
        filename: str,
        content: bytes,
        asset_type: str = "look",
        note: str = "",
    ) -> dict[str, Any]:
        char = self.get_character(char_id)
        if char is None:
            raise FileNotFoundError(f"角色不存在: {char_id}")
        clean = _safe_name(filename)
        ext = Path(clean).suffix.lower()
        if ext not in IMAGE_EXTS:
            raise ValueError(f"不支持的图片格式: {ext}")
        aid = "as_" + secrets.token_hex(4)
        digest = hashlib.sha256(content).hexdigest()[:8]
        stored = f"{aid}_{digest}{ext}"
        adir = self._char_dir(char_id) / "assets"
        adir.mkdir(parents=True, exist_ok=True)
        dest = (adir / stored).resolve()
        dest.write_bytes(content)

        item = {
            "id": aid,
            "type": asset_type or "look",
            "name": clean,
            "stored": stored,
            "path": str(dest),
            "note": note.strip(),
            "created_at": _now(),
        }
        char.setdefault("assets", []).append(item)
        char["updated_at"] = _now()
        self._meta_file(char_id).write_text(json.dumps(char, ensure_ascii=False, indent=2), "utf-8", newline="\n")
        return item

    def delete_asset(self, char_id: str, asset_id: str) -> bool:
        char = self.get_character(char_id)
        if char is None:
            return False
        assets = char.get("assets") or []
        kept = []
        removed = None
        for a in assets:
            if a.get("id") == asset_id:
                removed = a
            else:
                kept.append(a)
        if removed is None:
            return False
        p = Path(str(removed.get("path") or ""))
        if p.is_file():
            p.unlink(missing_ok=True)
        char["assets"] = kept
        char["updated_at"] = _now()
        self._meta_file(char_id).write_text(json.dumps(char, ensure_ascii=False, indent=2), "utf-8", newline="\n")
        return True

    def delete_character(self, char_id: str) -> bool:
        cdir = self._char_dir(char_id)
        if not cdir.is_dir():
            return False
        shutil.rmtree(cdir, ignore_errors=True)
        return True
