"""
B站视频下载完整测试：解析 → 下载（yt-dlp内置下载器）
用法: python test.py          # 解析 + 下载
     python test.py --no-dl   # 仅解析
"""
import asyncio
import time
import sys

from app.services.adapters.bilibili import BilibiliAdapter
from app.core.config import settings


def progress(downloaded: int, total: int, filename: str):
    """进度回调"""
    pct = round(downloaded / total * 100, 1) if total > 0 else 0
    mb = downloaded / 1024 / 1024
    total_mb = total / 1024 / 1024 if total > 0 else 0
    bar_len = 25
    filled = int(bar_len * downloaded / total) if total > 0 else 0
    bar = "█" * filled + "░" * (bar_len - filled)
    print(f"\r  [{bar}] {pct}%  {mb:.1f}/{total_mb:.1f}MB  {filename}", end="")


async def main(do_download: bool = True):
    adapter = BilibiliAdapter()
    url = "https://www.bilibili.com/video/BV1rG7p6LEZx"

    # 1. 解析
    print("[1] 解析视频...")
    info = await adapter.parse(url)
    print(f"    标题: {info.title}")
    print(f"    时长: {info.duration}s")
    for f in info.formats:
        print(f"    - {f['label']}")

    if not do_download:
        return

    # 2. 下载（yt-dlp 内置下载器，一步到位）
    print("[2] 开始下载（yt-dlp 自动处理CDN鉴权+音视频合并）...")
    t0 = time.time()
    try:
        import os
        filepath = await adapter.download(
            url=url,
            save_dir=settings.DOWNLOAD_DIR,
            on_progress=progress,
        )
        elapsed = time.time() - t0
        size_mb = os.path.getsize(filepath) / 1024 / 1024
        print(f"\n[3] 完成! {os.path.basename(filepath)}  {size_mb:.1f}MB  {elapsed:.1f}s")
    except Exception as e:
        print(f"\n失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    download = "--no-dl" not in sys.argv
    asyncio.run(main(do_download=download))