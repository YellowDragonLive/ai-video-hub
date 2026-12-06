# AI Video Hub — 架构与代码地图 (`ARCHITECTURE_MAP.md`)

> **定位**：与 `X:\ai_tool\vmd_studio_repo` 物理隔离的独立多模型 AI 视频生成应用；两仓**零代码 import 耦合**，仅通过 `VMD_STUDIO_EXPORTS_DIR` 文件夹交付契约单向只读交接。

```mermaid
flowchart LR
    VMD["VMD Studio (8000/5173)<br/>3D 预览与导出<br/>data/renders/{white,color}/"] -. "只读扫描 mp4 + 同名音轨 + bundle.json" .-> INB["inbox_service.py"]
    LOC["本地上传任意视频<br/>(抖音真人/外部视频)"] --> INB
    INB --> API["api/v1.py<br/>全 POST + JSON Body"]
    CHAR["character_store.py<br/>角色与参考图库"] --> API
    PRM["prompt_builder.py + llm_client.py<br/>六段提示词生成与微调"] --> API
    API --> REG["providers/registry.py"]
    REG --> P1["magi2_provider.py<br/>MAGI-2 (主力低价)"]
    REG --> P2["seedance_provider.py<br/>Seedance 2.5 (两阶段)"]
    API --> STORE["job_store.py (JSONL 台账 + 好/差打标)"]
    API --> MUX["mux_service.py (FFmpeg 无损合音轨)"]
```

## 目录与模块职责（全文件严格 < 400 行）

| 层级 | 文件 | 职责 |
| :--- | :--- | :--- |
| 配置真源 | `backend/app/config.py` | 路径、环境变量与允许媒体扩展唯一真源 |
| Provider 插件层 | `backend/app/providers/{base,registry,magi2_provider,seedance_provider}.py` | 统一 `VideoGenProvider` 协议；新增任意 AI 模型只需加 1 文件并注册 |
| 业务服务层 | `backend/app/services/{inbox_service,job_store,character_store,llm_client,prompt_builder,mux_service}.py` | 上游只读收件箱、JSONL 台账、角色图库、提示词与 FFmpeg 合音 |
| HTTP 路由层 | `backend/app/api/v1.py` | 业务接口全 `POST + JSON Body`，仅 `/api/v1/media/raw` 用 `GET` 并带白名单目录防穿越校验 |
| 前端工作台 | `frontend/src/{api.ts,App.vue,style.css}` | 三栏零弹窗工作台 + 角色图库管理，编译直出至 `backend/static/` |
