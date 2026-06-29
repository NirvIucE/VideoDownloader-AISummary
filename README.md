<!--
 * @Author: NirvIucE 1750682685@qq.com
 * @Date: 2026-06-29 20:49:09
 * @LastEditors: NirvIucE 1750682685@qq.com
 * @LastEditTime: 2026-06-30 03:49:27
 * @FilePath: \my-free_down_video\README.md
 * @Description: 这是默认设置,请设置`customMade`, 打开koroFileHeader查看配置 进行设置: https://github.com/OBKoro1/koro1FileHeader/wiki/%E9%85%8D%E7%BD%AE
-->
# 视频下载器 (Video Downloader)

一个面向普通用户的桌面级多平台视频下载工具。Phase 1 优先支持 **Bilibili**。

## 项目亮点

- **零安装体验**：用户解压即用，无需安装 Python、Node.js
- **Web 界面**：双击 `启动.bat` → 浏览器自动打开 → 粘贴链接即可下载
- **插件化架构**：`PlatformAdapter` 模式，新增平台无需修改核心代码
- **高性能**：FastAPI + Uvicorn 异步后端，SSE 实时进度

## 技术栈

| 层 | 技术 |
|----|------|
| 前端 | Vue 3 + Vite + Pinia + Tailwind CSS + Axios |
| 后端 | FastAPI + Uvicorn + Pydantic + httpx |
| 核心 | yt-dlp（视频解析）+ ffmpeg（合并） |
| 开发工具 | uv（Python 虚拟环境管理） |

## 快速开始

```bash
# 后端
cd backend
uv venv && .venv\Scripts\activate
uv pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# 前端
cd frontend
npm install && npm run dev
```

访问 `http://localhost:5173` → 开发环境就绪。

## 项目结构

```
├── 技术方案.md          ← 完整技术文档
├── backend/             ← FastAPI 后端
├── frontend/            ← Vue 3 前端
└── dist/                ← 分发包（构建产物）
```

详细设计、API 路由、打包方案、扩展指南 → 见 **[技术方案.md](./技术方案.md)**
