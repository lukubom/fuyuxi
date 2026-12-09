"""fuyuxi 管理后台 (Blueprint, 无 url_prefix, 全路径手写).

页面: /admin、/admin/login、/admin/products/new、
/admin/products/<id>/edit —— 全部返回 web/admin.html (单页应用,
JS 按路径渲染列表 / 新建 / 编辑); /admin/login 返回 web/admin-login.html.
接口: /api/admin/* —— 全部返回统一 JSON 信封, 全部要求登录.

登录: 用户名/密码只从环境变量读 (ADMIN_USERNAME / ADMIN_PASSWORD,
见 backend/config.py), 代码与数据库里都没有; 成功后在 Flask
session (SECRET_KEY 签名) 里记一个标记, 失败只给通用提示,
不透露是用户名还是密码错. 未登录时页面重定向到 /admin/login,
接口返回 401 JSON.

防暴力破解: 同一 (IP, 用户名) 连续失败 5 次后锁定 15 分钟,
期间登录请求直接回通用错误, 不再校验密码.

CSRF: GET /admin/login、/admin (及后台其他单页入口) 下发非 HttpOnly
的 csrf_token cookie (前端 JS 读它, 写操作时随 X-CSRF-Token 头
回传); /api/admin/* 的 POST/PATCH/DELETE 校验头与 cookie 是否
一致, 不一致或缺失返回 403 JSON. 登录提交本身不校验 CSRF
(此时还没有可信的会话).

上传: POST /api/admin/upload, 只收 webp/jpg/jpeg/png, 单文件
上限 10 MB (应用层 MAX_CONTENT_LENGTH 先拦一道, 见 app.py),
文件名用 uuid 重命名后存到 web/assets/uploads/,
数据库只存相对路径 assets/uploads/<文件名>; 上传文件是运行时
数据, 不进 Git (见 .gitignore). 保存前验文件魔数, 扩展名与
实际内容不一致时拒绝.
作者: Xi (占位)
日期: 2026-12-09
"""

import hmac
import logging
import secrets
import time
import uuid
from pathlib import Path

from flask import (
    Blueprint,
    current_app,
    jsonify,
    redirect,
    request,
    send_from_directory,
    session,
    url_for,
)

from .config import (
    ADMIN_UPLOAD_DIR,
    ADMIN_UPLOAD_EXTENSIONS,
    ADMIN_UPLOAD_MAX_BYTES,
)
from .db import get_db
from .errors import ApiError, error_response, ok
from .services import (
    create_colourway,
    create_look,
    delete_colourway,
    delete_look,
    delete_region,
    get_look_admin,
    list_colourways,
    list_looks_admin,
    list_regions,
    replace_regions,
    set_look_status,
    update_colourway,
    update_look,
)

logger = logging.getLogger(__name__)

admin_bp = Blueprint("admin", __name__)
WEB_DIR = Path(__file__).resolve().parent.parent / "web"
UPLOAD_DIR = Path(__file__).resolve().parent.parent / ADMIN_UPLOAD_DIR
SESSION_KEY = "admin_authenticated"
CSRF_COOKIE = "csrf_token"
CSRF_HEADER = "X-CSRF-Token"

# 登录失败锁定: 同一 (IP, 用户名) 连续失败 5 次 -> 锁定 15 分钟.
MAX_FAILED_LOGINS = 5
LOGIN_LOCKOUT_SECONDS = 15 * 60
_FAILED_LOGIN_ATTEMPTS: dict[tuple[str, str], list[float]] = {}

# 文件魔数 (扩展名与内容必须一致才收):
# PNG: 8 字节; JPEG: 前 3 字节; WEBP: 前 4 字节 RIFF + 第 9-12 字节 WEBP.
_IMAGE_MAGIC = {
    "png": b"\x89PNG\r\n\x1a\n",
    "jpeg": b"\xff\xd8\xff",
    "webp": b"RIFF",
}


def _is_logged_in() -> bool:
    """session 里是否有登录标记."""
    return bool(session.get(SESSION_KEY))


