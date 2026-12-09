"""fuyuxi JSON 接口 (Blueprint /api).

薄控制器: 只解析请求、调服务、返回统一信封.
业务逻辑在 backend/services, 错误统一走 backend/errors.ApiError.
接口全部返回统一结构 {"code": 0, "message": "ok", "data": ...},
错误时 code 为 HTTP 状态码, message 为简短说明, 永不返回堆栈.
作者: Xi (占位)
日期: 2026-12-08
"""

from flask import Blueprint, current_app, request

from .errors import ApiError, error_response, ok
from .services import (
    add_to_bag,
    check_go_media,
    clear_bag,
    delete_bag_item,
    get_craft_steps,
    get_dyes,
    get_looks,
    get_materials,
    list_bag,
)

api_bp = Blueprint("api", __name__)


@api_bp.route("/health", methods=["GET"])
def health():
    """GET /api/health: 服务健康检查 (含必选 Go 媒体服务).

    Go 服务不可达时返回 503, 不返回 ok.
    """
    config = current_app.config["FUYUXI_CONFIG"]
    go_ok, go_url = check_go_media(config)
    data = {"status": "ok" if go_ok else "degraded",
            "go_media": "ok" if go_ok else "down",
            "go_media_url": go_url}
    if not go_ok:
        return error_response(503, "Go media service unavailable", data)
    return ok(data)


@api_bp.route("/contact", methods=["GET"])
def get_contact_route():
    """GET /api/contact: 返回 WhatsApp 号码与 Telegram 用户名.

    均来自环境变量 (WHATSAPP_NUMBER / TELEGRAM_USERNAME), 未配置时
    为空字符串; 前端此时仍显示图标, 链接为占位 "#".
    """
    config = current_app.config["FUYUXI_CONFIG"]
    return ok({
        "whatsapp_number": config.whatsapp_number,
        "telegram_username": config.telegram_username,
    })


@api_bp.route("/looks", methods=["GET"])
def get_looks_route():
    """GET /api/looks: 返回已上架的造型及其换色、价格、尺码."""
    return ok(get_looks())


@api_bp.route("/materials", methods=["GET"])
def get_materials_route():
    """GET /api/materials: 返回 4 种面料."""
    return ok(get_materials())


@api_bp.route("/dyes", methods=["GET"])
def get_dyes_route():
    """GET /api/dyes: 返回 7 种天然染料."""
    return ok(get_dyes())


@api_bp.route("/craft", methods=["GET"])
def get_craft_route():
    """GET /api/craft: 返回 6 道工艺步骤."""
    return ok(get_craft_steps())


@api_bp.route("/bag", methods=["GET"])
def get_bag_route():
    """GET /api/bag: 返回数据库中的购物袋内容 (重启后仍在)."""
    return ok(list_bag())


@api_bp.route("/bag", methods=["POST"])
def add_to_bag_route():
    """POST /api/bag: 加入购物袋.

    请求体: {"look_id": str, "colourway": str, "size": str, "qty": int}.
    校验失败时服务层抛 ApiError(400), 统一转为 JSON 错误.
    """
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise ApiError(400, "Request body must be a JSON object.")
    return ok(add_to_bag(payload), "Added to bag.")


@api_bp.route("/bag/<int:item_id>", methods=["DELETE"])
def delete_bag_item_route(item_id):
    """DELETE /api/bag/<id>: 删除购物袋里的一条, 返回删除后的购物袋."""
    return ok(delete_bag_item(item_id), "Removed from bag.")


@api_bp.route("/bag", methods=["DELETE"])
def clear_bag_route():
    """DELETE /api/bag: 清空购物袋, 返回空列表."""
    return ok(clear_bag(), "Bag cleared.")
