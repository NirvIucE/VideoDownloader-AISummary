"""SSE（Server-Sent Events）事件工具

SSE 是一种服务器向浏览器**单向推送**数据的技术，
比 WebSocket 更轻量，适合"下载进度"这类只需服务端推送的场景。

格式规范：
  event: <事件名>
  data: <JSON 数据>
  <空行表示事件结束>
"""

import json

class EventType:
    """SSE 事件类型常量"""
    PROGRESS = "progress"       # 下载进度更新
    PROCESSING = "processing"   # 处理中 (如 ffmpeg 合并)
    DONE = "done"               # 下载完成
    ERROR = "error"             # 下载出错

def format_sse(event: str, data: dict) -> str:
    """
    将事件名和数据格式化为 SSE 规范字符串
    参数:
        event: 事件类型，如 "progress"
        data:  事件数据，如 {"percent": 45.2, "speed": "2.3MB/s"}
    返回:
        SSE 格式字符串，如:
        event: progress
        data: {"percent": 45.2, "speed": "2.3MB/s"}
    """
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"

def progress_event(percent: float, speed: str = "", eta: str = "", filename: str = "") -> str:
    """生成下载进度事件"""
    return format_sse(EventType.PROGRESS,{
        "percent": percent,
        "speed": speed,
        "eta": eta,
        "filename": filename,
    })

def processing_event(message: str) -> str:
    """生成处理中事件（如 ffmpeg 合并时通知前端）"""
    return format_sse(EventType.PROCESSING, {"message": message})


def done_event(filename: str, filesize: int = 0) -> str:
    """生成下载完成事件"""
    return format_sse(EventType.DONE, {
        "filename": filename,
        "filesize": filesize,
    })


def error_event(message: str) -> str:
    """生成错误事件"""
    return format_sse(EventType.ERROR, {"message": message})