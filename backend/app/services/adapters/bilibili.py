"""
Bilibili 平台适配器

使用 yt-dlp 解析和下载 Bilibili 视频。
yt-dlp 内置 BiliBiliIE extractor，自动处理 B 站 API 的
鉴权、Referer 检查、wbi 签名等复杂逻辑。
下载使用 yt-dlp 内置下载器，自动处理 CDN 鉴权、音视频合并。
"""

import asyncio
import os
import re
from urllib.parse import urlparse

import yt_dlp

from app.core.config import settings
from app.services.adapters.base import PlatformAdapter, VideoInfo, ProgressCallback


class BilibiliAdapter(PlatformAdapter):
    """Bilibili 平台适配器"""

    # B 站视频 URL 特征
    BILIBILI_DOMAINS = {"bilibili.com", "www.bilibili.com", "m.bilibili.com"}
    BVID_PATTERN = re.compile(r"(BV[a-zA-Z0-9]+)")

    # yt-dlp 通用配置
    YDL_BASE_OPTS = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "http_headers": {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Referer": "https://www.bilibili.com/",
            "Origin": "https://www.bilibili.com",
        },
    }

    # ── 平台识别 ──

    def get_platform_name(self) -> str:
        return "Bilibili"

    def match(self, url: str) -> bool:
        """判断是否为 B 站链接"""
        try:
            host = urlparse(url).hostname or ""
            if any(domain in host for domain in self.BILIBILI_DOMAINS):
                return True
            if "b23.tv" in url:
                return True
        except Exception:
            pass
        return False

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

        return VideoInfo(
            title=raw.get("title", ""),
            url=url,
            platform=raw.get("extractor_key", "BiliBili"),
            formats=self._extract_formats(raw),
            cover_url=raw.get("thumbnail", ""),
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
        """使用 yt-dlp 内置下载器下载，自动处理 CDN 鉴权和音视频合并"""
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

        # 构建格式选择器：非自动选项时附加音频流合并
        if format_id and format_id != "bestvideo+bestaudio/best":
            fmt = f"{format_id}+bestaudio/best"
        else:
            fmt = "bestvideo+bestaudio/best"

        opts = {
            **self.YDL_BASE_OPTS,
            "format": fmt,
            "outtmpl": os.path.join(save_dir, "%(title)s.%(ext)s"),
            "merge_output_format": "mp4",
            "overwrites": True,
        }
        if settings.BILIBILI_COOKIE_FILE:
            opts["cookiefile"] = settings.BILIBILI_COOKIE_FILE
        if on_progress:
            opts["progress_hooks"] = [self._make_progress_hook(on_progress)]

        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True)

        # 查找下载完成的文件
        title = self._sanitize(info.get("title", "video"))
        ext = info.get("ext", "mp4")
        filepath = os.path.join(save_dir, f"{title}.{ext}")
        if not os.path.exists(filepath):
            # yt-dlp 可能使用了不同的扩展名或模板
            prepared = ydl.prepare_filename(info)
            if os.path.exists(prepared):
                filepath = prepared
        return filepath

    @staticmethod
    def _make_progress_hook(callback: ProgressCallback):
        """将 yt-dlp 的 progress_hooks 字典桥接到我们的回调格式"""
        def hook(d: dict):
            if d["status"] == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                callback(d["downloaded_bytes"], total, d.get("filename", ""))
        return hook

    #工具方法

    @staticmethod
    def _extract_formats(raw: dict) -> list[dict]:
        """从 yt-dlp 返回结果提取可用格式列表"""
        formats = raw.get("formats", []) or []
        seen = set()
        result = []

        for f in formats:
            vcodec = f.get("vcodec", "none")
            acodec = f.get("acodec", "none")

            # 跳过纯音频格式和无视频格式
            if vcodec == "none":
                continue

            if f.get("height", 0) is None or f.get("height", 0) <= 0:
                continue

            height = f.get("height", 0)
            ext = f.get("ext", "mp4")
            has_audio = acodec != "none"
            key = (height, ext, has_audio)

            # 同一分辨率+扩展名 只保留第一个
            if key in seen:
                continue
            seen.add(key)

            filesize = f.get("filesize") or f.get("filesize_approx") or 0
            filesize_mb = f" ({filesize / 1024 / 1024:.1f}MB)" if filesize else ""

            result.append({
                "format_id": f["format_id"],
                "label": f"{height}p {ext.upper()}{filesize_mb}",
                "filesize": filesize,
                "ext": ext,
                "has_audio": has_audio,
            })

        # 按分辨率降序
        result.sort(key=lambda x: int(x["label"].split("p")[0]), reverse=True)

        # 添加"最佳质量"合并格式
        if result:
            result.insert(0, {
                "format_id": "bestvideo+bestaudio/best",
                "label": "最佳质量（自动）",
                "filesize": 0,
                "ext": "mp4",
                "has_audio": True,
            })

        return result[:12]  # 最多 12 个选项
    
    @staticmethod
    def _sanitize(filename: str) -> str:
        """移除文件名中的非法字符"""
        return re.sub(r'[\\/*?:"<>|]', "_", filename)