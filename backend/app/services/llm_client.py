"""轻量 OpenAI 兼容 LLM 客户端（零第三方 SDK 依赖，凭证自动脱敏）。"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass

DEFAULT_BASE = "http://127.0.0.1:7864/workbuddy-panel/v1"
DEFAULT_MODEL = "workbuddy/deepseek-v4.1-flash"
DEFAULT_MAX_TOKENS = 2000


class LlmError(RuntimeError):
    """LLM 调用失败（不含密钥）。"""


@dataclass
class ChatResult:
    content: str
    model: str = ""


def llm_config() -> dict[str, object]:
    base = os.environ.get("VMD_LLM_BASE", DEFAULT_BASE).rstrip("/")
    key = os.environ.get("VMD_LLM_KEY", "").strip()
    model = os.environ.get("VMD_LLM_MODEL", DEFAULT_MODEL)
    return {"base": base, "key": key, "model": model, "ready": bool(key)}


def _scrub(text: str) -> str:
    text = re.sub(r"wbk_[A-Za-z0-9_\-]{10,}", "wbk_***", text)
    text = re.sub(r"sk-[A-Za-z0-9_\-]{10,}", "sk-***", text)
    return text


def chat(messages: list[dict[str, str]], *, max_tokens: int = DEFAULT_MAX_TOKENS, timeout: int = 90) -> ChatResult:
    cfg = llm_config()
    if not cfg["ready"]:
        raise LlmError("未配置 VMD_LLM_KEY")
    body = json.dumps(
        {"model": cfg["model"], "messages": messages, "max_tokens": max_tokens},
        ensure_ascii=False,
    ).encode("utf-8")
    req = urllib.request.Request(
        f"{cfg['base']}/chat/completions",
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {cfg['key']}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.HTTPError, OSError) as exc:
        raise LlmError(f"LLM 请求失败: {_scrub(str(exc))}") from exc

    choices = data.get("choices") or []
    content = str(((choices[0].get("message") or {}).get("content") or "") if choices else "").strip()
    return ChatResult(content=content, model=str(data.get("model") or cfg["model"]))
