"""fuyuxi 页面路由 (控制器层).

只负责页面跳转与健康检查, 不放业务逻辑.
/assets/* 不走 Flask 静态直出: 由下面的代理路由转发到 Go 媒体
服务 (Range / ETag 透传, 视频可拖放); Go 不可达时返回 502 JSON.
这条路由比 static_url_path="" 的静态路由更具体, Werkzeug 按
规则复杂度排序, 用户路由优先命中 (见 /tmp/test_proxy_precedence.py
的独立验证).
作者: Xi (占位)
日期: 2026-12-08
"""

import logging
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from flask import (
    Blueprint,
    Response,
    current_app,
    request,
    send_from_directory,
    stream_with_context,
)

from .errors import error_response

logger = logging.getLogger(__name__)

pages_bp = Blueprint("pages", __name__)
WEB_DIR = Path(__file__).resolve().parent.parent / "web"

# 代理到 Go 媒体服务的超时 (秒): 媒体文件较大, 比健康检查宽松.
GO_PROXY_TIMEOUT_SECONDS = 30
# 从 Go 响应原样透传的头 (状态码本身也透传).
_PROXY_RESPONSE_HEADERS = (
    "Content-Type", "Content-Range", "ETag", "Last-Modified",
    "Cache-Control", "Content-Length",
)
# 从浏览器请求透传给 Go 的头: Range (视频拖放) 与 If-None-Match
# (304 协商缓存). 不透传 Accept-Encoding: Go 的 gzip 中间件只对
# 显式声明支持 gzip 的请求压缩, 代理不声明, 拿到的一直是原样.
_PROXY_REQUEST_HEADERS = ("Range", "If-None-Match")


LOOKBOOK_DIR = WEB_DIR / "lookbook"


@pages_bp.route("/")
@pages_bp.route("/lookbook/")
def index():
    """首页: 完全体 lookbook (web/lookbook/index.html).

    原静态站保留在 /classic/ 作为备份, 后台 /admin 不变.
    """
    return send_from_directory(LOOKBOOK_DIR, "index.html")


@pages_bp.route("/classic/")
def classic_index():
    """旧版静态站入口 (保留备份, 不影响完全体)."""
    return send_from_directory(WEB_DIR, "index.html")


@pages_bp.route("/health")
def health():
    """页面层健康检查, 返回纯文本 ok."""
    return "ok", 200


def _proxy_headers(headers) -> dict:
    """从上游响应头里只取白名单里的项 (email.message.Message 兼容)."""
    return {name: headers[name] for name in _PROXY_RESPONSE_HEADERS
            if name in headers}


@pages_bp.route("/assets/<path:filename>", methods=["GET"])
def proxy_assets(filename):
    """GET /assets/*: 代理到 Go 媒体服务.

    Go 按媒体目录直接 serving (路径就是 web/assets 下的相对路径,
    所以去掉 /assets 前缀再转发); 流式回传, 状态码与缓存头透传.
    Go 返回 4xx/5xx 时同样透传状态码与响应体; Go 不可达时 502.
    """
    config = current_app.config["FUYUXI_CONFIG"]
    upstream_url = (
        f"{config.go_media_url}/{urllib.parse.quote(filename, safe='/')}"
    )
    upstream_headers = {
        name: request.headers[name]
        for name in _PROXY_REQUEST_HEADERS if name in request.headers
    }
    upstream_request = urllib.request.Request(
        upstream_url, headers=upstream_headers, method=request.method)
    try:
        upstream = urllib.request.urlopen(
            upstream_request, timeout=GO_PROXY_TIMEOUT_SECONDS)
    except urllib.error.HTTPError as exc:
        # Go 的 404/405/413 等: 透传状态码、响应体与缓存头.
        return Response(exc.read(), status=exc.code,
                        headers=_proxy_headers(exc.headers))
    except OSError:
        logger.warning("Go media proxy unreachable: %s", upstream_url)
        return error_response(502, "Media service unavailable")

    headers = _proxy_headers(upstream.headers)
    status = upstream.status

    def generate():
        try:
            while True:
                chunk = upstream.read(64 * 1024)
                if not chunk:
                    break
                yield chunk
        finally:
            upstream.close()

    return Response(stream_with_context(generate()), status=status,
                    headers=headers)
