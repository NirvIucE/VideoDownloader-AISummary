"""
AI 视频解析 API 路由

功能端点：
  POST /api/summarize            — AI 视频总结（字幕提取 + 流式 + 导图）
  POST /api/summarize/chat       — AI 视频问答
  POST /api/summarize/set-config — 设置模型配置
  GET  /api/summarize/config-status — 查看配置状态
  DELETE /api/summarize/clear-config — 清除配置
"""

import asyncio
import json
import os
from pathlib import Path
from typing import Generator

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.core.config import settings
from app.services.summarizer import SubtitleExtractor, VideoSummarizer

router = APIRouter(prefix="/api/summarize", tags=["AI 视频解析"])

# ── 模型预设 ──

MODEL_PRESETS = {
    "deepseek": {
        "name": "DeepSeek V3",
        "base_url": "https://api.deepseek.com",
        "model": "deepseek-chat",
    },
    "qwen": {
        "name": "通义千问 (阿里百炼)",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model": "qwen-plus",
    },
    "openai": {
        "name": "OpenAI GPT",
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
    },
    "ollama": {
        "name": "本地 Ollama",
        "base_url": "http://localhost:11434/v1",
        "model": "qwen2.5:7b",
    },
    "custom": {
        "name": "自定义模型",
        "base_url": "",
        "model": "",
    },
}

# ── 运行时配置持久化文件 ──

_CONFIG_FILE = Path(__file__).resolve().parent.parent.parent.parent / "summarize_config.json"


