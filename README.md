# 视频下载器 (Video Downloader)

一个面向普通用户的桌面级多平台视频下载工具。支持 **Bilibili**、**抖音**、**YouTube** 及 yt-dlp 覆盖的 1800+ 平台。

## 项目亮点

- **零安装体验**：用户解压即用，无需安装 Python、Node.js
- **Web 界面**：双击 `启动.bat` → 浏览器自动打开 → 粘贴链接即可下载
- **插件化架构**：`PlatformAdapter` 模式，新增平台无需修改核心代码
- **高性能**：FastAPI + Uvicorn 异步后端，SSE 实时进度
- **多平台**：B站专用适配器（支持 1080p Cookie 登录）+ 抖音专用适配器（公开API + yt-dlp 回退）+ 通用 yt-dlp 兜底
- **AI 视频解析**（规划中）：字幕提取 + DeepSeek 流式总结/思维导图/AI问答

## 技术栈

| 层 | 技术 |
|----|------|
| 前端 | Vue 3 + Vite + Tailwind CSS + Axios |
| 后端 | FastAPI + Uvicorn + Pydantic + httpx |
| 核心 | yt-dlp（视频解析与下载）+ ffmpeg（合并） |
| AI（规划） | OpenAI SDK → DeepSeek API |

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
| `GET` | `/api/video/cookie-status` | B站 Cookie 状态 |
| `POST` | `/api/video/set-cookie` | 设置 B站 Cookie（解锁1080p） |
| `DELETE` | `/api/video/clear-cookie` | 清除 B站 Cookie |
| `POST` | `/api/summarize` | AI 视频总结（规划中，SSE 流式） |
| `GET` | `/docs` | Swagger API 文档 |

## 项目结构

```
├── 技术方案.md          ← 完整技术文档 + AI功能设计
├── build.py             ← 一键构建分发包脚本
├── backend/             ← FastAPI 后端
│   ├── app/
│   │   ├── main.py
│   │   ├── api/v1/video.py       ← 含 Cookie 管理 + 图片代理
│   │   ├── core/                  (config, manager, sse)
│   │   └── services/adapters/
│   │       ├── base.py           ← PlatformAdapter 抽象基类
│   │       ├── bilibili.py       ← B站（DASH合并 + Cookie支持）
│   │       ├── douyin.py         ← 抖音（公开API + yt-dlp回退）
│   │       └── generic.py        ← 通用（yt-dlp 1800+平台）
│   ├── test.py / test_douyin.py / test_generic.py
│   └── downloads/                ← 下载目录
└── frontend/            ← Vue 3 前端
    └── src/
        ├── App.vue       ← 根组件（状态管理中心）
        ├── api/video.js  ← API 封装（含 Cookie 管理）
        └── components/
            ├── UrlInput.vue      ← URL输入 + Cookie面板
            └── VideoResult.vue   ← 视频卡片 + 位置选择 + 进度
```

## 开发阶段

| Phase | 内容 | 状态 |
|-------|------|:---:|
| 0 | 项目脚手架 | ✅ |
| 1 | B站适配器 | ✅ |
| 2 | Web UI | ✅ |
| 3 | 下载进度 SSE | ✅ |
| 3.5 | 切换 yt-dlp 内置下载器 | ✅ |
| 4 | 抖音适配器 | ✅ |
| 4.5 | 下载体验优化（1080p + Cookie + 封面） | ✅ |
| 5 | 打包分发 | ✅ |
| 6 | 批量下载 | 🔲 |
| 7 | AI 视频解析（总结/导图/问答） | 🔲 |

详细设计、架构说明、AI功能方案、扩展指南 → 见 **[技术方案.md](./技术方案.md)**

## B站 1080p 下载

B站高清视频需登录后获取。配置方式：

1. 打开 bilibili.com 并登录 → **F12** → **Network** 标签
2. 刷新页面 → 点任意请求 → **Request Headers** → Cookie 行右键 **Copy value**
3. 粘贴到应用界面的 Cookie 面板 → 保存
4. 重新解析视频 → 画质列表即出现 1080p 选项

也支持浏览器插件（Get cookies.txt LOCALLY）导出的 Netscape 格式或手动输入 `SESSDATA=xxx` 格式。