def _set_csrf_cookie(response):
    """下发 CSRF cookie (前端 JS 要读, 所以非 HttpOnly).

    已有就不再重发: 单页应用一次加载后多次写操作共用同一个值.
    生产环境仅 HTTPS 传输 (Secure), 与 session cookie 一致.
    """
    if not request.cookies.get(CSRF_COOKIE):
        config = current_app.config["FUYUXI_CONFIG"]
        response.set_cookie(
            CSRF_COOKIE, secrets.token_urlsafe(32),
            samesite="Lax", path="/",
            secure=config.flask_env == "production",
        )
    return response


def _check_csrf() -> bool:
    """写操作时校验 X-CSRF-Token 头与 csrf_token cookie 是否一致."""
    token = request.headers.get(CSRF_HEADER, "")
    cookie = request.cookies.get(CSRF_COOKIE, "")
    if not token or not cookie:
        return False
    return hmac.compare_digest(token, cookie)


@admin_bp.before_request
def _require_admin_login():
    """除登录页与登录提交外, /admin/* 与 /api/admin/* 都要求登录.

    页面请求重定向到登录页, 接口请求返回 401 JSON.
    /api/admin/* 的写操作 (POST/PATCH/DELETE) 还要过 CSRF 校验,
    不一致或缺失返回 403 JSON.
    """
    if request.path in ("/admin/login", "/admin/logout"):
        return None
    if request.path.startswith("/api/admin/"):
        if not _is_logged_in():
            return jsonify({"code": 401, "message": "Login required.",
                            "data": None}), 401
        if request.method in ("POST", "PATCH", "DELETE"):
            if not _check_csrf():
                return jsonify({"code": 403,
                                "message": "Invalid CSRF token.",
                                "data": None}), 403
        return None
    if request.path.startswith("/admin"):
        if not _is_logged_in():
            return redirect(url_for("admin.login_page"))
    return None


def _login_attempt_key(username: str) -> tuple[str, str]:
    """暴力破解计数的键: (客户端 IP, 用户名)."""
    return (request.remote_addr or "unknown", username)


def _is_login_locked_out(key: tuple[str, str]) -> bool:
    """该 (IP, 用户名) 是否在锁定期内 (失败 5 次后锁定 15 分钟)."""
    attempts = _FAILED_LOGIN_ATTEMPTS.get(key, [])
    cutoff = time.monotonic() - LOGIN_LOCKOUT_SECONDS
    attempts = [when for when in attempts if when > cutoff]
    if attempts:
        _FAILED_LOGIN_ATTEMPTS[key] = attempts
    else:
        _FAILED_LOGIN_ATTEMPTS.pop(key, None)
    return len(attempts) >= MAX_FAILED_LOGINS


def _record_failed_login(key: tuple[str, str]) -> None:
    """记一次失败登录 (带时间戳, 供锁定窗口计数)."""
    _FAILED_LOGIN_ATTEMPTS.setdefault(key, []).append(time.monotonic())


def _clear_failed_logins(key: tuple[str, str]) -> None:
    """登录成功后清掉该 (IP, 用户名) 的失败计数."""
    _FAILED_LOGIN_ATTEMPTS.pop(key, None)


def _check_credentials(username: str, password: str) -> bool:
    """比对环境变量里的管理员账号 (恒时比较, 不透露哪边错).

    未配置 ADMIN_USERNAME / ADMIN_PASSWORD 时永远失败, 但仍要
    跑完两次 compare_digest (不提前返回, 免得用时差泄露配置状态).
    """
    config = current_app.config["FUYUXI_CONFIG"]
    username_ok = hmac.compare_digest(username, config.admin_username)
    password_ok = hmac.compare_digest(password, config.admin_password)
    if not config.admin_configured:
        return False
    return username_ok and password_ok


# ---- 登录页 ----

@admin_bp.route("/admin/login", methods=["GET"])
def login_page():
    """GET /admin/login: 登录页 (已登录则直接进列表)."""
    if _is_logged_in():
        return redirect(url_for("admin.admin_index"))
    return _set_csrf_cookie(send_from_directory(WEB_DIR, "admin-login.html"))


