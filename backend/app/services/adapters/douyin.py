"""
抖音平台适配器

优先使用抖音公开 API 直接请求（无水印，无需 Cookie），
当网络环境无法直连抖音服务器时（如 SSL 阻断），自动回退到 yt-dlp。
"""

import asyncio
import base64
import hashlib
import json
import logging
import os
import re
import time
from typing import Optional
from urllib.parse import urlparse, parse_qs

import httpx
import yt_dlp

from app.core.config import settings
from app.services.adapters.base import PlatformAdapter, VideoInfo, ProgressCallback

logger = logging.getLogger("douyin")

# ── 常量 ──

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/json,*/*",
    "Accept-Language": "en-US,en;q=0.9",
    "Connection": "keep-alive",
    "Referer": "https://www.douyin.com/",
}

MOBILE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) "
        "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 "
        "Mobile/15E148 Safari/604.1"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Referer": "https://www.douyin.com/",
}

DOUYIN_DOMAINS = {
    "douyin.com", "www.douyin.com", "m.douyin.com",
    "v.douyin.com", "iesdouyin.com",
}

_URL_PATTERN = re.compile(r"https?://[^\s]+", re.IGNORECASE)

API_URL = "https://www.iesdouyin.com/web/api/v2/aweme/iteminfo/"


class DouyinAdapter(PlatformAdapter):
    """抖音平台适配器 — 优先公开 API，网络不通时回退到 yt-dlp"""

    # yt-dlp 回退配置
    YDL_FALLBACK_OPTS = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "http_headers": {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
            "Referer": "https://www.douyin.com/",
        },
    }

    def __init__(self):
        self._client: Optional[httpx.Client] = None
        self._max_retries = 3
        self._timeout = httpx.Timeout(10.0, read=30.0)

    def _get_client(self) -> httpx.Client:
        """延迟创建 client，避免跨线程问题"""
        if self._client is None:
            self._client = httpx.Client(
                headers=DEFAULT_HEADERS,
                follow_redirects=True,
                timeout=self._timeout,
            )
        return self._client

    # ── 平台识别 ──

    def get_platform_name(self) -> str:
        return "Douyin"

    def match(self, url: str) -> bool:
        try:
            host = urlparse(url).hostname or ""
            return any(domain in host for domain in DOUYIN_DOMAINS)
        except Exception:
            return False

    # ── 解析 ──

    async def parse(self, url: str) -> VideoInfo:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, self._parse_sync, url)

    def _parse_sync(self, url: str) -> VideoInfo:
        """解析视频信息：优先公开 API，网络不通时回退到 yt-dlp"""
        try:
            return self._parse_via_direct_api(url)
        except (httpx.ConnectError, httpx.ReadError, httpx.RemoteProtocolError) as e:
            logger.warning("直连抖音失败(%s)，回退到 yt-dlp", e)
        except ValueError:
            # 业务逻辑错误（如无效URL）不重试，直接抛出
            raise

        try:
            return self._parse_via_yt_dlp(url)
        except Exception as e:
            raise ValueError(f"抖音解析失败（直连和yt-dlp均不可用）: {e}")

    def _parse_via_direct_api(self, url: str) -> VideoInfo:
        """通过公开 API 直接解析（无水印，最优方案）"""
        share_url = self._extract_url(url)
        resolved_url = self._resolve_redirect(share_url)
        video_id = self._extract_video_id(resolved_url)
        item_info = self._fetch_item_info(video_id, resolved_url)

        title = item_info.get("desc") or f"抖音视频_{video_id}"
        author = item_info.get("author", {})
        video_data = item_info.get("video", {})
        cover_urls = video_data.get("cover", {}).get("url_list", [])
        duration_ms = video_data.get("duration", 0)
        duration_sec = int(duration_ms // 1000) if duration_ms > 1000 else int(duration_ms)

        # 无水印播放地址
        play_urls = video_data.get("play_addr", {}).get("url_list", [])
        direct_url = ""
        if play_urls:
            direct_url = play_urls[0].replace("playwm", "play")

        height = video_data.get("height", 0)
        width = video_data.get("width", 0)
        label = f"无水印 MP4 ({height}p)" if height else "无水印 MP4"
        resolution = f"{width}x{height}" if width and height else ""

        formats = [{
            "format_id": "douyin_nowm",
            "label": label,
            "filesize": 0,
            "ext": "mp4",
            "has_audio": True,
            "resolution": resolution,
            "height": height,
        }] if direct_url else []

        return VideoInfo(
            title=title,
            url=url,
            platform="Douyin",
            formats=formats,
            cover_url=cover_urls[0] if cover_urls else "",
            duration=duration_sec,
        )

    def _parse_via_yt_dlp(self, url: str) -> VideoInfo:
        """通过 yt-dlp 解析（网络不通时的回退方案）"""
        with yt_dlp.YoutubeDL(self.YDL_FALLBACK_OPTS) as ydl:
            raw = ydl.extract_info(url, download=False)

        formats = []
        seen = set()
        for f in (raw.get("formats") or []):
            height = f.get("height") or 0
            if height <= 0:
                continue
            label = f.get("format_note") or f"{height}p"
            key = (height, f.get("ext", ""))
            if key in seen:
                continue
            seen.add(key)
            formats.append({
                "format_id": f["format_id"],
                "label": label,
                "filesize": f.get("filesize") or 0,
                "ext": f.get("ext", "mp4"),
                "has_audio": f.get("acodec", "none") != "none",
            })

        if formats:
            formats.insert(0, {
                "format_id": "bestvideo+bestaudio/best",
                "label": "最佳质量（自动）",
                "filesize": 0,
                "ext": "mp4",
                "has_audio": True,
            })

        cover_url = raw.get("thumbnail", "")
        if not cover_url:
            thumbnails = raw.get("thumbnails") or []
            if thumbnails and isinstance(thumbnails[0], dict):
                cover_url = thumbnails[0].get("url", "")

        return VideoInfo(
            title=raw.get("title", ""),
            url=url,
            platform="Douyin",
            formats=formats[:12],
            cover_url=cover_url,
            duration=raw.get("duration", 0) or 0,
        )

    # ── 下载 ──

    async def download(
        self,
        url: str,
        save_dir: str,
        format_id: str = None,
        on_progress: ProgressCallback = None,
    ) -> str:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(
            None, self._download_sync, url, save_dir, on_progress
        )

    def _download_sync(
        self,
        url: str,
        save_dir: str,
        on_progress: ProgressCallback = None,
    ) -> str:
        """下载视频：优先直链下载，网络不通时回退到 yt-dlp"""
        try:
            return self._download_via_direct(url, save_dir, on_progress)
        except (httpx.ConnectError, httpx.ReadError, httpx.RemoteProtocolError) as e:
            logger.warning("直连下载失败(%s)，回退到 yt-dlp", e)
        except ValueError:
            raise

        try:
            return self._download_via_yt_dlp(url, save_dir, on_progress)
        except Exception as e:
            raise ValueError(f"抖音下载失败（直连和yt-dlp均不可用）: {e}")

    def _download_via_direct(
        self,
        url: str,
        save_dir: str,
        on_progress: ProgressCallback = None,
    ) -> str:
        os.makedirs(save_dir, exist_ok=True)

        # 解析获取无水印地址
        share_url = self._extract_url(url)
        resolved_url = self._resolve_redirect(share_url)
        video_id = self._extract_video_id(resolved_url)
        item_info = self._fetch_item_info(video_id, resolved_url)

        video_data = item_info.get("video", {})
        play_urls = video_data.get("play_addr", {}).get("url_list", [])
        if not play_urls:
            raise ValueError("未找到视频播放地址")
        media_url = play_urls[0].replace("playwm", "play")

        title = item_info.get("desc") or f"douyin_{video_id}"
        safe_title = re.sub(r'[\\/*?:"<>|\n\r\t#@]', "_", title).strip("_. ")[:60]
        safe_title = re.sub(r'_+', '_', safe_title)
        if not safe_title:
            safe_title = f"douyin_{video_id}"
        filepath = os.path.join(save_dir, f"{safe_title}.mp4")

        self._download_file(media_url, filepath, on_progress)
        return filepath

    # ── 核心逻辑：短链接 → 重定向 → video_id → API ──

    def _extract_url(self, text: str) -> str:
        """从用户输入中提取 URL"""
        match = _URL_PATTERN.search(text)
        if not match:
            raise ValueError("未找到有效的抖音链接")
        candidate = match.group(0).strip().strip('"').strip("'")
        return candidate.rstrip(").,;!?")

    def _resolve_redirect(self, share_url: str) -> str:
        """解析短链接重定向（如 v.douyin.com/xxx → 完整 URL）"""
        client = self._get_client()
        for attempt in range(self._max_retries):
            try:
                resp = client.get(share_url, headers=DEFAULT_HEADERS)
                resp.raise_for_status()
                return str(resp.url)
            except httpx.HTTPError as e:
                if attempt == self._max_retries - 1:
                    raise ValueError(f"链接解析失败: {e}")
                time.sleep(1 * (2 ** attempt))
        raise ValueError("链接解析失败")

    def _extract_video_id(self, url: str) -> str:
        """从 URL 中多策略提取视频 ID"""
        parsed = urlparse(url)
        query = parse_qs(parsed.query)

        # 策略1：查询参数中的 ID
        for key in ("modal_id", "item_ids", "group_id", "aweme_id"):
            values = query.get(key)
            if values:
                match = re.search(r"(\d{8,24})", values[0])
                if match:
                    return match.group(1)

        # 策略2：路径中的 ID
        for pattern in (r"/video/(\d{8,24})", r"/note/(\d{8,24})", r"/(\d{8,24})(?:/|$)"):
            match = re.search(pattern, parsed.path)
            if match:
                return match.group(1)

        # 策略3：兜底正则
        fallback = re.search(r"(\d{15,24})", url)
        if fallback:
            return fallback.group(1)

        raise ValueError("无法从链接中提取视频ID")

    def _fetch_item_info(self, video_id: str, resolved_url: str) -> dict:
        """获取视频元数据，优先公开 API，失败则解析分享页"""
        try:
            return self._fetch_via_api(video_id)
        except Exception as e:
            logger.warning("公开API获取失败(%s)，尝试分享页解析", e)
            return self._fetch_via_share_page(video_id, resolved_url)

    def _fetch_via_api(self, video_id: str) -> dict:
        """通过 iesdouyin.com 公开 API 获取视频信息"""
        client = self._get_client()
        params = {"item_ids": video_id}
        for attempt in range(self._max_retries):
            try:
                resp = client.get(API_URL, params=params)
                resp.raise_for_status()
                data = resp.json()
                items = data.get("item_list") or []
                if items:
                    return items[0]
                raise ValueError("API 返回空数据")
            except Exception as e:
                if attempt == self._max_retries - 1:
                    raise
                time.sleep(1 * (2 ** attempt))
        raise ValueError("API 请求失败")

    def _fetch_via_share_page(self, video_id: str, resolved_url: str) -> dict:
        """从分享页面 HTML 中解析视频信息（API 不可用时的回退方案）"""
        client = self._get_client()
        parsed = urlparse(resolved_url)
        if "iesdouyin.com" in (parsed.netloc or ""):
            share_url = resolved_url
        else:
            share_url = f"https://www.iesdouyin.com/share/video/{video_id}/"

        resp = client.get(share_url, headers=MOBILE_HEADERS)
        resp.raise_for_status()
        html = resp.text or ""

        # WAF 反爬验证
        if "Please wait..." in html and "wci=" in html and "cs=" in html:
            html = self._solve_waf_and_retry(html, share_url)

        router_data = self._extract_router_data(html)
        if not router_data:
            raise ValueError("无法从分享页提取数据")

        loader_data = router_data.get("loaderData", {})
        for node in loader_data.values():
            if not isinstance(node, dict):
                continue
            video_info_res = node.get("videoInfoRes", {})
            if not isinstance(video_info_res, dict):
                continue
            item_list = video_info_res.get("item_list", [])
            if item_list and isinstance(item_list[0], dict):
                return item_list[0]

        raise ValueError("分享页中未找到视频信息")

    def _solve_waf_and_retry(self, html: str, page_url: str) -> str:
        """解决抖音 WAF 反爬验证（PoW 挑战暴力破解）"""
        client = self._get_client()
        match = re.search(r'wci="([^"]+)"\s*,\s*cs="([^"]+)"', html)
        if not match:
            return html

        cookie_name, challenge_blob = match.groups()
        try:
            decoded = _decode_b64(challenge_blob).decode("utf-8")
            challenge_data = json.loads(decoded)
            prefix = _decode_b64(challenge_data["v"]["a"])
            expected = _decode_b64(challenge_data["v"]["c"]).hex()
        except (KeyError, ValueError):
            return html

        for candidate in range(1_000_001):
            digest = hashlib.sha256(prefix + str(candidate).encode()).hexdigest()
            if digest == expected:
                challenge_data["d"] = base64.b64encode(
                    str(candidate).encode()
                ).decode()
                cookie_val = base64.b64encode(
                    json.dumps(challenge_data, separators=(",", ":")).encode()
                ).decode()
                domain = urlparse(page_url).hostname or "www.iesdouyin.com"
                client.cookies.set(cookie_name, cookie_val, domain=domain, path="/")
                resp = client.get(page_url, headers=MOBILE_HEADERS)
                return resp.text or ""

        return html

    @staticmethod
    def _extract_router_data(html: str) -> dict:
        """从 HTML 中手工提取 window._ROUTER_DATA JSON 对象"""
        marker = "window._ROUTER_DATA = "
        start = html.find(marker)
        if start < 0:
            return {}

        idx = start + len(marker)
        while idx < len(html) and html[idx].isspace():
            idx += 1
        if idx >= len(html) or html[idx] != "{":
            return {}

        depth = 0
        in_str = False
        escaped = False
        for cursor in range(idx, len(html)):
            ch = html[cursor]
            if in_str:
                if escaped:
                    escaped = False
                elif ch == "\\":
                    escaped = True
                elif ch == '"':
                    in_str = False
                continue
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(html[idx: cursor + 1])
                    except ValueError:
                        return {}
        return {}

    def _download_file(
        self,
        url: str,
        filepath: str,
        on_progress: ProgressCallback = None,
        chunk_size: int = 64 * 1024,
    ):
        """流式下载文件，支持进度回调"""
        client = self._get_client()
        for attempt in range(self._max_retries):
            try:
                resp = client.send(
                    client.build_request("GET", url),
                    stream=True,
                )
                resp.raise_for_status()

                total = int(resp.headers.get("content-length", 0))
                downloaded = 0

                temp_path = filepath + ".part"
                with open(temp_path, "wb") as f:
                    for chunk in resp.iter_bytes(chunk_size=chunk_size):
                        if chunk:
                            f.write(chunk)
                            downloaded += len(chunk)
                            if on_progress and total > 0:
                                on_progress(downloaded, total, os.path.basename(filepath))

                os.replace(temp_path, filepath)

                # 确保最后一次进度回调
                if on_progress:
                    on_progress(downloaded, downloaded, os.path.basename(filepath))
                return
            except Exception as e:
                if attempt == self._max_retries - 1:
                    raise ValueError(f"文件下载失败: {e}")
                time.sleep(1 * (2 ** attempt))

    def _download_via_yt_dlp(
        self,
        url: str,
        save_dir: str,
        on_progress: ProgressCallback = None,
    ) -> str:
        """通过 yt-dlp 下载（网络不通时的回退方案）"""
        os.makedirs(save_dir, exist_ok=True)

        opts = {
            **self.YDL_FALLBACK_OPTS,
            "format": "bestvideo+bestaudio/best",
            "outtmpl": os.path.join(save_dir, "%(title)s.%(ext)s"),
            "merge_output_format": "mp4",
            "overwrites": True,
        }
        if on_progress:
            opts["progress_hooks"] = [self._make_yt_dlp_progress_hook(on_progress)]

        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True)

        title = re.sub(r'[\\/*?:"<>|]', "_", info.get("title", "douyin_video"))
        filepath = os.path.join(save_dir, f"{title}.mp4")
        if not os.path.exists(filepath):
            prepared = ydl.prepare_filename(info)
            if os.path.exists(prepared):
                filepath = prepared
        return filepath

    @staticmethod
    def _make_yt_dlp_progress_hook(callback: ProgressCallback):
        def hook(d: dict):
            if d["status"] == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                callback(d["downloaded_bytes"], total, d.get("filename", ""))
        return hook


# ── 模块级工具函数 ──

def _decode_b64(value: str) -> bytes:
    """URL-safe Base64 解码"""
    normalized = value.replace("-", "+").replace("_", "/")
    normalized += "=" * (-len(normalized) % 4)
    return base64.b64decode(normalized)
