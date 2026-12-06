"""JSONL 任务与效果回流台账服务（追加写防丢记录，支持多模型与好/中/差打标）。"""

from __future__ import annotations

import json
import secrets
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

from app.config import JOBS_INDEX_FILE, OUTPUTS_DIR

_LOCK = threading.Lock()


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


class JobStore:
    def __init__(self, index_file: Path | None = None, outputs_dir: Path | None = None) -> None:
        self.index_file = index_file or JOBS_INDEX_FILE
        self.outputs_dir = outputs_dir or OUTPUTS_DIR

    def _read_all(self) -> list[dict[str, Any]]:
        if not self.index_file.is_file():
            return []
        rows: list[dict[str, Any]] = []
        for line in self.index_file.read_text("utf-8", errors="ignore").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        return rows

    def _write_all(self, rows: list[dict[str, Any]]) -> None:
        self.index_file.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.index_file.with_suffix(".jsonl.tmp")
        with tmp.open("w", encoding="utf-8", newline="\n") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
            fh.flush()
        tmp.replace(self.index_file)

    def create(self, payload: dict[str, Any]) -> dict[str, Any]:
        with _LOCK:
            rows = self._read_all()
            rec = {
                "id": "hub_" + secrets.token_hex(5),
                "created_at": _now(),
                "updated_at": _now(),
                "status": "running",
                "rating": "",  # good | ok | bad
                "note": "",
                "output_videos": [],
                "composed_video": None,
                "draft_task_id": "",
                "error": "",
                **payload,
            }
            rows.append(rec)
            self._write_all(rows)
            return rec

    def list(self, *, limit: int = 50, provider_id: str | None = None) -> list[dict[str, Any]]:
        with _LOCK:
            rows = self._read_all()
        if provider_id:
            rows = [r for r in rows if r.get("provider_id") == provider_id]
        rows.reverse()
        return rows[: max(1, min(limit, 200))]

    def get(self, job_id: str) -> dict[str, Any] | None:
        with _LOCK:
            for r in self._read_all():
                if r.get("id") == job_id:
                    return r
        return None

    def update(self, job_id: str, patch: dict[str, Any]) -> dict[str, Any] | None:
        with _LOCK:
            rows = self._read_all()
            updated = None
            for idx, r in enumerate(rows):
                if r.get("id") == job_id:
                    rows[idx] = {**r, **patch, "updated_at": _now()}
                    updated = rows[idx]
                    break
            if updated is not None:
                self._write_all(rows)
            return updated

    def delete(self, job_id: str) -> bool:
        with _LOCK:
            rows = self._read_all()
            kept = [r for r in rows if r.get("id") != job_id]
            if len(kept) == len(rows):
                return False
            self._write_all(kept)
            return True

    def job_output_dir(self, job_id: str) -> Path:
        d = self.outputs_dir / job_id
        d.mkdir(parents=True, exist_ok=True)
        return d
