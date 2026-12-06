# 双仓交付契约：VMD Studio ⇄ AI Video Hub

> **原则**：两仓**零代码 import 耦合、零共享数据库、零端口冲突**，仅通过本文件定义的「文件夹交付包契约」单向只读交接。

## 1. 职责切分

| 项目 | 仓库路径 | 端口 | 核心职责 |
| :--- | :--- | :---: | :--- |
| **VMD Studio** | `X:\ai_tool\vmd_studio_repo` | `8000 / 5173` | 动作库、乐句拼舞、GVHMR 动捕、3D 预览、运镜、动作积木、自动口型与高清参考片导出 |
| **AI Video Hub** | `X:\ai_tool\ai-video-hub` | `8100 / 5180` | 多模型 AI 视频生成网关（**MAGI-2** / Seedance / 未来模型）、角色参考图库、提示词助手、同屏对比、FFmpeg 合音乐与效果台账 |

## 2. 文件交付包契约（唯一接触面）

VMD Studio 导出任意白膜或彩色参考视频至 `data/renders/{white,color}/` 时，AI Video Hub 自动按以下规则只读识别：
1. **参考视频**：任意 `.mp4`（排除 `_` 开头的内部缓存目录）；
2. **同区间音轨（自动配对）**：同目录下 `<video.mp4>.wav` / `<video.mp4>.mp3` 或 `<video_stem>.wav` / `<video_stem>.mp3`；
3. **可选元数据边车**：同目录下 `<video_stem>.bundle.json`（可选携带 `song_name`、`bpm`、`camera_preset`、`duration_sec` 供提示词助手自动读取）。

## 3. 主仓后续瘦身计划（两步平滑退役）
- **阶段 1（已完成）**：`X:\ai_tool\ai-video-hub` 独立建仓、单测与前端构建全绿，可立即日常使用；
- **阶段 2（待新仓跑顺且主仓并行改动合入后）**：再从 `vmd_studio_repo` 干净移除旧的 ~7,000 行 AI 提交/角色/提示词代码，并同步调整主仓架构契约 `#8` / `#14` / `#15`。
