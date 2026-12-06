"""多模型 Provider 注册中心（新增模型只需注册 1 个适配器，零改上层路由与前端）。"""

from __future__ import annotations

from app.providers.base import ProviderError, ProviderInfo, VideoGenProvider
from app.providers.magi2_provider import Magi2Provider
from app.providers.seedance_provider import SeedanceProvider

_PROVIDERS: dict[str, VideoGenProvider] = {
    "magi2": Magi2Provider(),
    "seedance": SeedanceProvider(),
}


def list_providers() -> list[ProviderInfo]:
    """按推荐优先级返回所有已注册模型（MAGI-2 排首位）。"""
    return [p.info() for p in _PROVIDERS.values()]


def get_provider(provider_id: str) -> VideoGenProvider:
    pid = (provider_id or "").strip().lower()
    if pid not in _PROVIDERS:
        raise ProviderError(f"未知的 AI 视频模型: {provider_id}（可选: {', '.join(_PROVIDERS.keys())}）")
    return _PROVIDERS[pid]
