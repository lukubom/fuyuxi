"""fuyuxi 购物袋服务: 内存购物袋的校验与增改.

购物袋为内存存储 (无数据库), 服务重启后清空.
非法输入抛 ApiError(400), 由控制器层的统一错误处理转为 JSON.
作者: Xi (占位)
日期: 2026-12-08
"""

import logging

from ..errors import ApiError
from .looks_service import find_look

logger = logging.getLogger(__name__)

# 内存购物袋: {key: {"look_id": str, "colourway": str, "size": str, "qty": int, ...}}
_BAG: dict[str, dict] = {}


def list_bag() -> list:
    """返回当前内存购物袋内容."""
    return list(_BAG.values())


def add_to_bag(payload: dict) -> list:
    """加入购物袋, 返回加入后的购物袋内容.

    请求体: {"look_id": str, "colourway": str, "size": str, "qty": int}.
    校验 look_id / 尺码 / 数量, 非法输入抛 ApiError(400).
    """
    if not isinstance(payload, dict):
        raise ApiError(400, "Request body must be a JSON object.")
    look_id = payload.get("look_id")
    size = payload.get("size", "M")
    colourway = payload.get("colourway", "Classic")
    qty = payload.get("qty", 1)

    look = find_look(look_id)
    if look is None:
        raise ApiError(400, f"Unknown look_id: {look_id}.")
    if size not in look["sizes"]:
        raise ApiError(400, f"Invalid size: {size}.")
    if not isinstance(qty, int) or qty < 1 or qty > 99:
        raise ApiError(400, "qty must be an integer between 1 and 99.")

    key = f"{look_id}|{colourway}|{size}"
    entry = _BAG.get(key)
    if entry is None:
        entry = {"look_id": look_id, "colourway": colourway,
                 "size": size, "qty": 0, "price_usd": look["price_usd"]}
        _BAG[key] = entry
    entry["qty"] += qty
    logger.info("Bag add: %s x%d", key, qty)
    return list(_BAG.values())
