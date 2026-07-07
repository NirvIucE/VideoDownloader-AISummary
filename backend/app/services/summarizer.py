"""
AI 视频解析服务

包含两个核心类：
  - SubtitleExtractor: 字幕提取（B站专属API + yt-dlp通用方案）
  - VideoSummarizer:  DeepSeek AI 总结器（流式输出、思维导图、问答）
"""

import re
import json
from typing import Generator

import httpx
import yt_dlp
from openai import OpenAI

from app.core.config import settings

# ── 通用请求头 ──

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Referer": "https://www.bilibili.com/",
    "Origin": "https://www.bilibili.com",
}


# ============================================================
#  字幕提取器
# ============================================================

class SubtitleExtractor:
    """从各平台提取视频字幕"""

    def __init__(self):
        self._ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "skip_download": True,
            "writesubtitles": True,
            "writeautomaticsub": True,
            "subtitleslangs": ["zh-Hans", "zh-CN", "zh", "en"],
            "outtmpl": "-",  # 不写入文件
        }

    def extract(self, url: str, language: str = "zh-CN") -> dict:
        """提取字幕，返回 {has_subtitle, language, subtitle_type, segments, full_text}"""
        try:
            # B站专属
            if "bilibili" in url:
                return self._extract_bilibili(url)
            # 通用 yt-dlp
            return self._extract_generic(url, language)
        except Exception:
            return {
                "has_subtitle": False,
                "language": language,
                "subtitle_type": "none",
                "segments": [],
                "full_text": "",
            }

    # ── B站字幕提取 ──

    def _extract_bilibili(self, url: str) -> dict:
        """通过 B站 API 获取字幕"""
        bvid = self._extract_bvid(url)
        if not bvid:
            return {"has_subtitle": False, "language": "zh-CN",
                    "subtitle_type": "none", "segments": [], "full_text": ""}

        with httpx.Client(timeout=15, follow_redirects=True) as client:
            # 先通过 video_info API 获取 cid
            info_resp = client.get(
                "https://api.bilibili.com/x/web-interface/view",
                params={"bvid": bvid},
                headers=DEFAULT_HEADERS,
            )
            if info_resp.status_code != 200:
                return self._fallback()
            info = info_resp.json()
            if info.get("code") != 0:
                return self._fallback()

            cid = info["data"]["cid"]

            # 字幕列表
            sub_resp = client.get(
                "https://api.bilibili.com/x/player/v2",
                params={"bvid": bvid, "cid": cid},
                headers=DEFAULT_HEADERS,
            )
            if sub_resp.status_code != 200:
                return self._fallback()
            sub_data = sub_resp.json()
            subtitle_info = sub_data.get("data", {}).get("subtitle", {})
            subtitles = subtitle_info.get("subtitles", [])

            if not subtitles:
                return self._fallback()

            # 优先中文人工字幕
            zh_subs = [s for s in subtitles if "zh" in s.get("lan", "").lower()]
            target = zh_subs[0] if zh_subs else subtitles[0]
            sub_url = target["sub_url"]
            if sub_url.startswith("//"):
                sub_url = "https:" + sub_url

            sub_resp2 = client.get(sub_url, headers=DEFAULT_HEADERS)
            if sub_resp2.status_code != 200:
                return self._fallback()

            segments = self._parse_bilibili_subtitle(sub_resp2.json())
            full_text = "\n".join(s["text"] for s in segments)

            return {
                "has_subtitle": True,
                "language": target.get("lan", "zh-CN"),
                "subtitle_type": "manual",
                "segments": segments,
                "full_text": full_text,
            }

    def _fallback(self) -> dict:
        return {"has_subtitle": False, "language": "zh-CN",
                "subtitle_type": "none", "segments": [], "full_text": ""}

    @staticmethod
    def _extract_bvid(url: str) -> str:
        m = re.search(r"BV[a-zA-Z0-9]+", url)
        return m.group(0) if m else ""

    @staticmethod
    def _parse_bilibili_subtitle(data: dict) -> list[dict]:
        """解析 B站字幕 JSON → [{start, end, text}]"""
        segments = []
        body = data.get("body") or []
        for item in body:
            segments.append({
                "start": item.get("from", 0),
                "end": item.get("to", 0),
                "text": item.get("content", ""),
            })
        return segments

    # ── 通用字幕提取（yt-dlp）──

    def _extract_generic(self, url: str, language: str) -> dict:
        """使用 yt-dlp 提取字幕"""
        try:
            with yt_dlp.YoutubeDL(self._ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)

            subtitles = info.get("subtitles") or {}
            auto_subs = info.get("automatic_captions") or {}

            # 优先人工字幕
            lang_candidates = [language, "zh-CN", "zh-Hans", "zh", "en"]
            target = None
            sub_type = "none"

            for lang in lang_candidates:
                if lang in subtitles:
                    target = subtitles[lang]
                    sub_type = "manual"
                    break
            if not target:
                for lang in lang_candidates:
                    if lang in auto_subs:
                        target = auto_subs[lang]
                        sub_type = "auto"
                        break

            if not target:
                return {"has_subtitle": False, "language": language,
                        "subtitle_type": "none", "segments": [], "full_text": ""}

            # 下载第一个字幕 URL（VTT 格式）
            sub_url = target[0].get("url", "")
            if not sub_url:
                return {"has_subtitle": False, "language": language,
                        "subtitle_type": "none", "segments": [], "full_text": ""}

            with httpx.Client(timeout=15, follow_redirects=True) as client:
                resp = client.get(sub_url, headers={
                    "User-Agent": DEFAULT_HEADERS["User-Agent"],
                })
                if resp.status_code != 200:
                    return {"has_subtitle": False, "language": language,
                            "subtitle_type": "none", "segments": [], "full_text": ""}
                vtt_text = resp.text

            segments = self._parse_vtt(vtt_text)
            full_text = "\n".join(s["text"] for s in segments)

            return {
                "has_subtitle": True,
                "language": language,
                "subtitle_type": sub_type,
                "segments": segments,
                "full_text": full_text,
            }
        except Exception:
            return {"has_subtitle": False, "language": language,
                    "subtitle_type": "none", "segments": [], "full_text": ""}

    @staticmethod
    def _parse_vtt(vtt_text: str) -> list[dict]:
        """解析 WebVTT → [{start, end, text}]"""
        segments = []
        lines = vtt_text.splitlines()
        i = 0
        # 跳过 WEBVTT 头
        while i < len(lines) and not re.match(r"\d{2}:\d{2}", lines[i].strip()):
            i += 1
        while i < len(lines):
            line = lines[i].strip()
            time_match = re.match(
                r"(\d{2}:\d{2}:\d{2}[.,]\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}[.,]\d{3})",
                line,
            )
            if time_match:
                start = SubtitleExtractor._timestamp_to_ms(time_match.group(1))
                end = SubtitleExtractor._timestamp_to_ms(time_match.group(2))
                # 读取后续文本行
                text_lines = []
                j = i + 1
                while j < len(lines) and lines[j].strip() and not re.match(
                    r"\d{2}:\d{2}", lines[j].strip()
                ):
                    text_lines.append(lines[j].strip())
                    j += 1
                segments.append({
                    "start": start,
                    "end": end,
                    "text": " ".join(text_lines),
                })
                i = j
            else:
                i += 1
        return segments

    @staticmethod
    def _timestamp_to_ms(ts: str) -> int:
        """HH:MM:SS.mmm → 毫秒"""
        ts = ts.replace(",", ".")
        h, m, s = ts.split(":")
        return int(int(h) * 3600000 + int(m) * 60000 + float(s) * 1000)


