# CS & AI Open-Source Radar

一个开源、可扩展的 **Computer Science & AI 实时热点雷达**，自动从 **GitHub**、**Hacker News**、**arXiv** 与 **Hugging Face** 并发抓取最新项目、社区讨论与前沿论文，完成赛道分类、热度与动量评分、跨平台话题共振检测，并通过 **SSE 实时流** 推送到可视化指挥舱。

## 架构概览

```text
  GitHub Search API ──┐
  Hacker News API  ───┼──► RadarEngine (asyncio.gather + 容错降级)
  arXiv Atom API   ───┤          │
  Hugging Face API ───┘          ▼
                     Taxonomy 赛道分类 & 标签提取
                     Scoring  热度/动量评分 & 跨平台共振
                                 │
                   ┌─────────────┴─────────────┐
                   ▼                           ▼
            SQLite (WAL)                 SSE Event Stream
       items / snapshots / runs          (/api/stream)
                   │                           │
                   └─────────────┬─────────────┘
                                 ▼
                  FastAPI REST + 静态托管 frontend/dist
                  React + TypeScript + Tailwind + Recharts
```

## 核心特性

- **多平台并发采集与优雅降级**：支持 GitHub（双查询控制未认证限流）、Hacker News、arXiv（Atom XML 解析）、Hugging Face Daily Papers（超时自动降级，不阻塞其他数据源）。
- **八大 CS & AI 赛道自动分类**：
  `LLM & Agents`、`Multimodal & Vision`、`ML Systems & Infra`、`Systems & Distributed`、`Security & Crypto`、`DevTools & Languages`、`Robotics & Embodied AI`、`Theory & Algorithms`。
- **热度与飙升动量评分**：按来源特性归一化并结合指数时间衰减，识别高动量话题与 **跨平台共振标签**（同时出现在 ≥2 个平台）。
- **双模式中文情报简报**：零 API Key 开箱即用（启发式简报）；配置 `LLM_API_KEY`（兼容 OpenAI 接口）后可自动切换为 LLM 深度简报，失败时平滑回退。
- **实时看板**：深色科技感 UI、八大赛道雷达图、可交互热点动量矩阵、多维筛选搜索、一键立即扫描与 SSE 实时状态更新。

## 快速开始

### 1. 环境准备

- Python 3.11+
- Node.js 20+

### 2. 安装与构建（Windows PowerShell）

```powershell
cd C:\Users\seewo\.gemini\antigravity\scratch\cs-ai-radar

# 后端虚拟环境与依赖
python -m venv .venv
.\.venv\Scripts\pip install -r backend\requirements.txt

# 前端依赖与构建
cd frontend
npm install
npm run build
cd ..
```

### 3. 启动雷达（前后端一体化）

```powershell
.\.venv\Scripts\uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

打开浏览器访问 `http://127.0.0.1:8000`。

### 4. 可选环境变量（复制 `.env.example` 为 `.env`）

| 变量名 | 默认值 | 说明 |
| --- | --- | --- |
| `GITHUB_TOKEN` | 空 | 可选，填写后可将 GitHub API 限额从 60/h 提升至 5000/h |
| `HF_ENDPOINT` | `https://huggingface.co` | 可选，支持自定义镜像地址（如 `https://hf-mirror.com`） |
| `LLM_API_KEY` | 空 | 可选，OpenAI 兼容接口密钥，用于生成 LLM 智能简报 |
| `LLM_BASE_URL` | `https://api.openai.com/v1` | LLM API 基础地址 |
| `LLM_MODEL` | `gpt-4o-mini` | LLM 模型名称 |
| `REFRESH_INTERVAL_SECONDS` | `900` | 后台自动扫描间隔（秒，最小 60） |
| `DATABASE_PATH` | `data/radar.db` | SQLite 数据库文件路径 |
| `PORT` | `8000` | 服务监听端口 |

## API 接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `GET` | `/api/health` | 服务健康状态、信号总数、各数据源最新状态 |
| `GET` | `/api/items` | 分页与筛选查询（支持 `source`, `domain`, `tag`, `q`, `sort`, `limit`, `offset`） |
| `GET` | `/api/hotspots` | 八大赛道统计、热点话题动量榜、跨平台共振话题、飙升榜 |
| `GET` | `/api/trends` | 历史快照时间序列数据 |
| `GET` | `/api/brief` | 启发式 / LLM 中文情报简报 |
| `POST` | `/api/refresh` | 触发扫描（`?sync=true` 等待完成并返回汇总） |
| `GET` | `/api/stream` | SSE 实时事件流（`sync_started`, `source_done`, `sync_completed`） |

## 运行测试

```powershell
.\.venv\Scripts\python -m pytest backend/tests -v
```

## 扩展新数据源

继承 `backend/collectors/base.py` 中的 `BaseCollector`，实现 `source_name` 与 `async def collect(self, client: httpx.AsyncClient) -> list[RadarItem]`，然后在 `backend/scheduler.py` 的 `RadarEngine.collectors` 列表中注册即可。

## 许可证

[MIT](LICENSE)
