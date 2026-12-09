"""fuyuxi Flask 应用工厂.

职责: 创建 Flask 应用, 注册页面路由与 API 蓝图,
托管 web/ 目录为静态资源, 统一错误处理与日志.
作者: Xi (占位)
日期: 2026-12-08
"""

import logging
from datetime import timedelta
from pathlib import Path

from flask import Flask, redirect, request, session, url_for

from .admin import SESSION_KEY, admin_bp
from .api import api_bp
from .config import ADMIN_UPLOAD_MAX_BYTES, Config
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
    # 上传上限: 超过 10 MB 的请求体在进视图前就被拒 (413),
    # 视图里不再把整个文件读进内存才验大小.
    app.config["MAX_CONTENT_LENGTH"] = ADMIN_UPLOAD_MAX_BYTES
    # 会话 cookie: 只走 HTTP (JS 读不到)、同站 Lax、生产环境仅 HTTPS、
    # 登录态 8 小时过期 (PERMANENT_SESSION_LIFETIME, 配合登录时
    # session.permanent=True 生效).
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["SESSION_COOKIE_SECURE"] = config.flask_env == "production"
    app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(hours=8)

    app.register_blueprint(pages_bp)
    app.register_blueprint(api_bp, url_prefix="/api")
    app.register_blueprint(admin_bp)
    app.teardown_appcontext(close_db)

    @app.before_request
    def _gate_admin_static_pages():
        """Flask 静态直出绕过了后台蓝图的登录检查: /admin.html 是
        后台单页应用入口, 未登录时重定向到登录页.

        /admin-login.html 保持公开 (登录页本身必须能打开).
        """
        if request.path == "/admin.html" and not session.get(SESSION_KEY):
            return redirect(url_for("admin.login_page"))
        return None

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

    @app.errorhandler(400)
    def handle_bad_request(error):  # noqa: ANN001, ANN202
        """400 (请求体不合法等) 统一返回 JSON 信封."""
        logger.warning("400: %s", error)
        return error_response(400, "Bad request")

    @app.errorhandler(405)
    def handle_method_not_allowed(error):  # noqa: ANN001, ANN202
        """405 (路径存在、方法不对) 统一返回 JSON 信封."""
        logger.warning("405: %s", error)
        return error_response(405, "Method not allowed")

    @app.errorhandler(413)
    def handle_request_too_large(error):  # noqa: ANN001, ANN202
        """413 (请求体超 MAX_CONTENT_LENGTH) 统一返回 JSON 信封."""
        logger.warning("413: %s", error)
        return error_response(413, "Request too large")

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
