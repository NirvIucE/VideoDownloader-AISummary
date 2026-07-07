
"""FastAPI 应用入口

负责:
  1. 创建 FastAPI 应用实例
  2. 注册所有 API 路由
  3. 配置 CORS 中间件
  4. 挂载静态文件服务（必须在所有路由之后）
  5. 注册所有平台适配器
"""

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.v1.video import router as video_router
from app.api.v1.summarize import router as summarize_router
from app.core.config import settings
from app.core.manager import platform_manager

# 创建应用
app = FastAPI(
    title=settings.APP_TITLE,
    version=settings.APP_VERSION,
    docs_url="/docs",
    redoc_url=None,
)

# CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── 注册所有路由（必须在静态文件挂载之前）──

app.include_router(video_router)
app.include_router(summarize_router)


@app.get("/api/health")
async def health_check():
    """健康检查接口"""
    return {
        "status": "ok",
        "version": settings.APP_VERSION,
        "platforms": platform_manager.supported_platforms,
    }


# ── 注册适配器 ──

from app.services.adapters.bilibili import BilibiliAdapter
from app.services.adapters.douyin import DouyinAdapter
from app.services.adapters.generic import GenericAdapter

# 注册顺序决定匹配优先级：先注册的先匹配
platform_manager.register_adapter(BilibiliAdapter())
platform_manager.register_adapter(DouyinAdapter())
platform_manager.register_adapter(GenericAdapter())


# ── 静态文件（必须放在所有路由之后）──
# 开发阶段 static/ 目录不存在，自动跳过
# 分发包中 static/ 存在时自动挂载

if os.path.isdir(settings.STATIC_DIR):
    app.mount("/", StaticFiles(directory=settings.STATIC_DIR, html=True), name="static")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=True,
    )
