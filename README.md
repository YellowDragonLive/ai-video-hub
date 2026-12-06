# AI Video Hub

独立的多模型 AI 真人舞蹈视频生成工作台。从 **VMD Studio** 剥离出所有第三方 AI 视频平台（**MAGI-2** / 小云雀 **Seedance 2.5** / 未来任意低价模型）、角色参考图库与 LLM 提示词助手，仅通过文件夹契约与上游 3D 渲染引擎松耦合对接。

---

## 核心特性

- **多模型插件化网关 (`backend/app/providers/`)**：
  - 首选内置 **MAGI-2**（首发特惠低价主力模型，单阶段直出，默认 `MAGI2_MOCK=1` 零扣费跑通全链路）；
  - 保留 **小云雀 Seedance 2.5**（两阶段 Draft 480P → 1080P 正式成片，默认 `XYQ_MOCK=1`）；
  - 未来接入任何新模型只需新增 1 个 `VideoGenProvider` 子类并在 `registry.py` 注册，前端卡片自动渲染。
- **VMD Studio 交付包自动收件箱**：只读扫描 `VMD_STUDIO_EXPORTS_DIR`（默认 `X:\ai_tool\vmd_studio_repo\data\renders`），自动发现最新导出 `.mp4` 并配对同区间音轨（`.wav`/`.mp3`）；同时也支持直接上传本地任意视频（如抖音真人视频）。
- **角色参考图库 + LLM 提示词助手**：内置六段式提示词生成、一句话就地微调（如“换古风夜景”）与无 LLM 密钥时的零依赖模板降级。
- **同屏对比 · 一键合音乐 · 效果台账**：支持参考视频与 AI 成片并排对照、FFmpeg 无损合音轨以及 `👍好 / 👎差` 效果留痕。

---

## 快速启动

```powershell
# 1. 复制环境变量模板（默认 Mock 模式无需密钥即可体验完整闭环）
Copy-Item .env.example .env

# 2. 启动后端（端口 8100，与 VMD Studio 8000 隔离；可直接复用 VMD Studio 的 Python 3.13 venv）
Set-Location X:\ai_tool\ai-video-hub\backend
X:\ai_tool\vmd_studio_repo\backend\.venv\Scripts\python.exe serve.py --port 8100

# 3. 浏览器打开 http://127.0.0.1:8100 （生产构建已内置；开发模式可在 frontend/ 运行 npm run dev 访问 5180）
```

---

## 测试验证

```powershell
X:\ai_tool\vmd_studio_repo\backend\.venv\Scripts\python.exe -m pytest X:\ai_tool\ai-video-hub\backend\tests --rootdir=X:\ai_tool\ai-video-hub\backend -q
Set-Location X:\ai_tool\ai-video-hub\frontend; npm run build
```

---

## 文档索引

- [ARCHITECTURE_MAP.md](ARCHITECTURE_MAP.md)：后端 Provider 网关与前后端代码地图（SSOT）
- [HANDOFF.md](HANDOFF.md)：跨会话交接锚点、端口与验证命令
- [docs/双仓交付契约_VMDStudio与AIVideoHub.md](docs/双仓交付契约_VMDStudio与AIVideoHub.md)：与 VMD Studio 之间的唯一交接契约
