# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

A standalone desktop video downloading tool with a **web-based UI**. Users download a zip, extract it, double-click `启动.bat`, and a browser automatically opens at `http://localhost:8080` — no installation of Python, Node.js, or any runtime required.

Distribution is via **embedded Python runtime**: the project folder contains a portable Python interpreter and all dependencies, so the user's system needs nothing pre-installed.

### Phase 1 Priority: Bilibili Video Downloading

The first platform to support is **Bilibili (bilibili.com)**. Features to implement:

- Parse Bilibili video URLs (BV/AV format) and extract video metadata
- Download videos in available quality/resolution options (via yt-dlp)
- Download audio-only mode
- Display video info (title, cover, duration, available formats) in the web UI
- Support batch downloading from a list of URLs
- Progress feedback via SSE (Server-Sent Events) streaming

### Tech Stack

| Layer | Technology | Notes |
|-------|-----------|-------|
| **Frontend** | Vue 3 + Vite | Built to static files, served by FastAPI |
| **Backend** | FastAPI + Uvicorn | RESTful API, async thread pool for downloads |
| **Core Engine** | yt-dlp | Video URL parsing and downloading |
| **AI Engine** | DeepSeek API | Optional: video summarization, metadata enhancement |
| **Video Merge** | ffmpeg | Bundled in the distribution |
| **Runtime** | Embedded Python | Portable, no system install needed |

### Architecture

```
Frontend (Vue 3 SPA)  ←HTTP→  Backend (FastAPI RESTful API)
  static files                   ├── /api/parse     — parse video URL, return metadata
  served by FastAPI              ├── /api/download   — start download, SSE progress
                                 ├── /api/batch      — batch download management
                                 └── /api/summarize  — AI summary (DeepSeek, optional)
```

### Distribution Package Structure

```
bilibili-downloader/
├── python/              ← Embedded Python runtime (~8MB)
├── libs/                ← All pip dependencies (FastAPI, yt-dlp, etc.)
├── ffmpeg/
│   └── ffmpeg.exe       ← ffmpeg binary (~80MB)
├── src/                 ← Backend source code
│   ├── main.py          ← FastAPI app entry, serves static + API
│   ├── bilibili.py      ← Bilibili-specific API logic
│   ├── downloader.py    ← Download orchestration (yt-dlp wrapper)
│   └── sse.py           ← SSE streaming helpers
├── static/              ← Vue frontend build output
│   ├── index.html
│   ├── assets/
│   └── ...
├── 启动.bat             ← Double-click to start: launches uvicorn + opens browser
└── 配置.json            ← Optional config (port, download path, DeepSeek API key)
```

User experience:
1. Download zip → Extract anywhere → Double-click `启动.bat`
2. Browser automatically opens `http://localhost:8080`
3. Paste Bilibili URL → See video info → Click download → Watch progress → Get file

## MCP Servers

Three MCP servers are configured in `.mcp.json`:

- **firecrawl** — Web scraping and crawling, requires `FIRECRAWL_API_KEY`
- **context7** — Remote documentation lookup at `mcp.context7.com`, requires `CONTEXT7_API_KEY`
- **chrome-devtools** — Browser DevTools automation for E2E testing and web interaction

API keys in `.mcp.json` should be moved to environment variables or `.claude/settings.local.json` before committing to a public repository.

## Development

When adding code:

- Reference `../free-video-downloader` for FastAPI patterns, yt-dlp usage, and API design
- Use the MCP tools (especially firecrawl for scraping Bilibili API docs and chrome-devtools for analyzing page structure) during development
- Frontend: develop with `npm run dev`, then `npm run build` → output to `static/`
- Backend: develop with standard `uvicorn main:app --reload`, then bundle for distribution
- Keep dependencies minimal — only add packages that are strictly necessary
