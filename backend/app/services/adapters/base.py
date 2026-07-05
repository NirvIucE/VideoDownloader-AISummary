"""平台适配器抽象基类，采用适配器模式

Adapter: 不同平台的 API 返回格式，翻译成统一的 VideoInfo。
下载逻辑由 yt-dlp 内置下载器统一处理。

ABC: Abstract Base Class,让 PlatformAdapter 成为抽象类
abstractmethod: 装饰器,标记某个方法是"必须被子类实现的"
dataclass: 自动生成 __init__ 等样板代码
field: 函数,给 dataclass 的字段设默认值
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Callable

# 进度回调类型: (已下载字节, 总字节, 文件名)
ProgressCallback = Callable[[int, int, str], None]


@dataclass
class VideoInfo:
    """统一视频信息模型 — 所有平台 Adapter 都必须返回这个结构"""
    title: str
    url: str
    platform: str
    formats: list[dict] = field(default_factory=list)
    cover_url: str = ""
    duration: int = 0


class PlatformAdapter(ABC):
    """所有平台适配器的基类"""

    @abstractmethod
    def get_platform_name(self) -> str:
        """返回平台名称, 如 'Bilibili', 'Douyin'"""
        ...

    @abstractmethod
    def match(self, url: str) -> bool:
        """判断该适配器是否支持此 URL"""
        ...

    @abstractmethod
    async def parse(self, url: str) -> VideoInfo:
        """解析视频元信息: 标题、格式、封面等"""
        ...

    @abstractmethod
    async def download(
        self,
        url: str,
        save_dir: str,
        format_id: str = None,
        on_progress: ProgressCallback = None,
    ) -> str:
        """使用 yt-dlp 内置下载器下载视频，返回文件路径"""
        ...

