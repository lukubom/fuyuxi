"""fuyuxi JSON 接口 (Blueprint /api).

接口全部返回统一结构 {"code": 0, "message": "ok", "data": ...},
错误时 code 为 HTTP 状态码, message 为简短说明, 永不返回堆栈.
购物袋为内存存储 (无数据库), 服务重启后清空.
作者: Xi (占位)
日期: 2026-12-08
"""

import logging
import urllib.request

from flask import Blueprint, current_app, jsonify, request

from .config import GO_HEALTH_TIMEOUT_SECONDS
from .data import CRAFT_STEPS, DYES, LOOKS, MATERIALS

logger = logging.getLogger(__name__)

api_bp = Blueprint("api", __name__)


def _go_media_ok() -> tuple[bool, str]:
    """检查必选 Go 媒体服务是否可达, 返回 (是否正常, 服务地址)."""
    config = current_app.config["FUYUXI_CONFIG"]
    url = config.go_media_url
    try:
        with urllib.request.urlopen(f"{url}/healthz", timeout=GO_HEALTH_TIMEOUT_SECONDS) as response:
            return response.status == 200, url
    except OSError:
        return False, url

# 内存购物袋: {look_id: {"look_id": str, "colourway": str, "size": str, "qty": int}}
_BAG: dict[str, dict] = {}


def _ok(data, message: str = "ok"):
    """成功响应封装."""
    return jsonify({"code": 0, "message": message, "data": data}), 200


def _error(status: int, message: str):
    """错误响应封装."""
    return jsonify({"code": status, "message": message, "data": None}), status


@api_bp.route("/health", methods=["GET"])
def health():
    """GET /api/health: 服务健康检查 (含必选 Go 媒体服务).

    Go 服务不可达时返回 503, 不返回 ok.
    """
    go_ok, go_url = _go_media_ok()
    data = {"status": "ok" if go_ok else "degraded",
            "go_media": "ok" if go_ok else "down",
            "go_media_url": go_url}
    if not go_ok:
        return jsonify({"code": 503, "message": "Go media service unavailable",
                        "data": data}), 503
    return _ok(data)


@api_bp.route("/looks", methods=["GET"])
def get_looks():
    """GET /api/looks: 返回 4 个造型及其换色、价格、尺码."""
    return _ok(LOOKS)


@api_bp.route("/materials", methods=["GET"])
def get_materials():
    """GET /api/materials: 返回 4 种面料."""
    return _ok(MATERIALS)


@api_bp.route("/dyes", methods=["GET"])
def get_dyes():
    """GET /api/dyes: 返回 7 种天然染料."""
    return _ok(DYES)


@api_bp.route("/craft", methods=["GET"])
def get_craft():
    """GET /api/craft: 返回 6 道工艺步骤."""
    return _ok(CRAFT_STEPS)


@api_bp.route("/bag", methods=["GET"])
def get_bag():
    """GET /api/bag: 返回当前内存购物袋内容."""
    return _ok(list(_BAG.values()))


@api_bp.route("/bag", methods=["POST"])
def add_to_bag():
    """POST /api/bag: 加入购物袋.

    请求体: {"look_id": str, "colourway": str, "size": str, "qty": int}.
    校验 look_id / 尺码 / 数量, 非法输入返回 400.
    """
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return _error(400, "Request body must be a JSON object.")
    look_id = payload.get("look_id")
    size = payload.get("size", "M")
    colourway = payload.get("colourway", "Classic")
    qty = payload.get("qty", 1)

    look = next((item for item in LOOKS if item["id"] == look_id), None)
    if look is None:
        return _error(400, f"Unknown look_id: {look_id}.")
    if size not in look["sizes"]:
        return _error(400, f"Invalid size: {size}.")
    if not isinstance(qty, int) or qty < 1 or qty > 99:
        return _error(400, "qty must be an integer between 1 and 99.")

    key = f"{look_id}|{colourway}|{size}"
    entry = _BAG.get(key)
    if entry is None:
        entry = {"look_id": look_id, "colourway": colourway,
                 "size": size, "qty": 0, "price_usd": look["price_usd"]}
        _BAG[key] = entry
    entry["qty"] += qty
    logger.info("Bag add: %s x%d", key, qty)
    return _ok(list(_BAG.values()), "Added to bag.")
