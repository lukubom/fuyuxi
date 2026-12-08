"""fuyuxi Flask 应用工厂.

职责: 创建 Flask 应用, 注册页面路由与 API 蓝图,
托管 web/ 目录为静态资源, 统一错误处理与日志.
作者: Xi (占位)
日期: 2026-12-08
"""

import logging
from pathlib import Path

from flask import Flask

from .admin import admin_bp
from .api import api_bp
from .config import Config
from .db import close_db, init_db, seed_db
from .errors import ApiError, error_response
from .routes import pages_bp

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = PROJECT_ROOT / "web"


def create_app(config: Config | None = None) -> Flask:
    """应用工厂: 返回配置好的 Flask 应用实例.

    Args:
        config: 配置对象, 为空时从环境变量新建.
    """
    config = config or Config()
    app = Flask(
        __name__,
        static_folder=str(WEB_DIR),
        static_url_path="",
    )
    app.config["SECRET_KEY"] = config.secret_key
    app.config["FUYUXI_CONFIG"] = config

    app.register_blueprint(pages_bp)
    app.register_blueprint(api_bp, url_prefix="/api")
    app.register_blueprint(admin_bp)
    app.teardown_appcontext(close_db)

    # 数据库: 建表 + 种子 (表空时才写, 重启不重复).
    # 密钥值永不记入日志, 只记是否设置.
    with app.app_context():
        init_db()
        if config.db_seed_on_start:
            seed_db()
    logger.info(
        "app ready: env=%s secret_key_set=%s database=%s",
        config.flask_env, config.secret_key_set, config.database_label,
    )

    @app.errorhandler(ApiError)
    def handle_api_error(error: ApiError):
        """业务错误统一返回 JSON 信封, 不泄露堆栈."""
        logger.warning("ApiError %s: %s", error.status, error.message)
        return error_response(error.status, error.message, error.data)

    @app.errorhandler(404)
    def handle_not_found(error):  # noqa: ANN001, ANN202
        """404 统一返回 JSON, 不泄露堆栈."""
        logger.warning("404: %s", error)
        return error_response(404, "Not found")

    @app.errorhandler(500)
    def handle_server_error(error):  # noqa: ANN001, ANN202
        """500 统一返回 JSON, 不泄露堆栈."""
        logger.exception("500: %s", error)
        return error_response(500, "Internal server error")

    return app
