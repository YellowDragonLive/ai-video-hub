"""小云雀 Seedance 2.5 两阶段 Provider 适配器（从 VMD Studio 独立迁出，支持 CLI 与 Mock）。"""

from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import subprocess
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

DRAFT_MODEL = "Seedance_2.5_draft"


def _is_mock() -> bool:
    val = os.environ.get("XYQ_MOCK", "1").strip().lower()
    return val not in ("0", "false", "no", "off")


def _find_cli() -> str:
    env_cli = os.environ.get("XYQ_CLI_PATH", "").strip()
    if env_cli:
        return env_cli
    for name in ("pippit-tool-cli.cmd", "pippit-tool-cli"):
        found = shutil.which(name)
        if found:
            return found
    return ""


def _scrub(text: str) -> str:
    return re.sub(r"ak-[A-Za-z0-9_\-]{8,}", "ak-***", text)


class SeedanceProvider(VideoGenProvider):
    """小云雀 Seedance 2.5 两阶段适配器（Draft 480p → Final 1080p）。"""

    def __init__(self) -> None:
        self._mock_tasks: dict[str, dict[str, Any]] = {}

    def info(self) -> ProviderInfo:
        mock = _is_mock()
        cli = _find_cli()
        return ProviderInfo(
            id="seedance",
            name="小云雀 Seedance 2.5",
            badge="两阶段 · Draft→1080P",
            description="支持先出 480P 低价样片（Draft），满意后再转 1080P 正式成片",
            supports_draft_to_final=True,
            ratios=["9:16", "16:9", "1:1", "3:4", "4:3"],
            min_duration=4,
            max_duration=30,
            default_duration=10,
            mock_mode=mock,
            ready=mock or bool(cli),
            cost_hint="样片低价试错 · 正式成片约 ¥1/秒",
        )

    def submit(self, req: GenerateRequest) -> SubmitReceipt:
        if not req.video_path.is_file():
            raise ProviderError(f"参考视频不存在: {req.video_path}")
        if not req.prompt.strip():
            raise ProviderError("提示词不能为空")

        if _is_mock():
            run_id = "xyq_mock_" + secrets.token_hex(5)
            thread_id = "th_" + secrets.token_hex(4)
            self._mock_tasks[run_id] = {
                "polls": 0,
                "source_video": str(req.video_path),
                "is_final": not req.draft,
            }
            return SubmitReceipt(
                provider_id="seedance",
                external_job_id=run_id,
                thread_id=thread_id,
                run_id=run_id,
                raw={"mock": True, "model": DRAFT_MODEL},
            )

        cli = _find_cli()
        if not cli:
            raise ProviderError("未找到 pippit-tool-cli，请配置 XYQ_CLI_PATH 或开启 XYQ_MOCK=1")

        cmd = [
            cli,
            "generate-video",
            "--model",
            DRAFT_MODEL,
            "--prompt",
            req.prompt,
            "--video",
            str(req.video_path),
            "--task-type",
            "reference",
            "--ratio",
            req.ratio,
            "--duration",
            str(req.duration),
        ]
        if req.draft:
            cmd.append("--draft")
        for img in req.image_paths:
            cmd.extend(["--image", str(img)])

        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120, check=False)
        if proc.returncode != 0:
            raise ProviderError(f"Seedance 提交失败: {_scrub((proc.stderr or proc.stdout)[:300])}")
        data = json.loads(proc.stdout)
        thread_id = str(data.get("thread_id") or "")
        run_id = str(data.get("run_id") or "")
        return SubmitReceipt(
            provider_id="seedance",
            external_job_id=run_id or thread_id,
            thread_id=thread_id,
            run_id=run_id,
            link=str(data.get("link") or ""),
            raw=data,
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
                out = download_dir / f"{external_job_id}.mp4"
                if not out.exists():
                    out.write_bytes(b"MOCK_SEEDANCE_MP4_DATA")
                return PollReceipt(
                    status="final_done" if is_final else "draft_done",
                    output_videos=[str(out)],
                    draft_task_id="" if is_final else f"draft_{external_job_id}",
                    raw={"mock": True},
                )
            task["polls"] += 1
            if task["polls"] < 2:
                return PollReceipt(status="running", raw={"mock": True, "progress": 50})
            src = Path(task["source_video"])
            out = download_dir / f"{external_job_id}.mp4"
            if src.is_file():
                shutil.copyfile(src, out)
            else:
                out.write_bytes(b"MOCK_SEEDANCE_MP4_DATA")
            done_status = "final_done" if (is_final or task.get("is_final")) else "draft_done"
            return PollReceipt(
                status=done_status,
                output_videos=[str(out)],
                draft_task_id="" if done_status == "final_done" else f"draft_{external_job_id}",
                raw={"mock": True, "progress": 100},
            )

        cli = _find_cli()
        if not cli:
            raise ProviderError("未找到 pippit-tool-cli")
        cmd = [
            cli,
            "query-result",
            "--thread-id",
            thread_id,
            "--run-id",
            run_id or external_job_id,
            "--download-dir",
            str(download_dir),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120, check=False)
        if proc.returncode != 0:
            raise ProviderError(f"Seedance 查询失败: {_scrub((proc.stderr or proc.stdout)[:300])}")
        data = json.loads(proc.stdout)
        st = str(data.get("status") or "").lower()
        if st in ("pending", "running", "processing"):
            return PollReceipt(status="running", raw=data)
        if st in ("failed", "error"):
            return PollReceipt(status="failed", error=str(data.get("error") or "任务失败"), raw=data)
        videos = [str(p) for p in (data.get("videos") or [])]
        done_status = "final_done" if is_final else "draft_done"
        return PollReceipt(
            status=done_status,
            output_videos=videos,
            draft_task_id=str(data.get("draft_task_id") or ""),
            raw=data,
        )

    def promote_to_final(self, draft_task_id: str) -> SubmitReceipt:
        if not draft_task_id:
            raise ProviderError("缺少 draft_task_id，无法转正式成片")
        if _is_mock():
            run_id = "xyq_final_" + secrets.token_hex(5)
            self._mock_tasks[run_id] = {"polls": 0, "source_video": "", "is_final": True}
            return SubmitReceipt(
                provider_id="seedance",
                external_job_id=run_id,
                thread_id="th_final_" + secrets.token_hex(3),
                run_id=run_id,
                raw={"mock": True, "from_draft": draft_task_id},
            )

        cli = _find_cli()
        if not cli:
            raise ProviderError("未找到 pippit-tool-cli")
        cmd = [
            cli,
            "generate-video",
            "--model",
            DRAFT_MODEL,
            "--draft-task-id",
            draft_task_id,
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120, check=False)
        if proc.returncode != 0:
            raise ProviderError(f"Seedance 转成片失败: {_scrub((proc.stderr or proc.stdout)[:300])}")
        data = json.loads(proc.stdout)
        return SubmitReceipt(
            provider_id="seedance",
            external_job_id=str(data.get("run_id") or ""),
            thread_id=str(data.get("thread_id") or ""),
            run_id=str(data.get("run_id") or ""),
            raw=data,
        )
