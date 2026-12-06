"""AI Video Hub v1 路由（全业务接口统一 POST + JSON Body，仅静态媒体读取用 GET）。"""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.config import DATA_DIR, get_vmd_exports_dir
from app.providers.base import GenerateRequest, ProviderError
from app.providers.registry import get_provider, list_providers
from app.services import inbox_service, mux_service, prompt_builder
from app.services.character_store import CharacterStore
from app.services.job_store import JobStore

router = APIRouter(prefix="/api/v1", tags=["ai-video-hub"])

_job_store = JobStore()
_char_store = CharacterStore()


def get_job_store() -> JobStore:
    return _job_store


def get_char_store() -> CharacterStore:
    return _char_store


def _is_allowed_media(path: Path) -> bool:
    """严格限制媒体流接口仅允许读取本仓 data/ 或上游 VMD Studio 导出目录内文件。"""
    try:
        rp = path.resolve()
    except OSError:
        return False
    allowed_roots = [DATA_DIR.resolve(), get_vmd_exports_dir().resolve()]
    for root in allowed_roots:
        try:
            rp.relative_to(root)
            return rp.is_file()
        except ValueError:
            continue
    return False


# ---- 1. 多模型 Provider ----


@router.post("/providers/list")
def api_list_providers() -> dict[str, Any]:
    return {"items": [asdict(p) for p in list_providers()]}


# ---- 2. VMD Studio 导出收件箱与本地上传 ----


class InboxScanBody(BaseModel):
    limit: int = Field(30, ge=1, le=100)


@router.post("/inbox/scan")
def api_inbox_scan(body: InboxScanBody) -> dict[str, Any]:
    exports_dir = get_vmd_exports_dir()
    items = inbox_service.scan_vmd_exports(exports_dir=exports_dir, limit=body.limit)
    return {"exports_dir": str(exports_dir), "items": items}


