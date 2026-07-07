"""
应用配置管理
所有可配置项集中在这里，通过环境变量或 .env 文件覆盖。
"""
import json
import os
from pathlib import Path

class Settings:
    """全局配置"""
    #默认值
    #服务
    APP_TITLE: str = "Bilibili 视频下载器"
    APP_VERSION: str = "0.1.0"
    HOST: str = "127.0.0.1"
    PORT: int = 8080

    #路径
    BASE_DIR: Path = Path(__file__).resolve().parent.parent.parent #backend/
    DOWNLOAD_DIR: str = ""   # 由 __init__ 设置
    STATIC_DIR: str = ""     # 由 __init__ 设置

    #下载
    BILIBILI_COOKIE_FILE: str = ""  # B站 Cookie 文件路径（Netscape 格式），留空不启用

    #DeepSeek AI（后续 Phase 使用）
    DEEPSEEK_API_KEY: str = ""
    DEEPSEEK_BASE_URL: str = "https://api.deepseek.com"

    # FFmpeg 路径（打包时放在 dist/ffmpeg/，开发时用系统里的）
    FFMPEG_PATH: str = "ffmpeg"

    def __init__(self):
        self._load_dotenv()   # 先从 .env 覆盖
        self._load_json()     # 再从 配置.json 覆盖
        self._load_env()      # 最后从系统环境变量覆盖

        # 设置 Cookie 文件默认路径
        if not self.BILIBILI_COOKIE_FILE:
            self.BILIBILI_COOKIE_FILE = str(self.BASE_DIR / "bilibili_cookies.txt")

        # 设置路径默认值
        # 分发包: BASE_DIR=dist/.../src/, 静态文件在 ../static/, 下载在 ../downloads/
        # 开发环境: BASE_DIR=backend/, 静态文件在 ../frontend/（开发时不启用）
        self.DOWNLOAD_DIR = str(self.BASE_DIR.parent / "downloads")
        self.STATIC_DIR = str(self.BASE_DIR.parent / "static")
        # 确保必要目录存在
        os.makedirs(self.DOWNLOAD_DIR, exist_ok=True)

    def _load_dotenv(self):
        """从 .env 文件读取配置"""
        env_file = self.BASE_DIR / ".env"
        if not env_file.exists():
            return
        with open(env_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if "=" in line:
                    key, _, value = line.partition("=")
                    key = key.strip()
                    value = value.strip().strip('"').strip("'")
                    if hasattr(self, key):
                        setattr(self, key, self._cast_value(key, value))
    
    def _load_json(self):
        """从 配置.json 文件读取配置"""
        json_file = self.BASE_DIR / "配置.json"
        if not json_file.exists():
            return
        with open(json_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        for key, value in data.items():
            if hasattr(self, key):
                setattr(self, key, value)
    
    def _load_env(self):
        """从系统环境变量读取配置（最高优先级）"""
        for attr_name in dir(self):
            if attr_name.startswith("_"):
                continue
            env_value = os.getenv(attr_name)
            if env_value is not None:
                setattr(self, attr_name, self._cast_value(attr_name, env_value))

    def _cast_value(self, key: str, value: str):
        """将字符串值转换为属性原本的类型"""
        if not hasattr(self, key):
            return value
        original_type = type(getattr(self, key))
        if original_type == bool:
            return value.lower() in ("true", "1", "yes")
        if original_type == int:
            return int(value)
        if original_type == float:
            return float(value)
        return value


settings = Settings()
"""
使用方式：在其他模块中直接导入。

```python
from app.core.config import settings

print(settings.DOWNLOAD_DIR)  # Path('backend/downloads')
print(settings.PORT)          # 8080
```
"""