@admin_bp.route("/admin/login", methods=["POST"])
def login_submit():
    """POST /admin/login: 表单提交用户名与密码.

    成功: 先清空旧 session (防会话固定), 设登录标记, 跳到 /admin.
    失败: 回登录页 ?error=1, 只显示通用提示 "用户名或密码错误",
    不透露是用户名还是密码错, 也不透露账号是否配置.
    同一 (IP, 用户名) 连续失败 5 次后锁定 15 分钟, 期间直接回
    通用错误, 不再校验密码.
    """
    username = request.form.get("username", "")
    password = request.form.get("password", "")
    key = _login_attempt_key(username)
    if _is_login_locked_out(key):
        logger.warning("Admin login locked out: %s (user %r).",
                       key[0], username)
        return redirect(url_for("admin.login_page", error=1))
    if _check_credentials(username, password):
        _clear_failed_logins(key)
        session.clear()
        session.permanent = True
        session[SESSION_KEY] = True
        logger.info("Admin login succeeded from %s.", key[0])
        return redirect(url_for("admin.admin_index"))
    _record_failed_login(key)
    logger.warning("Admin login failed from %s (user %r).", key[0], username)
    return redirect(url_for("admin.login_page", error=1))


@admin_bp.route("/admin/logout", methods=["GET"])
def logout_page():
    """GET /admin/logout: 不退出, 只回登录页.

    退出必须是 POST (见 logout_submit): GET 退出会被浏览器预取、
    爬虫或外链 img 误触发. 直接访问本地址的用户只会被带回登录页,
    登录态原样保留.
    """
    return redirect(url_for("admin.login_page"))


@admin_bp.route("/admin/logout", methods=["POST"])
def logout_submit():
    """POST /admin/logout: 清整个 session, 回登录页."""
    session.clear()
    return redirect(url_for("admin.login_page"))


# ---- 后台页面 ----
# 后台只有一个入口: /admin -> /admin/lookbook (web/admin-lookbook.html)。
# 旧版后台 (web/admin.html, 管 looks/colourways/look_regions 三张旧表) 不再
# 挂导航, 文件与旧接口保留, 登录后仍可直接打开 /admin.html 作备份用。

@admin_bp.route("/admin", methods=["GET"])
def admin_index():
    """GET /admin: 跳到唯一的商品管理页."""
    return redirect(url_for("admin.admin_lookbook"))


@admin_bp.route("/admin/products/new", methods=["GET"])
def admin_new():
    """GET /admin/products/new: 旧版新建页 (保留备份)."""
    return _set_csrf_cookie(send_from_directory(WEB_DIR, "admin.html"))


@admin_bp.route("/admin/products/<look_id>/edit", methods=["GET"])
def admin_edit(look_id):  # noqa: ANN001, ANN202
    """GET /admin/products/<id>/edit: 旧版编辑页 (保留备份)."""
    return _set_csrf_cookie(send_from_directory(WEB_DIR, "admin.html"))


@admin_bp.route("/admin/lookbook", methods=["GET"])
def admin_lookbook():
    """GET /admin/lookbook: 商品管理页 (展品 / 定制选项 / 联系方式)."""
    return _set_csrf_cookie(send_from_directory(WEB_DIR, "admin-lookbook.html"))


# ---- 后台接口 ----

# ---- 完全体 lookbook 数据管理接口 ----
# 数据存在 lookbook_data 表的 JSON 列, 前端 /api/lookbook 读同一张表;
# 这里改完, 网站刷新即生效, 不用重建镜像/重启容器.


@admin_bp.route("/api/admin/lookbook", methods=["GET"])
def admin_list_lookbook_data():
    """GET /api/admin/lookbook: 列出所有数据块 (键/大小/更新时间)."""
    rows = get_db().execute(
        "SELECT `key`, JSON_LENGTH(payload) AS item_count, updated_at"
        " FROM lookbook_data ORDER BY `key`"
    ).fetchall()
    return ok([{
        "key": row["key"],
        "item_count": row["item_count"],
        "updated_at": row["updated_at"].isoformat() if row["updated_at"] else None,
    } for row in rows])