@router.post("/inbox/upload")
async def api_inbox_upload(file: UploadFile = File(...)) -> dict[str, Any]:
    content = await file.read()
    try:
        return inbox_service.save_uploaded_media(file.filename or "upload.mp4", content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/media/raw")
def api_media_raw(path: str = Query(..., description="本地受控绝对路径")) -> FileResponse:
    target = Path(path)
    if not _is_allowed_media(target):
        raise HTTPException(status_code=404, detail="媒体文件不存在或不在允许目录内")
    return FileResponse(path=str(target.resolve()))


# ---- 3. 任务提交、轮询、转成片、合音乐与效果打标 ----


class JobSubmitBody(BaseModel):
    provider_id: str = Field("magi2", description="模型 Provider ID，如 magi2 / seedance")
    prompt: str = Field(..., min_length=1)
    video_path: str = Field(..., min_length=1)
    audio_path: str | None = None
    image_paths: list[str] = Field(default_factory=list)
    character_id: str | None = None
    ratio: str = "9:16"
    duration: int = Field(15, ge=4, le=30)
    draft: bool = True


@router.post("/jobs/submit")
def api_jobs_submit(body: JobSubmitBody) -> dict[str, Any]:
    try:
        provider = get_provider(body.provider_id)
        receipt = provider.submit(
            GenerateRequest(
                provider_id=body.provider_id,
                prompt=body.prompt,
                video_path=Path(body.video_path),
                image_paths=[Path(p) for p in body.image_paths if p],
                ratio=body.ratio,
                duration=body.duration,
                draft=body.draft,
            )
        )
    except ProviderError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    rec = get_job_store().create(
        {
            "provider_id": provider.info().id,
            "provider_name": provider.info().name,
            "external_job_id": receipt.external_job_id,
            "thread_id": receipt.thread_id,
            "run_id": receipt.run_id,
            "prompt": body.prompt,
            "video_path": body.video_path,
            "audio_path": body.audio_path,
            "image_paths": body.image_paths,
            "character_id": body.character_id,
            "ratio": body.ratio,
            "duration": body.duration,
            "is_final": not (body.draft and provider.info().supports_draft_to_final),
        }
    )
    return {"ok": True, "job": rec}


class JobListBody(BaseModel):
    limit: int = Field(50, ge=1, le=200)
    provider_id: str | None = None


@router.post("/jobs/list")
def api_jobs_list(body: JobListBody) -> dict[str, Any]:
    return {"items": get_job_store().list(limit=body.limit, provider_id=body.provider_id)}


class JobIdBody(BaseModel):
    job_id: str


@router.post("/jobs/poll")
def api_jobs_poll(body: JobIdBody) -> dict[str, Any]:
    store = get_job_store()
    rec = store.get(body.job_id)
    if rec is None:
        raise HTTPException(status_code=404, detail=f"任务不存在: {body.job_id}")
    if rec.get("status") in ("final_done", "failed"):
        return {"ok": True, "job": rec}
    try:
        provider = get_provider(str(rec.get("provider_id") or "magi2"))
        poll_res = provider.poll(
            str(rec.get("external_job_id") or ""),
            download_dir=store.job_output_dir(body.job_id),
            thread_id=str(rec.get("thread_id") or ""),
            run_id=str(rec.get("run_id") or ""),
            is_final=bool(rec.get("is_final")),
        )
    except ProviderError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    updated = store.update(
        body.job_id,
        {
            "status": poll_res.status,
            "output_videos": poll_res.output_videos or rec.get("output_videos", []),
            "draft_task_id": poll_res.draft_task_id or rec.get("draft_task_id", ""),
            "error": poll_res.error,
        },
    )
    return {"ok": True, "job": updated}


@router.post("/jobs/promote")
def api_jobs_promote(body: JobIdBody) -> dict[str, Any]:
    store = get_job_store()
    rec = store.get(body.job_id)
    if rec is None:
        raise HTTPException(status_code=404, detail=f"任务不存在: {body.job_id}")
    try:
        provider = get_provider(str(rec.get("provider_id") or ""))
        receipt = provider.promote_to_final(str(rec.get("draft_task_id") or ""))
    except ProviderError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    updated = store.update(
        body.job_id,
        {
            "status": "running",
            "is_final": True,
            "external_job_id": receipt.external_job_id,
            "thread_id": receipt.thread_id,
            "run_id": receipt.run_id,
        },
    )
    return {"ok": True, "job": updated}


@router.post("/jobs/mux")
def api_jobs_mux(body: JobIdBody) -> dict[str, Any]:
    store = get_job_store()
    rec = store.get(body.job_id)
    if rec is None:
        raise HTTPException(status_code=404, detail=f"任务不存在: {body.job_id}")
    vids = rec.get("output_videos") or []
    audio_path = rec.get("audio_path")
    if not vids:
        raise HTTPException(status_code=400, detail="该任务尚未产出视频文件")
    if not audio_path:
        raise HTTPException(status_code=400, detail="该任务未关联音轨路径")
    src_video = Path(str(vids[0]))
    out_video = src_video.with_name(f"{src_video.stem}_含音乐.mp4")
    try:
        mux_service.mux_video_and_audio(src_video, Path(str(audio_path)), out_video)
    except (FileNotFoundError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    updated = store.update(body.job_id, {"composed_video": str(out_video.resolve())})
    return {"ok": True, "job": updated}


class JobRateBody(BaseModel):
    job_id: str
    rating: str = Field("", pattern=r"^(|good|ok|bad)$")
    note: str = ""


@router.post("/jobs/rate")
def api_jobs_rate(body: JobRateBody) -> dict[str, Any]:
    updated = get_job_store().update(body.job_id, {"rating": body.rating, "note": body.note.strip()})
    if updated is None:
        raise HTTPException(status_code=404, detail=f"任务不存在: {body.job_id}")
    return {"ok": True, "job": updated}


@router.post("/jobs/delete")
def api_jobs_delete(body: JobIdBody) -> dict[str, Any]:
    return {"ok": get_job_store().delete(body.job_id)}


# ---- 4. 角色人设与参考图库 ----


@router.post("/characters/list")
def api_characters_list() -> dict[str, Any]:
    return {"items": get_char_store().list_characters()}


class CharacterCreateBody(BaseModel):
    name: str = Field(..., min_length=1, max_length=60)
    bio: str = ""
    color: str = "#60a5fa"
    tags: list[str] = Field(default_factory=list)


@router.post("/characters/create")
def api_characters_create(body: CharacterCreateBody) -> dict[str, Any]:
    return {"ok": True, "character": get_char_store().create_character(**body.model_dump())}


@router.post("/characters/upload-asset")
async def api_characters_upload_asset(
    character_id: str = Form(...),
    asset_type: str = Form("look"),
    note: str = Form(""),
    file: UploadFile = File(...),
) -> dict[str, Any]:
    content = await file.read()
    try:
        asset = get_char_store().add_asset(
            character_id,
            filename=file.filename or "ref.png",
            content=content,
            asset_type=asset_type,
            note=note,
        )
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True, "asset": asset}


class CharacterDeleteAssetBody(BaseModel):
    character_id: str
    asset_id: str


@router.post("/characters/delete-asset")
def api_characters_delete_asset(body: CharacterDeleteAssetBody) -> dict[str, Any]:
    return {"ok": get_char_store().delete_asset(body.character_id, body.asset_id)}


class CharacterIdBody(BaseModel):
    character_id: str


@router.post("/characters/delete")
def api_characters_delete(body: CharacterIdBody) -> dict[str, Any]:
    return {"ok": get_char_store().delete_character(body.character_id)}


# ---- 5. 提示词助手（生成 + 一句话就地迭代）----


class PromptDraftBody(BaseModel):
    character_id: str | None = None
    style: str = "流行直拍"
    image_count: int = 1
    video_name: str = "参考舞蹈.mp4"
    provider_id: str = "magi2"


@router.post("/prompt/draft")
def api_prompt_draft(body: PromptDraftBody) -> dict[str, Any]:
    char = get_char_store().get_character(body.character_id) if body.character_id else None
    return prompt_builder.draft_prompt(
        character=char,
        style=body.style,
        image_count=body.image_count,
        video_name=body.video_name,
        provider_id=body.provider_id,
    )


class PromptRefineBody(BaseModel):
    current_prompt: str
    instruction: str


@router.post("/prompt/refine")
def api_prompt_refine(body: PromptRefineBody) -> dict[str, Any]:
    return prompt_builder.refine_prompt(
        current_prompt=body.current_prompt,
        instruction=body.instruction,
    )
