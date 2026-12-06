"""AI Video Hub FastAPI 应用入口。"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.v1 import router as v1_router
from app.config import STATIC_DIR, ensure_data_dirs


def create_app() -> FastAPI:
    ensure_data_dirs()
    app = FastAPI(
        title="AI Video Hub",
        version="0.1.0",
        description="多模型 AI 真人舞蹈视频生成工作台（支持 MAGI-2 / Seedance 与 VMD Studio 导出包对接）",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(v1_router)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "ai-video-hub"}

    if STATIC_DIR.is_dir():
        app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")

    return app


app = create_app()
