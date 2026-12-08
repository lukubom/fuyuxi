"""fuyuxi 后端配置.

所有可调参数都从环境变量读取, 代码中不写任何真实密钥.
命名常量集中在此, 不使用魔法数字.
Go 媒体服务为必选后端组件, 不可关闭.
作者: Xi (占位)
日期: 2026-12-08
"""

import logging
import os
from pathlib import Path

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# 默认端口与超时 (命名常量, 勿在代码其他位置硬编码数字)
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 5000
DEFAULT_GO_MEDIA_PORT = 8081
DEFAULT_GO_MEDIA_BIN = "bin/media-server"
DEFAULT_MEDIA_DIR = "web/assets"
DEFAULT_DATABASE_URL = "sqlite:///instance/fuyuxi.db"
# 开发环境缺省密钥 (仅开发可用, 生产环境遇到即拒绝启动).
DEV_SECRET_KEY = "dev-only-change-me"
# 历史占位值: 一旦在生产环境出现, 同样拒绝启动.
PLACEHOLDER_SECRET_KEYS = frozenset({
    DEV_SECRET_KEY,
    "change-me-to-a-random-secret-in-production",
})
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


def _resolve_database_path(database_url: str):
    """把 DATABASE_URL 解析为 SQLite 文件路径.

    sqlite:///instance/fuyuxi.db -> 项目根目录下的 instance/fuyuxi.db.
    sqlite:////abs/path.db -> 绝对路径. sqlite:///:memory: -> 内存库.
    只记录路径本身, 不记录任何密钥.
    """
    if database_url in ("sqlite:///:memory:", "sqlite://"):
        return ":memory:"
    if database_url.startswith("sqlite:///"):
        raw = database_url[len("sqlite:///"):]
        path = Path(raw)
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        return path
    raise ValueError(
        "DATABASE_URL must start with sqlite:/// "
        f"(got scheme of {database_url.split(':', 1)[0]!r})."
    )


class Config:
    """Flask 应用配置, 全部来自环境变量, 带安全默认值.

    SECRET_KEY 规则:
    - 生产环境 (FLASK_ENV=production) 未设置或为占位值时直接抛错拒绝启动.
    - 开发环境未设置时用开发缺省值并记一条警告, 密钥值永不记入日志.
    """

    def __init__(self) -> None:
        self.flask_env: str = os.getenv("FLASK_ENV", "development")
        secret_key = os.getenv("SECRET_KEY")
        if secret_key is None or secret_key == "":
            if self.flask_env == "production":
                raise ValueError(
                    "SECRET_KEY is not set. In production, set a random "
                    "SECRET_KEY in .env (generate one with: "
                    'python -c "import secrets; print(secrets.token_hex(32))").'
                )
            logger.warning(
                "SECRET_KEY is not set; using the dev-only default. "
                "Set SECRET_KEY in .env before production use."
            )
            secret_key = DEV_SECRET_KEY
        elif self.flask_env == "production" and secret_key in PLACEHOLDER_SECRET_KEYS:
            raise ValueError(
                "SECRET_KEY is a placeholder value. In production, set a random "
                "SECRET_KEY in .env (generate one with: "
                'python -c "import secrets; print(secrets.token_hex(32))").'
            )
        self.secret_key: str = secret_key
        self.secret_key_set: bool = os.getenv("SECRET_KEY") not in (None, "")
        self.database_url: str = os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL)
        self.database_path = _resolve_database_path(self.database_url)
        if self.database_path != ":memory:":
            # Flask 约定: SQLite 文件放 instance/ 目录, 启动时建目录.
            Path(self.database_path).parent.mkdir(parents=True, exist_ok=True)
        self.db_seed_on_start: bool = _get_bool("DB_SEED_ON_START", True)
        self.host: str = os.getenv("HOST", DEFAULT_HOST)
        self.port: int = _get_int("PORT", DEFAULT_PORT)
        # Go 媒体服务必选: 无 GO_MEDIA_ENABLED 开关, 始终启动.
        self.go_media_port: int = _get_int("GO_MEDIA_PORT", DEFAULT_GO_MEDIA_PORT)
        self.go_media_bin: str = os.getenv("GO_MEDIA_BIN", DEFAULT_GO_MEDIA_BIN)
        self.go_build_on_start: bool = _get_bool("GO_BUILD_ON_START", True)
        self.media_dir: str = os.getenv("MEDIA_DIR", DEFAULT_MEDIA_DIR)
        self.go_media_dir: str = os.getenv("GO_MEDIA_DIR", DEFAULT_MEDIA_DIR)
        # 只记是否设置, 永不记密钥值.
        logger.info(
            "config loaded: env=%s secret_key_set=%s database_url_set=%s",
            self.flask_env, self.secret_key_set,
            os.getenv("DATABASE_URL") is not None,
        )

    @property
    def debug(self) -> bool:
        """仅 development 环境开启 Flask 调试模式."""
        return self.flask_env == "development"

    @property
    def go_media_url(self) -> str:
        """Go 媒体服务地址, 供健康检查与日志使用."""
        return f"http://127.0.0.1:{self.go_media_port}"
