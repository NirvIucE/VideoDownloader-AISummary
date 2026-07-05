"""平台适配器管理器

负责管理所有已注册的平台适配器，
提供 URL → Adapter 的自动匹配与分发功能。
"""

from app.services.adapters.base import PlatformAdapter, VideoInfo, ProgressCallback


class PlatformManager:
    """平台适配器管理器"""

    def __init__(self):
        self._adapters: list[PlatformAdapter] = []

    def register_adapter(self, adapter: PlatformAdapter) -> None:
        self._adapters.append(adapter)

    def find_adapter(self, url: str) -> PlatformAdapter | None:
        for adapter in self._adapters:
            if adapter.match(url):
                return adapter
        return None

    async def parse(self, url: str) -> VideoInfo:
        adapter = self.find_adapter(url)
        if adapter is None:
            raise ValueError(f"不支持的视频链接: {url}")
        return await adapter.parse(url)

    async def download(
        self,
        url: str,
        save_dir: str,
        format_id: str = None,
        on_progress: ProgressCallback = None,
    ) -> str:
        """下载视频，返回文件路径"""
        adapter = self.find_adapter(url)
        if adapter is None:
            raise ValueError(f"不支持的视频链接: {url}")
        return await adapter.download(url, save_dir, format_id, on_progress)

    @property
    def supported_platforms(self) -> list[str]:
        return [adapter.get_platform_name() for adapter in self._adapters]


# 全局单例
platform_manager = PlatformManager()