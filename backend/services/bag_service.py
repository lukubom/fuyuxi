"""fuyuxi 购物袋服务: 数据库购物袋的校验与增改.

购物袋存在 MySQL bag_items 表中, 服务重启后仍在.
非法输入抛 ApiError(400), 由控制器层的统一错误处理转为 JSON.
作者: Xi (占位)
日期: 2026-12-09
"""

import logging

from ..db import get_db
from ..errors import ApiError
from ..models import BagItem
from .looks_service import find_look

logger = logging.getLogger(__name__)


def list_bag() -> list:
    """返回数据库中的购物袋内容 (接口形状与原来一致)."""
    db = get_db()
    rows = db.execute("SELECT * FROM bag_items ORDER BY id").fetchall()
    return [BagItem.from_row(row).to_dict() for row in rows]


def add_to_bag(payload: dict) -> list:
    """加入购物袋, 返回加入后的购物袋内容.

    请求体: {"look_id": str, "colourway": str, "size": str, "qty": int}.
    校验 look_id / 尺码 / 数量, 非法输入抛 ApiError(400).
    同一款、同色、同码合并数量, 写入数据库并提交.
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

    db = get_db()
    row = db.execute(
        "SELECT id, qty FROM bag_items"
        " WHERE look_id = %s AND colourway = %s AND size = %s",
        (look_id, colourway, size),
    ).fetchone()
    if row is None:
        db.execute(
            "INSERT INTO bag_items (look_id, colourway, size, qty, price_usd)"
            " VALUES (%s, %s, %s, %s, %s)",
            (look_id, colourway, size, qty, look["price_usd"]),
        )
    else:
        db.execute(
            "UPDATE bag_items SET qty = qty + %s WHERE id = %s",
            (qty, row["id"]),
        )
    db.commit()
    logger.info("Bag add: %s|%s|%s x%d", look_id, colourway, size, qty)
    return list_bag()


def clear_bag() -> list:
    """清空数据库中的购物袋, 返回空列表 (供测试与管理调用)."""
    db = get_db()
    db.execute("DELETE FROM bag_items")
    db.commit()
    logger.info("Bag cleared.")
    return []
