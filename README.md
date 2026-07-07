# 视频下载器 (Video Downloader)

一个重构的练手小项目，让0基础用户能够更方便使用
项目为面向普通用户的桌面级多平台视频下载工具。支持 **Bilibili**、**抖音**、**YouTube** 等 1800+ 平台。

## 项目亮点

- **零安装体验**：用户解压即用，无需安装 Python、Node.js
- **Web 界面**：双击 `启动.bat` → 浏览器自动打开 → 粘贴链接即可下载
- **插件化架构**：`PlatformAdapter` 模式，新增平台无需修改核心代码
- **高性能**：FastAPI + Uvicorn 异步后端，SSE 实时进度
- **多平台**：B站专用适配器（支持 1080p Cookie 登录）+ 抖音专用适配器（公开API + yt-dlp 回退）+ 通用 yt-dlp 兜底
- **AI 视频解析**：字幕提取 + 流式总结/思维导图/AI问答，支持 DeepSeek / 通义千问 / OpenAI / Ollama 等多模型

## 技术栈

| 层 | 技术 |
|----|------|
| 前端 | Vue 3 + Vite + Tailwind CSS + Axios |
| 后端 | FastAPI + Uvicorn + Pydantic + httpx |
| 核心 | yt-dlp（视频解析与下载）+ ffmpeg（合并） |
| AI | OpenAI SDK → DeepSeek / 通义千问 / OpenAI / Ollama（多模型可切换） |

> 前端未引入 Pinia/Vue Router：组件较少，通过 `App.vue` 中的 `ref()` 集中管理状态。

## 快速开始

```bash
# 后端（终端1）
cd backend
uv pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8080 --reload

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
| `POST` | `/api/summarize` | AI 视频总结（SSE 流式） |
| `POST` | `/api/summarize/chat` | AI 视频问答（SSE 流式） |
| `GET` | `/api/summarize/config-status` | 查看模型配置状态 |
| `POST` | `/api/summarize/set-config` | 设置模型配置（预设 + API Key） |
| `DELETE` | `/api/summarize/clear-config` | 清除模型配置 |
| `GET` | `/docs` | Swagger API 文档 |

## 项目结构

```
├── 技术方案.md          ← 完整技术文档
├── build.py             ← 一键构建分发包脚本
├── backend/             ← FastAPI 后端
│   ├── app/
│   │   ├── main.py
│   │   ├── api/v1/
│   │   │   ├── video.py            ← 视频解析/下载 + Cookie + 图片代理
│   │   │   └── summarize.py        ← AI 解析：总结/问答 + 模型配置管理
│   │   ├── core/                    (config, manager, sse)
│   │   └── services/
│   │       ├── adapters/
│   │       │   ├── base.py         ← PlatformAdapter 抽象基类
│   │       │   ├── bilibili.py     ← B站（DASH合并 + Cookie支持）
│   │       │   ├── douyin.py       ← 抖音（公开API + yt-dlp回退）
│   │       │   └── generic.py      ← 通用（yt-dlp 1800+平台）
│   │       └── summarizer.py       ← 字幕提取 + AI总结器（多模型）
│   ├── test.py / test_douyin.py / test_generic.py
│   └── downloads/                  ← 下载目录
└── frontend/            ← Vue 3 前端
    └── src/
        ├── App.vue                  ← 根组件（状态管理中心）
        ├── api/
        │   ├── video.js             ← 视频 API + Cookie 管理
        │   └── summarize.js         ← AI API + SSE 流式解析
        └── components/
            ├── UrlInput.vue         ← URL输入 + Cookie面板 + AI模型配置
            ├── VideoResult.vue      ← 视频卡片 + 画质选择 + 下载进度 + AI入口
            └── VideoSummary.vue     ← AI解析面板（总结/字幕/导图）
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
| 7 | AI 视频解析（总结/导图/问答） | ✅ |

详细设计、架构说明、扩展指南 → 见 **[技术方案.md](./技术方案.md)**

## B站 1080p 下载

B站高清视频需登录后获取。配置方式：

1. 打开 bilibili.com 并登录 → **F12** → **Network** 标签
2. 刷新页面 → 点任意请求 → **Request Headers** → Cookie 行右键 **Copy value**
3. 粘贴到应用界面的 Cookie 面板 → 保存
4. 重新解析视频 → 画质列表即出现 1080p 选项

## AI 视频解析

支持对视频内容进行 AI 总结、生成思维导图和问答。

**配置**（与 Cookie 同级面板）：
1. 点击 **「设置AI模型」** → 展开面板
2. 选择模型服务：DeepSeek / 通义千问 / OpenAI / Ollama / 自定义
3. 填入 API Key → 保存

**使用**：解析视频后 → 点击 **「AI 视频解析」** → 查看总结/字幕/思维导图。

API Key 保存在本地 `summarize_config.json`，支持任何兼容 OpenAI SDK 格式的 API 服务。
