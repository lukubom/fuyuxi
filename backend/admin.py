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

上传: POST /api/admin/upload, 只收 webp/jpg/jpeg/png, 单文件
上限 10 MB, 文件名用 uuid 重命名后存到 web/assets/uploads/,
数据库只存相对路径 assets/uploads/<文件名>; 上传文件是运行时
数据, 不进 Git (见 .gitignore).
作者: Xi (占位)
日期: 2026-12-09
"""

import hmac
import logging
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


def _is_logged_in() -> bool:
    """session 里是否有登录标记."""
    return bool(session.get(SESSION_KEY))


@admin_bp.before_request
def _require_admin_login():
    """除登录页与登录提交外, /admin/* 与 /api/admin/* 都要求登录.

    页面请求重定向到登录页, 接口请求返回 401 JSON.
    """
    if request.path in ("/admin/login", "/admin/logout"):
        return None
    if request.path.startswith("/api/admin/"):
        if not _is_logged_in():
            return jsonify({"code": 401, "message": "Login required.",
                            "data": None}), 401
        return None
    if request.path.startswith("/admin"):
        if not _is_logged_in():
            return redirect(url_for("admin.login_page"))
    return None


def _check_credentials(username: str, password: str) -> bool:
    """比对环境变量里的管理员账号 (恒时比较, 不透露哪边错).

    未配置 ADMIN_USERNAME / ADMIN_PASSWORD 时永远失败.
    """
    config = current_app.config["FUYUXI_CONFIG"]
    if not config.admin_configured:
        return False
    username_ok = hmac.compare_digest(username, config.admin_username)
    password_ok = hmac.compare_digest(password, config.admin_password)
    return username_ok and password_ok


# ---- 登录页 ----

@admin_bp.route("/admin/login", methods=["GET"])
def login_page():
    """GET /admin/login: 登录页 (已登录则直接进列表)."""
    if _is_logged_in():
        return redirect(url_for("admin.admin_index"))
    return send_from_directory(WEB_DIR, "admin-login.html")


@admin_bp.route("/admin/login", methods=["POST"])
def login_submit():
    """POST /admin/login: 表单提交用户名与密码.

    成功: 设 session 标记, 跳到 /admin.
    失败: 回登录页 ?error=1, 只显示通用提示 "用户名或密码错误",
    不透露是用户名还是密码错, 也不透露账号是否配置.
    """
    username = request.form.get("username", "")
    password = request.form.get("password", "")
    if _check_credentials(username, password):
        session[SESSION_KEY] = True
        logger.info("Admin login succeeded.")
        return redirect(url_for("admin.admin_index"))
    logger.warning("Admin login failed.")
    return redirect(url_for("admin.login_page", error=1))


@admin_bp.route("/admin/logout", methods=["GET"])
def logout():
    """GET /admin/logout: 清 session, 回登录页."""
    session.pop(SESSION_KEY, None)
    return redirect(url_for("admin.login_page"))


# ---- 后台页面 (单页应用: 三个路由返回同一个 admin.html) ----

@admin_bp.route("/admin", methods=["GET"])
def admin_index():
    """GET /admin: 商品列表页."""
    return send_from_directory(WEB_DIR, "admin.html")


@admin_bp.route("/admin/products/new", methods=["GET"])
def admin_new():
    """GET /admin/products/new: 新建页 (二选一: 新配色 / 全新款型)."""
    return send_from_directory(WEB_DIR, "admin.html")


@admin_bp.route("/admin/products/<look_id>/edit", methods=["GET"])
def admin_edit(look_id):  # noqa: ANN001, ANN202
    """GET /admin/products/<id>/edit: 编辑页 (含圈选区域)."""
    return send_from_directory(WEB_DIR, "admin.html")


# ---- 后台接口 ----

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
    return ok(create_look(_json_body()), "Look created.")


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
    """POST /api/admin/looks/<id>/colourways: 新配色."""
    return ok(create_colourway(look_id, _json_body()), "Colourway created.")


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


@admin_bp.route("/api/admin/upload", methods=["POST"])
def admin_upload():
    """POST /api/admin/upload: 上传一张图片 (multipart, 字段名 file).

    只收 webp/jpg/jpeg/png, 单文件上限 10 MB. 文件名用 uuid
    重命名 (防路径穿越与重名覆盖), 存到 web/assets/uploads/,
    返回数据库用的相对路径 assets/uploads/<文件名>.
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
    # 先读进内存验大小 (10 MB 上限), 再落盘; 避免超大文件写磁盘.
    data = upload.read()
    if len(data) > ADMIN_UPLOAD_MAX_BYTES:
        raise ApiError(400, "File is too large (max 10 MB).")
    if len(data) == 0:
        raise ApiError(400, "Uploaded file is empty.")
    safe_name = f"{uuid.uuid4().hex}.{extension}"
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    target = UPLOAD_DIR / safe_name
    target.write_bytes(data)
    logger.info("Admin uploaded image: %s (%d bytes)", safe_name, len(data))
    return ok({"path": f"assets/uploads/{safe_name}",
               "url": f"/assets/uploads/{safe_name}"},
              "Image uploaded.")


@admin_bp.errorhandler(ApiError)
def _handle_admin_api_error(error: ApiError):
    """后台接口的业务错误也走统一 JSON 信封."""
    logger.warning("Admin ApiError %s: %s", error.status, error.message)
    return error_response(error.status, error.message, error.data)
