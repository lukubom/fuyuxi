"""fuyuxi 查询服务: 造型、面料、染料与工艺的只读查询.

从 MySQL 数据库读取, backend/seed/* 只作种子来源, 不再被直接读取.
只读, 不做校验, 不碰请求对象.
作者: Xi (占位)
日期: 2026-12-09
"""

from ..db import get_db
from ..models import Colourway, CraftStep, Dye, Look, Material


def _load_look(row, colourways) -> dict:
    """把 looks 表的一行拼成接口形状 (含调用方传入的换色)."""
    return Look.from_row(
        row,
        [Colourway(name=item["name"], image=item["image"])
         for item in colourways],
    ).to_dict()


def _load_looks(rows) -> list:
    """批量拼造型列表: 换色一次查出 (WHERE look_id IN ...), 不逐个查."""
    if not rows:
        return []
    db = get_db()
    look_ids = [row["id"] for row in rows]
    placeholders = ", ".join(["%s"] * len(look_ids))
    colourway_rows = db.execute(
        "SELECT look_id, name, image FROM colourways"
        f" WHERE look_id IN ({placeholders}) ORDER BY id",
        look_ids,
    ).fetchall()
    by_look: dict[str, list] = {look_id: [] for look_id in look_ids}
    for item in colourway_rows:
        by_look[item["look_id"]].append(item)
    return [_load_look(row, by_look[row["id"]]) for row in rows]


def get_looks() -> list:
    """返回已上架的造型及其换色、价格、尺码 (来自数据库, 按种子顺序).

    只返回 status='published' 的造型: 管理后台把造型设为 draft
    后, 它就不再出现在网站列表里 (数据库是唯一事实来源).
    """
    db = get_db()
    rows = db.execute(
        "SELECT * FROM looks WHERE status = 'published' ORDER BY sort_order, id"
    ).fetchall()
    return _load_looks(rows)


def find_look(look_id, published_only: bool = False) -> dict | None:
    """按 id 找造型, 找不到返回 None.

    published_only=True 时只返回已上架的造型 (购物袋校验用:
    草稿不能买). 默认不过滤 status, 只校验造型存在与否.
    """
    db = get_db()
    sql = "SELECT * FROM looks WHERE id = %s"
    if published_only:
        sql += " AND status = 'published'"
    row = db.execute(sql, (look_id,)).fetchone()
    if row is None:
        return None
    colourways = db.execute(
        "SELECT name, image FROM colourways WHERE look_id = %s ORDER BY id",
        (look_id,),
    ).fetchall()
    return _load_look(row, colourways)


def get_materials() -> list:
    """返回 4 种面料 (来自数据库, 按种子顺序)."""
    db = get_db()
    rows = db.execute("SELECT * FROM materials ORDER BY sort_order, id").fetchall()
    return [Material.from_row(row).to_dict() for row in rows]


def get_dyes() -> list:
    """返回 7 种天然染料 (来自数据库, 按种子顺序)."""
    db = get_db()
    rows = db.execute("SELECT * FROM dyes ORDER BY sort_order, id").fetchall()
    return [Dye.from_row(row).to_dict() for row in rows]


def get_craft_steps() -> list:
    """返回 6 道工艺步骤 (来自数据库, 按种子顺序)."""
    db = get_db()
    rows = db.execute("SELECT * FROM craft_steps ORDER BY sort_order, id").fetchall()
    return [CraftStep.from_row(row).to_dict() for row in rows]
