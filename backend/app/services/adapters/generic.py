"""
通用平台适配器（yt-dlp 兜底）

作为最后一个适配器注册，match() 始终返回 True。
依赖 yt-dlp 内置的 1800+ extractor 支持所有主流平台:
YouTube, Twitter, Instagram, TikTok 等。
下载使用 yt-dlp 内置下载器，天然支持所有平台。
"""

import asyncio
import os
import re

import yt_dlp

from app.core.config import settings
from app.services.adapters.base import PlatformAdapter, VideoInfo, ProgressCallback


class GenericAdapter(PlatformAdapter):
    """通用适配器 — yt-dlp 兜底方案"""

    YDL_BASE_OPTS = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
    }

    # ── 平台识别 ──

    def get_platform_name(self) -> str:
        return "其他平台"

    def match(self, url: str) -> bool:
        return True

    # ── 解析 ──

    async def parse(self, url: str) -> VideoInfo:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, self._parse_sync, url)

    def _parse_sync(self, url: str) -> VideoInfo:
        opts = {**self.YDL_BASE_OPTS, "extract_flat": False}
        if settings.BILIBILI_COOKIE_FILE:
            opts["cookiefile"] = settings.BILIBILI_COOKIE_FILE

        with yt_dlp.YoutubeDL(opts) as ydl:
            raw = ydl.extract_info(url, download=False)

        formats = []
        for f in (raw.get("formats") or []):
            if f.get("vcodec", "none") == "none":
                continue
            h = f.get("height") or 0
            if h <= 0:
                continue
            formats.append({
                "format_id": f["format_id"],
                "label": f"{h}p",
                "filesize": f.get("filesize") or 0,
                "ext": f.get("ext", "mp4"),
            })

        if formats:
            formats.insert(0, {
                "format_id": "bestvideo+bestaudio/best",
                "label": "最佳质量（自动）",
                "filesize": 0,
                "ext": "mp4",
            })

        # 封面：优先 thumbnail 字段，为空时从 thumbnails 列表取第一张
        cover_url = raw.get("thumbnail", "")
        if not cover_url:
            thumbnails = raw.get("thumbnails") or []
            if thumbnails and isinstance(thumbnails[0], dict):
                cover_url = thumbnails[0].get("url", "")

        return VideoInfo(
            title=raw.get("title", ""),
            url=url,
            platform=raw.get("extractor_key", "Generic"),
            formats=formats,
            cover_url=cover_url,
            duration=raw.get("duration", 0) or 0,
        )

    # ── 下载（yt-dlp 内置下载器）──

    async def download(
        self,
        url: str,
        save_dir: str,
        format_id: str = None,
        on_progress: ProgressCallback = None,
    ) -> str:
        """使用 yt-dlp 内置下载器下载，自动处理所有平台"""
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(
            None, self._download_sync, url, save_dir, format_id, on_progress
        )

    def _download_sync(
        self,
        url: str,
        save_dir: str,
        format_id: str = None,
        on_progress: ProgressCallback = None,
    ) -> str:
        os.makedirs(save_dir, exist_ok=True)

        opts = {
            **self.YDL_BASE_OPTS,
            "format": format_id or "bestvideo+bestaudio/best",
            "outtmpl": os.path.join(save_dir, "%(title)s.%(ext)s"),
            "merge_output_format": "mp4",
            "overwrites": True,  # 允许重复下载同一视频，覆盖旧文件
        }
        if settings.BILIBILI_COOKIE_FILE:
            opts["cookiefile"] = settings.BILIBILI_COOKIE_FILE
        if on_progress:
            opts["progress_hooks"] = [self._make_progress_hook(on_progress)]

        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True)

        title = self._sanitize(info.get("title", "video"))
        ext = info.get("ext", "mp4")
        filepath = os.path.join(save_dir, f"{title}.{ext}")
        if not os.path.exists(filepath):
            prepared = ydl.prepare_filename(info)
            if os.path.exists(prepared):
                filepath = prepared
        return filepath

    @staticmethod
    def _make_progress_hook(callback: ProgressCallback):
        def hook(d: dict):
            if d["status"] == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                callback(d["downloaded_bytes"], total, d.get("filename", ""))
        return hook

    @staticmethod
    def _sanitize(filename: str) -> str:
        return re.sub(r'[\\/*?:"<>|]', "_", filename)
        