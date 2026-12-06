"""Pytest 隔离夹具：确保所有测试在临时目录运行，绝不污染真实 data/。"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.api import v1 as api_v1
from app.main import create_app
from app.services.character_store import CharacterStore
from app.services.job_store import JobStore


@pytest.fixture()
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    data_dir = tmp_path / "data"
    exports_dir = tmp_path / "vmd_exports"
    (exports_dir / "color").mkdir(parents=True, exist_ok=True)
    data_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("AI_HUB_DATA_DIR", str(data_dir))
    monkeypatch.setenv("VMD_STUDIO_EXPORTS_DIR", str(exports_dir))
    monkeypatch.setenv("MAGI2_MOCK", "1")
    monkeypatch.setenv("XYQ_MOCK", "1")
    monkeypatch.setenv("VMD_LLM_KEY", "")

    import app.config as cfg

    monkeypatch.setattr(cfg, "DATA_DIR", data_dir)
    monkeypatch.setattr(cfg, "INBOX_UPLOAD_DIR", data_dir / "inbox")
    monkeypatch.setattr(cfg, "OUTPUTS_DIR", data_dir / "outputs")
    monkeypatch.setattr(cfg, "CHARACTERS_DIR", data_dir / "characters")
    monkeypatch.setattr(api_v1, "DATA_DIR", data_dir)

    job_store = JobStore(index_file=data_dir / "jobs.jsonl", outputs_dir=data_dir / "outputs")
    char_store = CharacterStore(root_dir=data_dir / "characters")
    monkeypatch.setattr(api_v1, "_job_store", job_store)
    monkeypatch.setattr(api_v1, "_char_store", char_store)

    client = TestClient(create_app())
    return {
        "client": client,
        "data_dir": data_dir,
        "exports_dir": exports_dir,
    }
