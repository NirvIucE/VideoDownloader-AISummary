"""视频下载 API 路由

提供视频解析和下载的 RESTful 接口。
使用 APIRouter 实现路由模块化，在 main.py 中通过 include_router 挂载。
下载使用 yt-dlp 内置下载器，自动处理 CDN 鉴权和音视频合并。
"""

import asyncio
import os
from urllib.parse import urlparse

import httpx
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse, Response

from app.core.config import settings
from app.core.manager import platform_manager
from app.core.sse import progress_event, processing_event, done_event, error_event
from app.schemas.video import (
    ParseRequest,
    DownloadRequest,
    VideoInfoResponse,
    FormatInfo,
)

router = APIRouter(prefix="/api/video", tags=["视频下载"])


@router.post("/parse", response_model=VideoInfoResponse)
async def parse_video(req: ParseRequest):
    """解析视频信息"""
    try:
        info = await platform_manager.parse(req.url)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"解析失败: {str(e)[:200]}")
    formats = [
        FormatInfo(
            format_id=f.get("format_id", ""),
            label=f.get("label", ""),
            filesize=f.get("filesize", 0),
            ext=f.get("ext", "mp4"),
        )
        for f in info.formats
    ]
    return VideoInfoResponse(
        title=info.title,
        url=info.url,
        platform=info.platform,
        formats=formats,
        cover_url=info.cover_url,
        duration=int(info.duration),  # yt-dlp 返回 float，转为 int
    )


@router.post("/download")
async def download_video(req: DownloadRequest):
    """下载视频（SSE 流式进度推送）"""
    async def event_generator():
        try:
            yield processing_event("正在下载...")

            progress_queue: asyncio.Queue = asyncio.Queue()

            def sync_callback(downloaded: int, total: int, filename: str):
                progress_queue.put_nowait(("progress", downloaded, total, filename))

            save_dir = settings.DOWNLOAD_DIR
            download_task = asyncio.create_task(
                platform_manager.download(
                    url=req.url,
                    save_dir=save_dir,
                    format_id=req.format_id or None,
                    on_progress=sync_callback,
                )
            )

            while not download_task.done() or not progress_queue.empty():
                try:
                    _, downloaded, total, filename = await asyncio.wait_for(
                        progress_queue.get(), timeout=0.1
                    )
                    percent = round(downloaded / total * 100, 1) if total > 0 else 0
                    yield progress_event(percent, speed="", filename=filename)
                except asyncio.TimeoutError:
                    continue

            filepath = await download_task
            file_size = os.path.getsize(filepath)
            yield done_event(os.path.basename(filepath), file_size)

        except ValueError as e:
            yield error_event(str(e))
        except Exception as e:
            yield error_event(f"下载失败: {str(e)}")

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/platforms")
async def list_platforms():
    """返回所有支持的平台列表"""
    return {"platforms": platform_manager.supported_platforms}


@router.get("/proxy-image")
async def proxy_image(url: str = Query(..., description="目标图片 URL")):
    """代理获取图片，绕过浏览器对 B站等平台的 ORB 跨域限制

    浏览器 ORB (Origin Read Blocking) 会阻止跨域图片加载。
    通过后端代理请求，图片从同源 /api/video/proxy-image 返回，不受限制。
    
    使用 run_in_executor 避免 Windows asyncio 事件环上的 h11 状态问题。
    """
    # 安全校验：仅允许 http/https 协议
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise HTTPException(status_code=400, detail="仅支持 http/https 图片链接")

    loop = asyncio.get_running_loop()
    try:
        content, content_type = await loop.run_in_executor(None, _fetch_image, url)
        return Response(content=content, media_type=content_type)
    except ValueError as e:
        raise HTTPException(status_code=502, detail=str(e))


def _fetch_image(url: str) -> tuple[bytes, str]:
    """同步获取图片（在 run_in_executor 的线程中运行）"""
    try:
        resp = httpx.get(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            },
            follow_redirects=True,
            timeout=15,
        )
        resp.raise_for_status()
        content_type = resp.headers.get("content-type", "image/jpeg")
        return resp.content, content_type
    except httpx.HTTPError as e:
        raise ValueError(f"图片获取失败: {str(e)[:200]}")


# ── B站 Cookie 管理 ──


@router.get("/cookie-status")
async def cookie_status():
    """检查 B站 Cookie 是否已配置，返回状态和摘要信息"""
    cookie_file = settings.BILIBILI_COOKIE_FILE
    exists = os.path.exists(cookie_file)
    summary = ""
    if exists:
        try:
            with open(cookie_file, "r", encoding="utf-8") as f:
                text = f.read()
            # 提取 SESSDATA 字段用于展示
            for line in text.splitlines():
                if line.strip() and not line.startswith("#"):
                    parts = line.split("\t")
                    if len(parts) >= 6 and parts[5] == "SESSDATA":
                        val = parts[6] if len(parts) >= 7 else ""
                        summary = val[:4] + "****" if len(val) > 4 else "****"
                        break
        except Exception:
            pass
    return {
        "cookie_configured": exists,
        "summary": summary,
        "file_path": cookie_file,
    }


@router.post("/set-cookie")
async def set_cookie(data: dict):
    """接收用户粘贴的 Cookie 文本，写入 Netscape 格式文件

    支持三种输入格式，自动检测：
    1. Netscape 格式（tab 分隔，多行）— 浏览器插件导出
    2. Cookie Header 格式（分号分隔）— F12 Network 面板复制
    3. 换行 key=value 格式 — F12 Application 面板手动复制
    """
    cookie_text = (data.get("cookie") or "").strip()
    if not cookie_text:
        raise HTTPException(status_code=400, detail="Cookie 内容不能为空")

    cookie_file = settings.BILIBILI_COOKIE_FILE

    # ── 格式检测 ──
    if "\t" in cookie_text:
        # 格式1: Netscape（tab 分隔），直接写入
        with open(cookie_file, "w", encoding="utf-8") as f:
            f.write("# Netscape HTTP Cookie File\n")
            for line in cookie_text.splitlines():
                line = line.strip()
                if line and not line.startswith("#"):
                    f.write(line + "\n")
        return {"success": True, "message": "Cookie 已保存 (Netscape 格式)"}

    # 格式2/3: 可能是分号分隔（Cookie Header）或换行分隔（key=value）
    # 先判断分隔符：无换行且有分号 → 分号分隔
    is_semicolon = ";" in cookie_text and "\n" not in cookie_text

    if is_semicolon:
        pairs = [p.strip() for p in cookie_text.split(";") if p.strip()]
    else:
        pairs = [l.strip() for l in cookie_text.splitlines() if l.strip()]

    if not pairs:
        raise HTTPException(status_code=400, detail="Cookie 内容格式无效")

    try:
        with open(cookie_file, "w", encoding="utf-8") as f:
            f.write("# Netscape HTTP Cookie File\n")
            for pair in pairs:
                if "=" not in pair:
                    continue
                key, _, val = pair.partition("=")
                key = key.strip()
                val = val.strip()
                if key and val:
                    f.write(
                        f".bilibili.com\tTRUE\t/\tTRUE\t0\t{key}\t{val}\n"
                    )
        return {"success": True, "message": "Cookie 已保存"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Cookie 写入失败: {str(e)}")


@router.delete("/clear-cookie")
async def clear_cookie():
    """清除 B站 Cookie 文件"""
    cookie_file = settings.BILIBILI_COOKIE_FILE
    if os.path.exists(cookie_file):
        try:
            os.remove(cookie_file)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Cookie 清除失败: {str(e)}")
    return {"success": True, "message": "Cookie 已清除"}