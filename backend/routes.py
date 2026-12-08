"""fuyuxi 页面路由 (控制器层).

只负责页面跳转与健康检查, 不放业务逻辑.
作者: Xi (占位)
日期: 2026-12-08
"""

import logging
from pathlib import Path

from flask import Blueprint, send_from_directory

logger = logging.getLogger(__name__)

pages_bp = Blueprint("pages", __name__)
WEB_DIR = Path(__file__).resolve().parent.parent / "web"


@pages_bp.route("/")
def index():
    """首页: 返回 web/index.html (OBVERSE 前端入口)."""
    return send_from_directory(WEB_DIR, "index.html")


@pages_bp.route("/health")
def health():
    """页面层健康检查, 返回纯文本 ok."""
    return "ok", 200