# ============================================================
#  AI 总结器
# ============================================================

class VideoSummarizer:
    """使用 OpenAI 兼容 SDK 进行视频内容总结，支持多种模型"""

    def __init__(self):
        self._client = None
        self._last_cfg = None  # 缓存上次配置，变更时重建 client

    def reset_client(self):
        """强制重建客户端（配置变更后调用）"""
        self._client = None
        self._last_cfg = None

    def _get_client(self, model_cfg: dict) -> OpenAI:
        """根据配置获取或创建 OpenAI 客户端"""
        cfg_key = (model_cfg.get("api_key", ""), model_cfg.get("base_url", ""))
        if self._client is None or self._last_cfg != cfg_key:
            self._client = OpenAI(
                api_key=model_cfg["api_key"],
                base_url=model_cfg["base_url"],
            )
            self._last_cfg = cfg_key
        return self._client

    # ── 视频总结（流式）──

    def summarize_stream(
        self, title: str, subtitle_text: str, model_cfg: dict = None
    ) -> Generator[str, None, None]:
        """流式生成视频结构化总结"""
        model_cfg = model_cfg or {}
        prompt = f"""请为以下视频内容生成结构化总结：

视频标题：{title}

要求：
1. 视频概述（1-2句话，说明视频主题和目的）
2. 内容大纲（3-5个要点，按逻辑顺序排列）
3. 核心知识要点（3-5条关键信息）
4. 总结（1段话，概括性结论）

请使用 Markdown 格式输出，包含 ## 标题层级。

字幕内容：
{subtitle_text[:15000]}
"""
        for chunk in self._stream_chat(prompt, model_cfg, temperature=0.7, max_tokens=4096):
            yield chunk

    # ── 思维导图 ──

    def generate_mindmap(
        self, title: str, subtitle_text: str, model_cfg: dict = None
    ) -> str:
        """生成 Markdown 格式思维导图"""
        model_cfg = model_cfg or {}
        prompt = f"""请根据以下视频内容，生成一个 Markdown 格式的思维导图。

视频标题：{title}

要求：
- 使用 # ## ### 层级结构
- 以视频标题为根节点
- 3-5个主要分支，每个分支2-4个子节点
- 子节点内容简洁（5-15字）
- 输出纯 Markdown，不要多余说明

字幕内容：
{subtitle_text[:8000]}
"""
        full = ""
        for chunk in self._stream_chat(
            prompt, model_cfg, temperature=0.5, max_tokens=2048
        ):
            full += chunk
        return full

    # ── AI 问答（流式）──

    def chat_stream(
        self, subtitle_text: str, question: str, model_cfg: dict = None
    ) -> Generator[str, None, None]:
        """基于视频字幕的 AI 问答"""
        model_cfg = model_cfg or {}
        prompt = f"""基于以下视频字幕内容回答问题。如果字幕中没有相关信息，请如实说明。

字幕内容：
{subtitle_text[:12000]}

用户问题：{question}

请简洁准确地回答："""

        for chunk in self._stream_chat(prompt, model_cfg, temperature=0.7, max_tokens=2048):
            yield chunk

    # ── 底层流式调用 ──

    def _stream_chat(
        self, prompt: str, model_cfg: dict,
        temperature: float = 0.7, max_tokens: int = 4096
    ) -> Generator[str, None, None]:
        """调用 OpenAI 兼容 API，流式返回 token"""
        try:
            client = self._get_client(model_cfg)
            model = model_cfg.get("model", "deepseek-chat")
            response = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True,
            )
            for chunk in response:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        except Exception as e:
            msg = str(e)[:200]
            yield f"\n\n[AI 服务异常: {msg}]"
