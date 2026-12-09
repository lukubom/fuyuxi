"""fuyuxi 购物袋服务: 数据库购物袋的校验与增改.

购物袋存在 MySQL bag_items 表中, 服务重启后仍在.
非法输入抛 ApiError(400), 由控制器层的统一错误处理转为 JSON.
草稿造型不能加入购物袋; 已在袋中的条目如所属造型后来被下架,
list_bag() 会把它标 available=False (行保留、可删除, 前端合计
时排除它).
作者: Xi (占位)
日期: 2026-12-09
"""

import logging

from ..db import get_db
from ..errors import ApiError
from ..models import BagItem
from .looks_service import find_look

logger = logging.getLogger(__name__)

MAX_QTY_PER_LINE = 99


def list_bag() -> list:
    """返回数据库中的购物袋内容 (含 id 与 available).

    所属造型为 draft 的条目标 available=False: 行保留 (用户能
    看到、能删), 但前端合计时要排除它.
    """
    db = get_db()
    rows = db.execute(
        "SELECT b.*, l.status AS look_status FROM bag_items b"
        " LEFT JOIN looks l ON l.id = b.look_id ORDER BY b.id"
    ).fetchall()
    items = []
    for row in rows:
        item = BagItem.from_row(row)
        item.available = row["look_status"] == "published"
        items.append(item.to_dict())
    return items


def add_to_bag(payload: dict) -> list:
    """加入购物袋, 返回加入后的购物袋内容.

    请求体: {"look_id": str, "colourway": str, "size": str, "qty": int}.
    校验 look_id (必须已上架) / 换色 (必须是该造型的真实换色) /
    尺码 / 数量, 非法输入抛 ApiError(400).
    同一款、同色、同码合并数量 (合计不超 99), 合并时刷新单价为
    当前售价, 写入数据库并提交.
    """
    if not isinstance(payload, dict):
        raise ApiError(400, "Request body must be a JSON object.")
    look_id = payload.get("look_id")
    size = payload.get("size", "M")
    colourway = payload.get("colourway", "Classic")
    qty = payload.get("qty", 1)

    look = find_look(look_id, published_only=True)
    if look is None:
        raise ApiError(400, f"Unknown look_id: {look_id}.")
    if size not in look["sizes"]:
        raise ApiError(400, f"Invalid size: {size}.")
    colourway_names = {item["name"] for item in look["colourways"]}
    if not isinstance(colourway, str) or colourway not in colourway_names:
        raise ApiError(400, f"Invalid colourway: {colourway}.")
    if (isinstance(qty, bool) or not isinstance(qty, int)
            or qty < 1 or qty > MAX_QTY_PER_LINE):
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
        if row["qty"] + qty > MAX_QTY_PER_LINE:
            raise ApiError(
                400,
                f"Quantity would exceed the limit of {MAX_QTY_PER_LINE} "
                f"for this item (already {row['qty']} in bag).")
        db.execute(
            "UPDATE bag_items SET qty = qty + %s, price_usd = %s WHERE id = %s",
            (qty, look["price_usd"], row["id"]),
        )
    db.commit()
    logger.info("Bag add: %s|%s|%s x%d", look_id, colourway, size, qty)
    return list_bag()


def delete_bag_item(item_id: int) -> list:
    """删除购物袋里的一条, 返回删除后的购物袋内容 (不存在报 404)."""
    db = get_db()
    row = db.execute(
        "SELECT id FROM bag_items WHERE id = %s", (item_id,)).fetchone()
    if row is None:
        raise ApiError(404, f"Unknown bag item id: {item_id}.")
    db.execute("DELETE FROM bag_items WHERE id = %s", (item_id,))
    db.commit()
    logger.info("Bag item deleted: %s", item_id)
    return list_bag()


def clear_bag() -> list:
    """清空数据库中的购物袋, 返回空列表 (供测试与管理调用)."""
    db = get_db()
    db.execute("DELETE FROM bag_items")
    db.commit()
    logger.info("Bag cleared.")
    return []
