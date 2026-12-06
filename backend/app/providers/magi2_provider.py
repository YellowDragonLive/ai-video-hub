"""MAGI-2 视频生成 Provider 适配器（主力低价模型，支持标准 HTTP 接入与本地 Mock 闭环）。"""

from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from app.providers.base import (
    GenerateRequest,
    PollReceipt,
    ProviderError,
    ProviderInfo,
    SubmitReceipt,
    VideoGenProvider,
)


def _scrub(text: str) -> str:
    text = re.sub(r"sk-[A-Za-z0-9_\-]{10,}", "sk-***", text)
    text = re.sub(r"(Bearer\s+)[A-Za-z0-9_\-\.]+", r"\1***", text, flags=re.I)
    return text


def _is_mock() -> bool:
    val = os.environ.get("MAGI2_MOCK", "1").strip().lower()
    if val in ("0", "false", "no", "off"):
        return False
    return True


class Magi2Provider(VideoGenProvider):
    """MAGI-2 多模态参考视频生成适配器。

    环境变量：
      - MAGI2_MOCK=1（默认开启本地仿真，零扣费跑通全链路；设 0 后走真实 HTTP API）
      - MAGI2_API_BASE（如 https://api.magi.example/v1）
      - MAGI2_API_KEY
      - MAGI2_MODEL（默认 magi-2）
    """

    def __init__(self) -> None:
        self._mock_tasks: dict[str, dict[str, Any]] = {}

    def info(self) -> ProviderInfo:
        mock = _is_mock()
        key = os.environ.get("MAGI2_API_KEY", "").strip()
        base = os.environ.get("MAGI2_API_BASE", "").strip()
        return ProviderInfo(
            id="magi2",
            name="MAGI-2",
            badge="首发特惠 · 主力",
            description="高性价比动作参考转真人视频模型，单阶段直出，适合每日高频舞蹈成片",
            supports_draft_to_final=False,
            ratios=["9:16", "16:9", "1:1", "3:4"],
            min_duration=4,
            max_duration=30,
            default_duration=15,
            mock_mode=mock,
            ready=mock or bool(key and base),
            cost_hint="首发特惠低价 · 按秒计费",
        )

    def submit(self, req: GenerateRequest) -> SubmitReceipt:
        if not req.video_path.is_file():
            raise ProviderError(f"参考视频不存在: {req.video_path}")
        if not req.prompt.strip():
            raise ProviderError("提示词不能为空")

        if _is_mock():
            job_id = "magi2_mock_" + secrets.token_hex(5)
            self._mock_tasks[job_id] = {
                "polls": 0,
                "source_video": str(req.video_path),
                "prompt": req.prompt,
                "ratio": req.ratio,
                "duration": req.duration,
            }
            return SubmitReceipt(
                provider_id="magi2",
                external_job_id=job_id,
                raw={"mock": True, "model": os.environ.get("MAGI2_MODEL", "magi-2")},
            )

        api_base = os.environ.get("MAGI2_API_BASE", "").strip().rstrip("/")
        api_key = os.environ.get("MAGI2_API_KEY", "").strip()
        model = os.environ.get("MAGI2_MODEL", "magi-2").strip() or "magi-2"
        if not api_base or not api_key:
            raise ProviderError("未配置 MAGI2_API_BASE 或 MAGI2_API_KEY，请在 .env 中填写后重试")

        payload = {
            "model": model,
            "prompt": req.prompt,
            "ratio": req.ratio,
            "duration": req.duration,
            "reference_video": str(req.video_path),
            "reference_images": [str(p) for p in req.image_paths],
        }
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            f"{api_base}/videos/generations",
            data=data,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=60) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="ignore")
            raise ProviderError(f"MAGI-2 提交失败 (HTTP {exc.code}): {_scrub(err_body[:240])}") from exc
        except OSError as exc:
            raise ProviderError(f"MAGI-2 网络异常: {_scrub(str(exc))}") from exc

        ext_id = str(body.get("id") or body.get("task_id") or "")
        if not ext_id:
            raise ProviderError("MAGI-2 响应缺少 task_id")
        return SubmitReceipt(
            provider_id="magi2",
            external_job_id=ext_id,
            raw=body,
        )

    def poll(
        self,
        external_job_id: str,
        *,
        download_dir: Path,
        thread_id: str = "",
        run_id: str = "",
        is_final: bool = False,
    ) -> PollReceipt:
        download_dir.mkdir(parents=True, exist_ok=True)
        if _is_mock():
            task = self._mock_tasks.get(external_job_id)
            if task is None:
                # 允许重启后继续模拟完成
                out = download_dir / f"{external_job_id}.mp4"
                if not out.exists():
                    out.write_bytes(b"MOCK_MAGI2_MP4_DATA")
                return PollReceipt(status="final_done", output_videos=[str(out)], raw={"mock": True})
            task["polls"] += 1
            if task["polls"] < 2:
                return PollReceipt(status="running", raw={"mock": True, "progress": 55})
            src = Path(task["source_video"])
            out = download_dir / f"{external_job_id}.mp4"
            if src.is_file():
                shutil.copyfile(src, out)
            else:
                out.write_bytes(b"MOCK_MAGI2_MP4_DATA")
            return PollReceipt(status="final_done", output_videos=[str(out)], raw={"mock": True, "progress": 100})

        api_base = os.environ.get("MAGI2_API_BASE", "").strip().rstrip("/")
        api_key = os.environ.get("MAGI2_API_KEY", "").strip()
        if not api_base or not api_key:
            raise ProviderError("未配置 MAGI2_API_BASE 或 MAGI2_API_KEY")

        request = urllib.request.Request(
            f"{api_base}/videos/generations/{external_job_id}",
            headers={"Authorization": f"Bearer {api_key}"},
            method="GET",
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except (urllib.error.HTTPError, OSError) as exc:
            raise ProviderError(f"MAGI-2 查询失败: {_scrub(str(exc))}") from exc

        raw_status = str(body.get("status") or "").lower()
        if raw_status in ("queued", "pending", "processing", "running"):
            return PollReceipt(status="running", raw=body)
        if raw_status in ("failed", "error", "cancelled"):
            return PollReceipt(status="failed", error=str(body.get("error") or "生成失败"), raw=body)

        video_url = str(body.get("video_url") or (body.get("output") or {}).get("url") or "")
        outputs: list[str] = []
        if video_url:
            dest = download_dir / f"{external_job_id}.mp4"
            urllib.request.urlretrieve(video_url, dest)
            outputs.append(str(dest))
        return PollReceipt(status="final_done", output_videos=outputs, raw=body)
