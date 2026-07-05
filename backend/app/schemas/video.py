"""API 数据模型 (Pydantic Schemas)

定义所有 API 接口的请求体(Request)和响应体(Response)结构。
FastAPI 自动根据这些模型完成:
  1. 请求参数的自动校验（类型不对直接返回 422）
  2. API 文档的自动生成（Swagger UI 里的 Request Body 示例）
"""

from pydantic import BaseModel, Field

#请求模型
class ParseRequest(BaseModel):
    """视频解析请求"""
    url: str = Field(..., description="视频 URL", examples=["https://www.bilibili.com/video/BV1rG7p6LEZx"])

class DownloadRequest(BaseModel):
    """视频下载请求"""
    url: str = Field(..., description="视频 URL")
    format_id: str = Field(default="best", description="选择的清晰度/格式，默认 best")

class BatchParseRequest(BaseModel):
    """批量解析请求（Phase 5 使用）"""
    urls: list[str] = Field(..., description="视频 URL 列表")


#响应模型
class FormatInfo(BaseModel):
    """视频格式信息"""
    format_id: str = Field(..., description="格式标识符, 如 '1080p'")
    label: str = Field(..., description="显示标签, 如 '1080P 高清'")
    filesize: int = Field(default=0, description="文件大小(字节), 0 表示未知")
    ext: str = Field(default="mp4", description="文件扩展名")

class VideoInfoResponse(BaseModel):
    """视频信息响应"""
    title: str
    url: str
    platform: str
    formats: list[FormatInfo] = Field(default_factory=list)
    cover_url: str = ""
    duration: int = 0

class DownloadResponse(BaseModel):
    """下载成功响应"""
    filename: str
    filesize: int = 0
    message: str = "下载完成"

class ErrorResponse(BaseModel):
    """错误响应"""
    detail: str
    code: int = 400