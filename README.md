# 视频下载器 (Video Downloader)

一个面向普通用户的桌面级多平台视频下载工具。支持 **Bilibili**、**YouTube** 及 yt-dlp 覆盖的 1800+ 平台。

## 项目亮点

- **零安装体验**：用户解压即用，无需安装 Python、Node.js
- **Web 界面**：双击 `启动.bat` → 浏览器自动打开 → 粘贴链接即可下载
- **插件化架构**：`PlatformAdapter` 模式，新增平台无需修改核心代码
- **高性能**：FastAPI + Uvicorn 异步后端，SSE 实时进度
- **多平台**：B站专用适配器（格式去重+文件大小）+ yt-dlp 兜底（YouTube 等）

## 技术栈

| 层 | 技术 |
|----|------|
| 前端 | Vue 3 + Vite + Tailwind CSS + Axios |
| 后端 | FastAPI + Uvicorn + Pydantic + httpx |
| 核心 | yt-dlp（视频解析与下载）+ ffmpeg（合并） |

> 前端未引入 Pinia/Vue Router：Phase 1 仅 3 个组件，通过 `App.vue` 中的 `ref()` 集中管理状态。

## 快速开始

```bash
# 后端（终端1）
cd backend
pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8080

# 前端（终端2）
cd frontend
npm install
npx vite
```

访问 `http://localhost:5173` → 开发环境就绪。

## API 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| `GET` | `/api/health` | 健康检查 |
| `POST` | `/api/video/parse` | 解析视频信息 |
| `POST` | `/api/video/download` | 下载视频（SSE 流式进度） |
| `GET` | `/api/video/proxy-image` | 图片代理（绕过 ORB 限制） |
| `GET` | `/api/video/platforms` | 支持的平台列表 |
| `GET` | `/docs` | Swagger API 文档 |

## 项目结构

```
├── 技术方案.md          ← 完整技术文档
├── backend/             ← FastAPI 后端
│   ├── app/
│   │   ├── main.py
│   │   ├── api/v1/video.py
│   │   ├── core/        (config, manager, sse)
│   │   └── services/adapters/
│   │       ├── base.py        ← PlatformAdapter 抽象基类
│   │       ├── bilibili.py    ← B站适配器
│   │       └── generic.py     ← 通用 yt-dlp 适配器
│   ├── test.py           ← B站测试
│   └── test_generic.py   ← 通用平台测试
└── frontend/            ← Vue 3 前端
    └── src/
        ├── App.vue       ← 根组件（状态管理中心）
        ├── api/video.js  ← API 封装
        └── components/
            ├── UrlInput.vue
            └── VideoResult.vue
```

## 开发阶段

| Phase | 内容 | 状态 |
|-------|------|------|
| 0 | 项目脚手架 | ✅ |
| 1 | B站适配器 | ✅ |
| 2 | Web UI | ✅ |
| 3 | 下载进度 SSE | ✅ |
| 3.5 | 切换 yt-dlp 内置下载器 | ✅ |
| 4 | 其他平台适配器 | 🔲 |
| 5 | 打包分发 | ✅ |
| 6 | 批量下载 | 🔲 |
| 7 | AI 视频总结 | 🔲 |

详细设计、架构说明、打包方案、扩展指南 → 见 **[技术方案.md](./技术方案.md)**
