"""
GenericAdapter 测试：解析 + 下载（yt-dlp内置下载器）
"""
import asyncio
import os
import time

from app.services.adapters.generic import GenericAdapter
from app.core.config import settings


def progress(downloaded: int, total: int, filename: str):
    pct = round(downloaded / total * 100, 1) if total > 0 else 0
    mb = downloaded / 1024 / 1024
    total_mb = total / 1024 / 1024 if total > 0 else 0
    bar_len = 25
    filled = int(bar_len * downloaded / total) if total > 0 else 0
    bar = "█" * filled + "░" * (bar_len - filled)
    print(f"\r  [{bar}] {pct}%  {mb:.1f}/{total_mb:.1f}MB  {filename}", end="")


async def test_with_download(url: str, label: str):
    """解析 + 下载"""
    adapter = GenericAdapter()
    print(f"\n{'='*55}")
    print(f"  {label}")
    print(f"  {url}")
    print(f"{'='*55}")

    # 解析
    try:
        info = await adapter.parse(url)
        print(f"  标题: {info.title}")
        print(f"  平台: {info.platform}")
        print(f"  时长: {info.duration}s")
        print(f"  格式数: {len(info.formats)}")
    except Exception as e:
        print(f"  解析失败: {e}")
        return

    # 下载（yt-dlp 内置下载器）
    print("  开始下载...")
    t0 = time.time()
    try:
        filepath = await adapter.download(
            url=url,
            save_dir=settings.DOWNLOAD_DIR,
            on_progress=progress,
        )
        elapsed = time.time() - t0
        size_mb = os.path.getsize(filepath) / 1024 / 1024
        print(f"\n  完成! {os.path.basename(filepath)}  {size_mb:.1f}MB  {elapsed:.1f}s")
    except Exception as e:
        print(f"\n  下载失败: {e}")


async def main():
    # B站（GenericAdapter 缺少B站专用headers，解析会失败）
    # await test_with_download(
    #     "https://www.bilibili.com/video/BV1rG7p6LEZx",
    #     "测试1: B站 URL → GenericAdapter"
    # )

    # YouTube
    await test_with_download(
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "测试: YouTube → GenericAdapter"
    )


if __name__ == "__main__":
    asyncio.run(main())