@admin_bp.route("/api/admin/lookbook/<key>", methods=["GET"])
def admin_get_lookbook_data(key):  # noqa: ANN001
    """GET /api/admin/lookbook/<key>: 取某数据块的 JSON."""
    import json
    row = get_db().execute(
        "SELECT payload FROM lookbook_data WHERE `key`=%s", (key,)
    ).fetchone()
    if not row:
        raise ApiError(404, "Data block not found.")
    payload = row["payload"]
    if isinstance(payload, str):
        payload = json.loads(payload)
    return ok({"key": key, "payload": payload})


@admin_bp.route("/api/admin/lookbook/<key>", methods=["PUT"])
def admin_put_lookbook_data(key):  # noqa: ANN001
    """PUT /api/admin/lookbook/<key>: 更新某数据块 (body 为 JSON 值).

    请求体直接是数据值 (数组/对象), 不含包装; 前端编辑框里粘贴 JSON.
    """
    import json
    payload = request.get_json(silent=True)
    if payload is None:
        raise ApiError(400, "Request body must be valid JSON.")
    db = get_db()
    exists = db.execute(
        "SELECT 1 FROM lookbook_data WHERE `key`=%s", (key,)
    ).fetchone()
    if not exists:
        raise ApiError(404, "Data block not found.")
    db.execute(
        "UPDATE lookbook_data SET payload=%s WHERE `key`=%s",
        (json.dumps(payload, ensure_ascii=False), key),
    )
    db.commit()
    return ok({"key": key, "updated": True}, "Lookbook data updated.")

