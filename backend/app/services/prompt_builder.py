"""多模型通用六段式提示词生成器与就地迭代助手（兼容 MAGI-2 / Seedance，支持无 LLM 降级模板）。"""

from __future__ import annotations

from typing import Any

from app.services import llm_client

SYSTEM_PROMPT = """你是 AI 真人舞蹈视频生成的提示词专家。
用户会提供一段 3D 参考视频（或外部动作参考视频）以及角色参考图，交由 MAGI-2 或 Seedance 生成高质量真人短视频。

请严格按以下六段【】结构输出中文提示词（不要使用 Markdown 标题、表格或代码块，不要写分辨率/时长/帧率等接口参数）：
【图像参考】明确每张参考图的作用（如参考图1定人物外形与穿搭，参考图2定场景）
【主体】人物外貌、气质、表情与微动作神态
【舞蹈】跟随参考视频的肢体动作幅度、节奏感与收尾动作自然度
【场景与灯光】环境氛围、主光色温、轮廓光与真实阴影接地感
【镜头】完全忠实跟随参考视频的运镜与景别变化，不凭空编造切镜
【风格】整体画面质感（如写实直拍、K-pop MV、微胶片颗粒、皮肤发丝真实物理质感）"""


def _fallback_template(
    *,
    character_name: str,
    character_bio: str,
    style: str,
    image_count: int,
    video_name: str,
    provider_id: str,
) -> str:
    ref_line = (
        f"严格锚定参考图1中的{character_name}人物外形、五官与服饰细节保持高度一致"
        if image_count == 1
        else f"参考图1锁定{character_name}的人物外观与服饰，其余共{image_count}张参考图用于补充场景与配饰细节"
        if image_count > 1
        else f"生成年轻自然、五官精致的{character_name}真人形象"
    )
    bio_hint = f"，{character_bio}" if character_bio else ""
    return (
        f"【图像参考】{ref_line}。\n"
        f"【主体】真人实拍质感的{character_name}{bio_hint}，神态自信灵动，随音乐自然呼吸与眼神交互，发丝与衣摆随动作真实飘动。\n"
        f"【舞蹈】严格1:1跟随参考视频（{video_name}）中的全身骨骼动作、手势细节与重心转移，脚步稳健踩实地面不滑步，结尾自然定格亮相。\n"
        f"【场景与灯光】高质感{style}舞台环境，柔和主光勾勒立体五官，冷暖轮廓光分离人物与背景，脚底保留自然接触阴影。\n"
        f"【镜头】100% 忠实复现参考视频的机位推拉与构图景别，画面流畅连贯，不额外增加闪烁或硬切。\n"
        f"【风格】{style}真人直拍电影感（适配 {provider_id.upper()}），自然皮肤纹理与真实布料褶皱，零塑料感、零畸变。"
    )


def draft_prompt(
    *,
    character: dict[str, Any] | None = None,
    style: str = "流行直拍",
    image_count: int = 1,
    video_name: str = "参考舞蹈.mp4",
    provider_id: str = "magi2",
) -> dict[str, Any]:
    cname = (character or {}).get("name") or "主角"
    cbio = (character or {}).get("bio") or ""
    if not llm_client.llm_config()["ready"]:
        return {
            "prompt": _fallback_template(
                character_name=cname,
                character_bio=cbio,
                style=style,
                image_count=image_count,
                video_name=video_name,
                provider_id=provider_id,
            ),
            "source": "template",
        }
    user_msg = (
        f"目标视频模型：{provider_id}\n"
        f"风格关键词：{style}\n"
        f"角色名：{cname}\n"
        f"角色简介：{cbio or '无'}\n"
        f"参考图数量：{image_count} 张\n"
        f"参考视频名：{video_name}\n"
        "请生成可直接提交的六段式提示词。"
    )
    try:
        res = llm_client.chat(
            [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user_msg}]
        )
        if res.content:
            return {"prompt": res.content, "source": "llm", "model": res.model}
    except llm_client.LlmError:
        pass
    return {
        "prompt": _fallback_template(
            character_name=cname,
            character_bio=cbio,
            style=style,
            image_count=image_count,
            video_name=video_name,
            provider_id=provider_id,
        ),
        "source": "template_fallback",
    }


def refine_prompt(*, current_prompt: str, instruction: str) -> dict[str, Any]:
    """根据用户一句话指令（如“换古风夜景”）就地改写提示词。"""
    base = current_prompt.strip()
    inst = instruction.strip()
    if not inst:
        return {"prompt": base, "source": "unchanged"}
    if not llm_client.llm_config()["ready"]:
        return {"prompt": f"{base}\n【补充调整】{inst}", "source": "append_fallback"}
    try:
        res = llm_client.chat(
            [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": f"现有提示词如下：\n{base}\n\n请按以下要求微调并输出完整新版提示词：{inst}",
                },
            ]
        )
        if res.content:
            return {"prompt": res.content, "source": "llm", "model": res.model}
    except llm_client.LlmError:
        pass
    return {"prompt": f"{base}\n【补充调整】{inst}", "source": "append_fallback"}
