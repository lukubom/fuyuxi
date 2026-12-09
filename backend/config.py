"""fuyuxi 后端配置.

所有可调参数都从环境变量读取, 代码中不写任何真实密钥.
命名常量集中在此, 不使用魔法数字.
Go 媒体服务为必选后端组件, 不可关闭.
数据库为 MySQL 8 (mysql-connector-python).
作者: Xi (占位)
日期: 2026-12-09
"""

import logging
import os
import re
from pathlib import Path
from urllib.parse import unquote, urlparse

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# 默认端口与超时 (命名常量, 勿在代码其他位置硬编码数字)
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 5000
DEFAULT_GO_MEDIA_PORT = 8081
DEFAULT_GO_MEDIA_BIN = "bin/media-server"
DEFAULT_MEDIA_DIR = "web/assets"
# MySQL 默认连接 (Docker 内服务名 mysql, 见 docker-compose.yml).
# 未设置 DATABASE_URL 时, 按 MYSQL_* 拼出连接串; DATABASE_URL 优先.
DEFAULT_MYSQL_HOST = "mysql"
DEFAULT_MYSQL_PORT = 3306
DEFAULT_MYSQL_DATABASE = "fuyuxi"
DEFAULT_MYSQL_USER = "fuyuxi"
# MySQL 密码没有安全默认值: 未设置时为空串, 生产环境遇到即拒绝启动.
DEFAULT_MYSQL_PASSWORD = ""
# 历史占位值: 一旦在生产环境出现, 同样拒绝启动.
PLACEHOLDER_PASSWORDS = frozenset({"change-me", "changeme"})
# 开发环境缺省密钥 (仅开发可用, 生产环境遇到即拒绝启动).
DEV_SECRET_KEY = "dev-only-change-me"
# 历史占位值: 一旦在生产环境出现, 同样拒绝启动.
PLACEHOLDER_SECRET_KEYS = frozenset({
    DEV_SECRET_KEY,
    "change-me-to-a-random-secret-in-production",
})
GO_HEALTH_TIMEOUT_SECONDS = 2
# 管理后台上传限制: 只允许图片, 单文件上限 10 MB.
ADMIN_UPLOAD_MAX_BYTES = 10 * 1024 * 1024
ADMIN_UPLOAD_EXTENSIONS = frozenset({"webp", "jpg", "jpeg", "png"})
ADMIN_UPLOAD_DIR = "web/assets/uploads"
# 造型 slug 只允许小写字母、数字与连字符.
LOOK_SLUG_PATTERN = r"^[a-z0-9][a-z0-9-]{0,62}$"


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


def _parse_mysql_url(database_url: str) -> dict:
    """把 mysql://user:password@host:port/db 解析为连接参数.

    只返回连接参数, 不记录密码. 非 mysql 协议时抛 ValueError.
    端口非法 (如超出范围或非数字) 时也抛 ValueError, 并说明原因.
    库名只允许字母、数字与下划线: 它会被插进 CREATE DATABASE,
    先校验再放行, 不让任意字符进 SQL.
    """
    parsed = urlparse(database_url)
    if parsed.scheme != "mysql":
        raise ValueError(
            "DATABASE_URL must start with mysql:// "
            f"(got scheme {parsed.scheme!r})."
        )
    if not parsed.hostname or not parsed.path or parsed.path == "/":
        raise ValueError(
            "DATABASE_URL must be mysql://user:password@host:port/database."
        )
    try:
        port = parsed.port
    except ValueError:
        raise ValueError(
            "DATABASE_URL has an invalid port: "
            f"{database_url!r} (port must be a number 0-65535)."
        ) from None
    database = parsed.path.lstrip("/")
    if not re.fullmatch(r"[A-Za-z0-9_]+", database):
        raise ValueError(
            "DATABASE_URL database name must contain only letters, "
            f"digits and underscores (got {database!r})."
        )
    return {
        "host": parsed.hostname,
        "port": port or DEFAULT_MYSQL_PORT,
        "user": unquote(parsed.username or DEFAULT_MYSQL_USER),
        "password": unquote(parsed.password or ""),
        "database": database,
    }


def _build_database_url_from_parts() -> str:
    """未设置 DATABASE_URL 时, 按 MYSQL_* 环境变量拼出连接串."""
    from urllib.parse import quote

    host = os.getenv("MYSQL_HOST", DEFAULT_MYSQL_HOST)
    port = _get_int("MYSQL_PORT", DEFAULT_MYSQL_PORT)
    database = os.getenv("MYSQL_DATABASE", DEFAULT_MYSQL_DATABASE)
    user = os.getenv("MYSQL_USER", DEFAULT_MYSQL_USER)
    password = os.getenv("MYSQL_PASSWORD", DEFAULT_MYSQL_PASSWORD)
    return (
        f"mysql://{quote(user, safe='')}:{quote(password, safe='')}"
        f"@{host}:{port}/{database}"
    )


