"""fuyuxi 后端配置.

所有可调参数都从环境变量读取, 代码中不写任何真实密钥.
命名常量集中在此, 不使用魔法数字.
Go 媒体服务为必选后端组件, 不可关闭.
作者: Xi (占位)
日期: 2026-12-08
"""

import os

# 默认端口与超时 (命名常量, 勿在代码其他位置硬编码数字)
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 5000
DEFAULT_GO_MEDIA_PORT = 8081
DEFAULT_GO_MEDIA_BIN = "bin/media-server"
DEFAULT_MEDIA_DIR = "web/assets"
DEFAULT_SECRET_KEY = "dev-only-change-me"
REQUEST_TIMEOUT_SECONDS = 30
GO_HEALTH_TIMEOUT_SECONDS = 2


def _get_bool(name: str, default: bool) -> bool:
    """读取布尔型环境变量, 接受 true/1/yes (不区分大小写)."""
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in ("true", "1", "yes")


def _get_int(name: str, default: int) -> int:
    """读取整型环境变量, 非法值时回落到默认值."""
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


class Config:
    """Flask 应用配置, 全部来自环境变量, 带安全默认值."""

    def __init__(self) -> None:
        self.flask_env: str = os.getenv("FLASK_ENV", "development")
        self.secret_key: str = os.getenv("SECRET_KEY", DEFAULT_SECRET_KEY)
        self.host: str = os.getenv("HOST", DEFAULT_HOST)
        self.port: int = _get_int("PORT", DEFAULT_PORT)
        # Go 媒体服务必选: 无 GO_MEDIA_ENABLED 开关, 始终启动.
        self.go_media_port: int = _get_int("GO_MEDIA_PORT", DEFAULT_GO_MEDIA_PORT)
        self.go_media_bin: str = os.getenv("GO_MEDIA_BIN", DEFAULT_GO_MEDIA_BIN)
        self.go_build_on_start: bool = _get_bool("GO_BUILD_ON_START", True)
        self.media_dir: str = os.getenv("MEDIA_DIR", DEFAULT_MEDIA_DIR)
        self.go_media_dir: str = os.getenv("GO_MEDIA_DIR", DEFAULT_MEDIA_DIR)

    @property
    def debug(self) -> bool:
        """仅 development 环境开启 Flask 调试模式."""
        return self.flask_env == "development"

    @property
    def go_media_url(self) -> str:
        """Go 媒体服务地址, 供健康检查与日志使用."""
        return f"http://127.0.0.1:{self.go_media_port}"