def _json_body() -> dict:
    """取 JSON 请求体, 不是对象时报 400."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise ApiError(400, "Request body must be a JSON object.")
    return payload


@admin_bp.route("/api/admin/looks", methods=["GET"])
def admin_list_looks():
    """GET /api/admin/looks: 全部造型 (draft + published), 带数量."""
    return ok(list_looks_admin())


@admin_bp.route("/api/admin/looks", methods=["POST"])
def admin_create_look():
    """POST /api/admin/looks: 新建造型 (造型+换色+区域, 一个事务)."""
    return ok(create_look(_json_body()), "Look created.", 201)


@admin_bp.route("/api/admin/looks/<look_id>", methods=["GET"])
def admin_get_look(look_id):
    """GET /api/admin/looks/<id>: 造型详情 (含换色与区域)."""
    return ok(get_look_admin(look_id))


@admin_bp.route("/api/admin/looks/<look_id>", methods=["PATCH"])
def admin_update_look(look_id):
    """PATCH /api/admin/looks/<id>: 更新造型字段."""
    return ok(update_look(look_id, _json_body()), "Look updated.")


@admin_bp.route("/api/admin/looks/<look_id>", methods=["DELETE"])
def admin_delete_look(look_id):
    """DELETE /api/admin/looks/<id>: 删除造型 (外键级联)."""
    return ok(delete_look(look_id), "Look deleted.")


@admin_bp.route("/api/admin/looks/<look_id>/status", methods=["POST"])
def admin_set_status(look_id):
    """POST /api/admin/looks/<id>/status: 上架/下架 {"status": ...}."""
    return ok(set_look_status(look_id, _json_body()), "Status updated.")


@admin_bp.route("/api/admin/looks/<look_id>/colourways", methods=["GET"])
def admin_list_colourways(look_id):
    """GET /api/admin/looks/<id>/colourways: 换色列表."""
    return ok(list_colourways(look_id))


@admin_bp.route("/api/admin/looks/<look_id>/colourways", methods=["POST"])
def admin_create_colourway(look_id):
    """POST /api/admin/looks/<look_id>/colourways: 新配色."""
    return ok(create_colourway(look_id, _json_body()),
              "Colourway created.", 201)


@admin_bp.route("/api/admin/colourways/<int:colourway_id>",
                methods=["PATCH"])
def admin_update_colourway(colourway_id):
    """PATCH /api/admin/colourways/<id>: 更新换色名称/图片."""
    return ok(update_colourway(colourway_id, _json_body()),
              "Colourway updated.")


@admin_bp.route("/api/admin/colourways/<int:colourway_id>",
                methods=["DELETE"])
def admin_delete_colourway(colourway_id):
    """DELETE /api/admin/colourways/<id>: 删除换色 (区域级联)."""
    return ok(delete_colourway(colourway_id), "Colourway deleted.")


@admin_bp.route("/api/admin/looks/<look_id>/regions", methods=["GET"])
def admin_list_regions(look_id):
    """GET /api/admin/looks/<id>/regions: 圈选区域列表."""
    return ok(list_regions(look_id))


@admin_bp.route("/api/admin/looks/<look_id>/regions", methods=["POST"])
def admin_replace_regions(look_id):
    """POST /api/admin/looks/<id>/regions: 批量保存区域 (一次替换全部)."""
    return ok(replace_regions(look_id, _json_body()), "Regions saved.")


@admin_bp.route("/api/admin/regions/<int:region_id>", methods=["DELETE"])
def admin_delete_region(region_id):
    """DELETE /api/admin/regions/<id>: 删除单个区域."""
    return ok(delete_region(region_id), "Region deleted.")


def _sniff_image_kind(head: bytes) -> str | None:
    """按文件头魔数判断图片类型: png / jpeg / webp, 否则 None.

    WEBP 需 12 字节: 前 4 字节 RIFF, 第 9-12 字节 WEBP.
    """
    if head.startswith(_IMAGE_MAGIC["png"]):
        return "png"
    if head.startswith(_IMAGE_MAGIC["jpeg"]):
        return "jpeg"
    if len(head) >= 12 and head[:4] == _IMAGE_MAGIC["webp"] \
            and head[8:12] == b"WEBP":
        return "webp"
    return None


@admin_bp.route("/api/admin/upload", methods=["POST"])
def admin_upload():
    """POST /api/admin/upload: 上传一张图片 (multipart, 字段名 file).

    只收 webp/jpg/jpeg/png, 单文件上限 10 MB (应用层
    MAX_CONTENT_LENGTH 先拦超大请求体, 这里再验一次).
    先读文件头验魔数 (扩展名与实际内容必须一致), 再读剩余部分;
    文件名用 uuid 重命名 (防路径穿越与重名覆盖), 存到
    web/assets/uploads/, 返回数据库用的相对路径
    assets/uploads/<文件名>.
    """
    if "file" not in request.files:
        raise ApiError(400, "No file uploaded (field name must be 'file').")
    upload = request.files["file"]
    if not upload.filename:
        raise ApiError(400, "No file selected.")
    filename = upload.filename
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension not in ADMIN_UPLOAD_EXTENSIONS:
        raise ApiError(400, "Only webp, jpg, jpeg and png images are allowed.")
    # 先读 12 字节文件头验魔数: 扩展名与内容不一致时直接拒绝,
    # 不等整个文件读完、更不落盘.
    head = upload.read(12)
    if len(head) == 0:
        raise ApiError(400, "Uploaded file is empty.")
    kind = _sniff_image_kind(head)
    expected_kind = {"png": "png", "jpg": "jpeg", "jpeg": "jpeg",
                     "webp": "webp"}[extension]
    if kind is None or kind != expected_kind:
        raise ApiError(
            400, "File content does not match its extension "
                 f"(expected {expected_kind} image).")
    rest = upload.read(ADMIN_UPLOAD_MAX_BYTES + 1 - len(head))
    data = head + rest
    if len(data) > ADMIN_UPLOAD_MAX_BYTES:
        raise ApiError(400, "File is too large (max 10 MB).")
    safe_name = f"{uuid.uuid4().hex}.{extension}"
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    target = UPLOAD_DIR / safe_name
    target.write_bytes(data)
    logger.info("Admin uploaded image: %s (%d bytes)", safe_name, len(data))
    return ok({"path": f"assets/uploads/{safe_name}",
               "url": f"/assets/uploads/{safe_name}"},
              "Image uploaded.")


# ====================================================================
# 完全体 lookbook 商品后台 (/api/admin/lb/*)
# 数据在 lb_* 表; 前端页面是 web/admin-lookbook.html.
# 业务逻辑在 backend/lookbook_admin.py, 这里只做路由与 JSON 信封.
# ====================================================================
from . import lookbook_admin as lb  # noqa: E402


@admin_bp.route("/api/admin/lb/looks", methods=["GET"])
def lb_list_looks():
    """GET /api/admin/lb/looks: 商品列表 (含颜色数 / 热点数)."""
    return ok(lb.list_looks())


@admin_bp.route("/api/admin/lb/looks", methods=["POST"])
def lb_create_look():
    """POST /api/admin/lb/looks: 新建商品 (连带一个单品 + 第一个颜色)."""
    return ok(lb.create_look(_json_body()), "Look created.", 201)


@admin_bp.route("/api/admin/lb/looks/<int:look_id>", methods=["GET"])
def lb_get_look(look_id):
    """GET /api/admin/lb/looks/<id>: 商品详情 (单品 / 颜色 / 变体 / 热点 / 特征 / 选项)."""
    return ok(lb.get_look(look_id))


@admin_bp.route("/api/admin/lb/looks/<int:look_id>", methods=["PUT", "PATCH"])
def lb_update_look(look_id):
    """PUT /api/admin/lb/looks/<id>: 改商品基本信息."""
    return ok(lb.update_look(look_id, _json_body()), "Look updated.")


@admin_bp.route("/api/admin/lb/looks/<int:look_id>", methods=["DELETE"])
def lb_delete_look(look_id):
    """DELETE /api/admin/lb/looks/<id>: 删商品 (级联删单品 / 颜色 / 热点)."""
    return ok(lb.delete_look(look_id), "Look deleted.")


@admin_bp.route("/api/admin/lb/looks/<int:look_id>/items", methods=["POST"])
def lb_create_item(look_id):
    """POST /api/admin/lb/looks/<id>/items: 加单品."""
    return ok(lb.create_item(look_id, _json_body()), "Item created.", 201)


@admin_bp.route("/api/admin/lb/items/<int:item_id>", methods=["PUT", "PATCH"])
def lb_update_item(item_id):
    """PUT /api/admin/lb/items/<id>: 改单品."""
    return ok(lb.update_item(item_id, _json_body()), "Item updated.")


@admin_bp.route("/api/admin/lb/items/<int:item_id>", methods=["DELETE"])
def lb_delete_item(item_id):
    """DELETE /api/admin/lb/items/<id>: 删单品."""
    return ok(lb.delete_item(item_id), "Item deleted.")


@admin_bp.route("/api/admin/lb/items/<int:item_id>/colourways", methods=["POST"])
def lb_create_colourway(item_id):
    """POST /api/admin/lb/items/<id>/colourways: 给已有单品加颜色 (新模特图)."""
    return ok(lb.create_colourway(item_id, _json_body()), "Colourway created.", 201)


@admin_bp.route("/api/admin/lb/colourways/<int:cw_id>", methods=["PUT", "PATCH"])
def lb_update_colourway(cw_id):
    """PUT /api/admin/lb/colourways/<id>: 改颜色."""
    return ok(lb.update_colourway(cw_id, _json_body()), "Colourway updated.")


@admin_bp.route("/api/admin/lb/colourways/<int:cw_id>", methods=["DELETE"])
def lb_delete_colourway(cw_id):
    """DELETE /api/admin/lb/colourways/<id>: 删颜色 (最后一个不许删)."""
    return ok(lb.delete_colourway(cw_id), "Colourway deleted.")


@admin_bp.route("/api/admin/lb/colourways/<int:cw_id>/variants", methods=["POST"])
def lb_upsert_variant(cw_id):
    """POST /api/admin/lb/colourways/<id>/variants: 加 / 改变体 (无袖等)."""
    return ok(lb.upsert_variant(cw_id, _json_body()), "Variant saved.")


@admin_bp.route("/api/admin/lb/variants/<int:variant_id>", methods=["DELETE"])
def lb_delete_variant(variant_id):
    """DELETE /api/admin/lb/variants/<id>: 删变体."""
    return ok(lb.delete_variant(variant_id), "Variant deleted.")


@admin_bp.route("/api/admin/lb/looks/<int:look_id>/hotspots", methods=["POST"])
def lb_create_hotspot(look_id):
    """POST /api/admin/lb/looks/<id>/hotspots: 加热点 (圈选后调这个)."""
    return ok(lb.create_hotspot(look_id, _json_body()), "Hotspot created.", 201)


@admin_bp.route("/api/admin/lb/hotspots/<int:hotspot_id>", methods=["PUT", "PATCH"])
def lb_update_hotspot(hotspot_id):
    """PUT /api/admin/lb/hotspots/<id>: 改热点 (含拖动后的坐标)."""
    return ok(lb.update_hotspot(hotspot_id, _json_body()), "Hotspot updated.")


@admin_bp.route("/api/admin/lb/hotspots/<int:hotspot_id>", methods=["DELETE"])
def lb_delete_hotspot(hotspot_id):
    """DELETE /api/admin/lb/hotspots/<id>: 删热点."""
    return ok(lb.delete_hotspot(hotspot_id), "Hotspot deleted.")


@admin_bp.route("/api/admin/lb/looks/<int:look_id>/feats", methods=["POST"])
def lb_create_feat(look_id):
    """POST /api/admin/lb/looks/<id>/feats: 加特征标签."""
    return ok(lb.create_feat(look_id, _json_body()), "Feat created.", 201)


@admin_bp.route("/api/admin/lb/feats/<int:feat_id>", methods=["DELETE"])
def lb_delete_feat(feat_id):
    """DELETE /api/admin/lb/feats/<id>: 删特征标签."""
    return ok(lb.delete_feat(feat_id), "Feat deleted.")


@admin_bp.route("/api/admin/lb/options", methods=["GET"])
def lb_list_options():
    """GET /api/admin/lb/options: 定制选项字典."""
    return ok(lb.list_options())


@admin_bp.route("/api/admin/lb/options", methods=["POST"])
def lb_create_option():
    """POST /api/admin/lb/options: 新建定制选项 (如 花边 / 布料)."""
    return ok(lb.create_option(_json_body()), "Option created.", 201)


@admin_bp.route("/api/admin/lb/options/<int:option_id>", methods=["PUT", "PATCH"])
def lb_update_option(option_id):
    """PUT /api/admin/lb/options/<id>: 改定制选项."""
    return ok(lb.update_option(option_id, _json_body()), "Option updated.")


@admin_bp.route("/api/admin/lb/options/<int:option_id>", methods=["DELETE"])
def lb_delete_option(option_id):
    """DELETE /api/admin/lb/options/<id>: 删定制选项."""
    return ok(lb.delete_option(option_id), "Option deleted.")


@admin_bp.route("/api/admin/lb/colourways/<int:cw_id>/options", methods=["PUT"])
def lb_set_colourway_options(cw_id):
    """PUT /api/admin/lb/colourways/<id>/options: 整批设该颜色可用的选项."""
    return ok(lb.set_colourway_options(cw_id, _json_body()),
              "Colourway options updated.")


@admin_bp.route("/api/admin/lb/contact", methods=["GET"])
def lb_get_contact():
    """GET /api/admin/lb/contact: 联系方式."""
    return ok(lb.get_contact())


@admin_bp.route("/api/admin/lb/contact", methods=["PUT", "PATCH"])
def lb_update_contact():
    """PUT /api/admin/lb/contact: 改联系方式 (WhatsApp / Telegram)."""
    return ok(lb.update_contact(_json_body()), "Contact updated.")


@admin_bp.route("/api/admin/lb/upload", methods=["POST"])
def lb_upload_model_image():
    """POST /api/admin/lb/upload: 上传模特图到 web/lookbook/media/."""
    return ok(lb.upload_model_image(), "Image uploaded.")


@admin_bp.errorhandler(ApiError)
def _handle_admin_api_error(error: ApiError):
    """后台接口的业务错误也走统一 JSON 信封."""
    logger.warning("Admin ApiError %s: %s", error.status, error.message)
    return error_response(error.status, error.message, error.data)