class Config:
    """Flask 应用配置, 全部来自环境变量, 带安全默认值.

    SECRET_KEY 规则:
    - FLASK_ENV 只能是 development / testing / production, 其他值
      直接抛错 (不猜它是生产还是开发).
    - 生产环境 (FLASK_ENV=production) 未设置或为占位值时直接抛错
      拒绝启动; MYSQL_PASSWORD / MYSQL_ROOT_PASSWORD /
      ADMIN_USERNAME / ADMIN_PASSWORD 为空或占位值时同样拒绝启动.
    - 开发环境未设置时用开发缺省值并记一条警告, 密钥值永不记入日志.
    DATABASE_URL 规则:
    - 设置时优先使用, 必须是 mysql:// 协议.
    - 未设置时按 MYSQL_HOST / MYSQL_PORT / MYSQL_DATABASE /
      MYSQL_USER / MYSQL_PASSWORD 拼出 (默认 host=mysql, 即 Docker 内
      的 MySQL 服务名, 本地手动跑时把 MYSQL_HOST 改为 127.0.0.1).
    """

    def __init__(self) -> None:
        self.flask_env: str = os.getenv("FLASK_ENV", "development")
        if self.flask_env not in ("development", "testing", "production"):
            raise ValueError(
                "FLASK_ENV must be 'development', 'testing' or "
                f"'production' (got {self.flask_env!r})."
            )
        is_production = self.flask_env == "production"
        secret_key = os.getenv("SECRET_KEY")
        if secret_key is None or secret_key == "":
            if is_production:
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
        elif is_production and secret_key in PLACEHOLDER_SECRET_KEYS:
            raise ValueError(
                "SECRET_KEY is a placeholder value. In production, set a random "
                "SECRET_KEY in .env (generate one with: "
                'python -c "import secrets; print(secrets.token_hex(32))").'
            )
        self.secret_key: str = secret_key
        self.secret_key_set: bool = os.getenv("SECRET_KEY") not in (None, "")
        if is_production:
            # 生产环境: 数据库与管理员凭据也必须配真实值, 空值或占位值
            # 与 SECRET_KEY 一样直接拒绝启动 (只记字段名, 不记值).
            for name in ("MYSQL_PASSWORD", "MYSQL_ROOT_PASSWORD",
                         "ADMIN_USERNAME", "ADMIN_PASSWORD"):
                value = os.getenv(name, "")
                if not value or value in PLACEHOLDER_PASSWORDS:
                    raise ValueError(
                        f"{name} is not set (or is a placeholder value). "
                        "In production, set a real value in .env."
                    )
        database_url = os.getenv("DATABASE_URL")
        if database_url is None or database_url == "":
            database_url = _build_database_url_from_parts()
        self.database_url: str = database_url
        # 解析出的连接参数 (密码只存在内存里, 永不记入日志).
        self.mysql_params: dict = _parse_mysql_url(self.database_url)
        # 日志用标签: 只含主机、端口与库名, 不含用户名与密码.
        self.database_label: str = (
            f"{self.mysql_params['host']}:{self.mysql_params['port']}"
            f"/{self.mysql_params['database']}"
        )
        self.db_seed_on_start: bool = _get_bool("DB_SEED_ON_START", True)
        self.host: str = os.getenv("HOST", DEFAULT_HOST)
        self.port: int = _get_int("PORT", DEFAULT_PORT)
        # Go 媒体服务必选: 无 GO_MEDIA_ENABLED 开关, 始终启动.
        self.go_media_port: int = _get_int("GO_MEDIA_PORT", DEFAULT_GO_MEDIA_PORT)
        self.go_media_bin: str = os.getenv("GO_MEDIA_BIN", DEFAULT_GO_MEDIA_BIN)
        self.go_build_on_start: bool = _get_bool("GO_BUILD_ON_START", True)
        self.go_media_dir: str = os.getenv("GO_MEDIA_DIR", DEFAULT_MEDIA_DIR)
        # 联系方式 (前端页眉/页脚图标用): 未配置时为空字符串,
        # 图标仍显示, 链接为占位 "#". 代码中不写任何真实号码/用户名.
        self.whatsapp_number: str = os.getenv("WHATSAPP_NUMBER", "").strip()
        self.telegram_username: str = os.getenv("TELEGRAM_USERNAME", "").strip()
        # 管理员账号: 只从环境变量读, 永不写进代码或数据库.
        # 未配置 (空) 时登录永远失败, 后台不可用.
        self.admin_username: str = os.getenv("ADMIN_USERNAME", "").strip()
        self.admin_password: str = os.getenv("ADMIN_PASSWORD", "")
        self.admin_configured: bool = bool(
            self.admin_username and self.admin_password)
        # 只记是否设置, 永不记密钥值.
        logger.info(
            "config loaded: env=%s secret_key_set=%s database=%s"
            " admin_configured=%s",
            self.flask_env, self.secret_key_set, self.database_label,
            self.admin_configured,
        )

    @property
    def debug(self) -> bool:
        """仅 development 环境开启 Flask 调试模式."""
        return self.flask_env == "development"

    @property
    def go_media_url(self) -> str:
        """Go 媒体服务地址, 供健康检查与日志使用."""
        return f"http://127.0.0.1:{self.go_media_port}"
