# AI Video Hub 项目交接锚点 (`HANDOFF.md`)

| 维度 | 当前真值 |
| :--- | :--- |
| 仓库路径 | `X:\ai_tool\ai-video-hub`（独立 Git 仓库，与 `X:\ai_tool\vmd_studio_repo` 解耦） |
| 端口分配 | 后端 `127.0.0.1:8100`（内置静态前端），开发模式前端 Vite `127.0.0.1:5180` |
| Python 环境 | 直接复用 `X:\ai_tool\vmd_studio_repo\backend\.venv\Scripts\python.exe`（或自建 `.venv` 装 `backend/requirements.txt`） |
| 上游只读目录 | `VMD_STUDIO_EXPORTS_DIR`（默认 `X:\ai_tool\vmd_studio_repo\data\renders`） |
| 内置模型 | `magi2`（MAGI-2，默认主力，`MAGI2_MOCK=1`）· `seedance`（小云雀 Seedance 2.5，`XYQ_MOCK=1`） |

## 必跑验证命令

```powershell
X:\ai_tool\vmd_studio_repo\backend\.venv\Scripts\python.exe -m pytest X:\ai_tool\ai-video-hub\backend\tests --rootdir=X:\ai_tool\ai-video-hub\backend -q
Set-Location X:\ai_tool\ai-video-hub\frontend; npm run build
```

## 接入真实 MAGI-2 步骤
1. 复制 `.env.example` 为 `.env`；
2. 设置 `MAGI2_MOCK=0`、`MAGI2_API_BASE`、`MAGI2_API_KEY`、`MAGI2_MODEL`；
3. 按平台实际 HTTP 字段在 `backend/app/providers/magi2_provider.py` 微调请求体/响应体字段映射即可（零改路由与前端）。