def _load_config() -> dict:
    """从 JSON 文件读取运行时配置"""
    if _CONFIG_FILE.exists():
        try:
            with open(_CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def _save_config(cfg: dict):
    """写入运行时配置到 JSON 文件"""
    with open(_CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


def _get_model_config() -> dict:
    """获取当前有效的模型配置（运行时 > settings 默认）"""
    cfg = _load_config()
    return {
        "api_key": cfg.get("api_key") or settings.DEEPSEEK_API_KEY or "",
        "base_url": cfg.get("base_url") or settings.DEEPSEEK_BASE_URL or "",
        "model": cfg.get("model") or "deepseek-chat",
        "preset": cfg.get("preset") or "",
    }


# ── 请求模型 ──


class SummarizeRequest(BaseModel):
    url: str
    language: str = "zh-CN"


class ChatRequest(BaseModel):
    url: str
    question: str
    subtitle_text: str = ""


class SetConfigRequest(BaseModel):
    api_key: str = ""
    preset: str = ""   # 模型预设ID: deepseek / qwen / openai / ollama / custom
    base_url: str = ""  # 自定义 base_url（preset=custom 时使用）
    model: str = ""     # 自定义模型名（preset=custom 时使用）


# ── 单例 ──

_extractor = SubtitleExtractor()
_summarizer = VideoSummarizer()


# ============================================================
#  GET /api/summarize/config-status
# ============================================================

@router.get("/config-status")
async def config_status():
    cfg = _get_model_config()
    has_key = bool(cfg["api_key"])
    return {
        "configured": has_key,
        "key_preview": _mask_key(cfg["api_key"]) if has_key else "",
        "preset": cfg["preset"] or "deepseek",
        "base_url": cfg["base_url"],
        "model": cfg["model"],
        "presets": [
            {"id": k, "name": v["name"], "default_model": v["model"]}
            for k, v in MODEL_PRESETS.items()
        ],
    }


# ============================================================
#  POST /api/summarize/set-config
# ============================================================

@router.post("/set-config")
async def set_config(req: SetConfigRequest):
    """接收用户选择的模型预设和 API Key，持久化写入 JSON 文件"""
    if not req.api_key.strip():
        # 清除配置
        if _CONFIG_FILE.exists():
            _CONFIG_FILE.unlink()
        return {"success": True, "message": "模型配置已清除"}

    # 解析预设
    preset = MODEL_PRESETS.get(req.preset, MODEL_PRESETS["deepseek"])
    base_url = req.base_url.strip() or preset["base_url"]
    model = req.model.strip() or preset["model"]

    cfg = {
        "api_key": req.api_key.strip(),
        "base_url": base_url,
        "model": model,
        "preset": req.preset or "custom",
    }
    _save_config(cfg)

    # 重置 summarizer 客户端，下次调用时用新配置
    _summarizer.reset_client()

    preset_name = MODEL_PRESETS.get(req.preset, {}).get("name", "自定义")
    return {
        "success": True,
        "message": f"已配置 {preset_name}（{model} @ {base_url}）",
    }


# ============================================================
#  DELETE /api/summarize/clear-config
# ============================================================

@router.delete("/clear-config")
async def clear_config():
    if _CONFIG_FILE.exists():
        _CONFIG_FILE.unlink()
    _summarizer.reset_client()
    return {"success": True, "message": "模型配置已清除"}


# ============================================================
#  POST /api/summarize — AI 视频总结
# ============================================================

@router.post("")
async def summarize_video(req: SummarizeRequest):
    model_cfg = _get_model_config()
    if not model_cfg["api_key"]:
        raise HTTPException(status_code=400, detail="请先配置模型 API Key")

    async def event_generator():
        # 1) 字幕提取
        yield _sse("subtitle", {"status": "extracting", "message": "正在提取字幕..."})

        sub_result = await asyncio.get_event_loop().run_in_executor(
            None, _extractor.extract, req.url, req.language
        )

        if not sub_result["has_subtitle"]:
            yield _sse("error", {"message": "该视频暂无可用字幕"})
            return

        yield _sse("subtitle", {
            "status": "done",
            "language": sub_result["language"],
            "subtitle_type": sub_result["subtitle_type"],
            "segment_count": len(sub_result["segments"]),
            "full_text": sub_result["full_text"],
        })

        full_text = sub_result["full_text"]
        title = "视频"

        # 2) AI 流式总结
        def _run_summary():
            return list(_summarizer.summarize_stream(title, full_text, model_cfg))

        chunks = await asyncio.get_event_loop().run_in_executor(None, _run_summary)
        for chunk in chunks:
            yield _sse("summary", {"text": chunk})

        # 3) 思维导图
        yield _sse("mindmap_s", {"status": "generating"})

        def _run_mindmap():
            return _summarizer.generate_mindmap(title, full_text, model_cfg)

        mindmap_text = await asyncio.get_event_loop().run_in_executor(
            None, _run_mindmap
        )
        yield _sse("mindmap", {"text": mindmap_text})

        # 4) 完成
        yield _sse("done", {"message": "AI 解析完成"})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ============================================================
#  POST /api/summarize/chat — AI 视频问答
# ============================================================

@router.post("/chat")
async def chat_with_video(req: ChatRequest):
    model_cfg = _get_model_config()
    if not model_cfg["api_key"]:
        raise HTTPException(status_code=400, detail="请先配置模型 API Key")

    subtitle_text = req.subtitle_text
    if not subtitle_text:
        sub_result = await asyncio.get_event_loop().run_in_executor(
            None, _extractor.extract, req.url
        )
        if not sub_result["has_subtitle"]:
            raise HTTPException(status_code=400, detail="该视频暂无可用字幕")
        subtitle_text = sub_result["full_text"]

    async def event_generator():
        def _run():
            return list(_summarizer.chat_stream(subtitle_text, req.question, model_cfg))

        chunks = await asyncio.get_event_loop().run_in_executor(None, _run)
        for chunk in chunks:
            yield _sse("answer", {"text": chunk})
        yield _sse("done", {"message": "回答完成"})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ── 工具 ──


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _mask_key(key: str) -> str:
    if len(key) <= 8:
        return key[:4] + "****"
    return key[:4] + "****" + key[-4:]
