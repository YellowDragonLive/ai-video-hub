"""多模型视频生成 Provider 抽象基类与统一数据结构。"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class ProviderError(RuntimeError):
    """第三方视频模型调用异常（错误消息严禁包含任何密钥）。"""


@dataclass(frozen=True)
class ProviderInfo:
    """前端卡片与路由展示用的模型元信息。"""

    id: str
    name: str
    badge: str
    description: str
    supports_draft_to_final: bool
    ratios: list[str]
    min_duration: int
    max_duration: int
    default_duration: int
    mock_mode: bool
    ready: bool
    cost_hint: str


@dataclass
class GenerateRequest:
    """跨模型统一的参考视频生成请求。"""

    provider_id: str
    prompt: str
    video_path: Path
    image_paths: list[Path] = field(default_factory=list)
    ratio: str = "9:16"
    duration: int = 10
    draft: bool = True
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class SubmitReceipt:
    """模型任务提交回执。"""

    provider_id: str
    external_job_id: str
    thread_id: str = ""
    run_id: str = ""
    link: str = ""
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class PollReceipt:
    """模型任务轮询结果。"""

    status: str  # running | draft_done | final_done | failed
    output_videos: list[str] = field(default_factory=list)
    draft_task_id: str = ""
    error: str = ""
    raw: dict[str, Any] = field(default_factory=dict)


class VideoGenProvider(ABC):
    """所有视频生成模型适配器必须实现的统一插件接口。"""

    @abstractmethod
    def info(self) -> ProviderInfo:
        """返回模型能力、就绪状态与是否处于 Mock 仿真模式。"""

    @abstractmethod
    def submit(self, req: GenerateRequest) -> SubmitReceipt:
        """提交参考视频生成任务（Draft 或直出成片）。"""

    @abstractmethod
    def poll(
        self,
        external_job_id: str,
        *,
        download_dir: Path,
        thread_id: str = "",
        run_id: str = "",
        is_final: bool = False,
    ) -> PollReceipt:
        """查询任务进度并在完成时将结果视频下载至 download_dir。"""

    def promote_to_final(self, draft_task_id: str) -> SubmitReceipt:
        """可选：将支持两阶段的 Draft 样片升级为高清正式成片。"""
        raise ProviderError(f"模型 {self.info().name} 为单阶段直出模型，无需二次转正式成片")
