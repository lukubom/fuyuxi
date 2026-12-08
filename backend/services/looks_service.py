"""fuyuxi 查询服务: 造型、面料、染料与工艺的只读查询.

从 SQLite 数据库读取, backend/data/* 只作种子来源, 不再被直接读取.
只读, 不做校验, 不碰请求对象.
作者: Xi (占位)
日期: 2026-12-08
"""

from ..db import get_db
from ..models import Colourway, CraftStep, Dye, Look, Material


def _load_look(row) -> dict:
    """把 looks 表的一行拼成接口形状 (含换色)."""
    db = get_db()
    colourways = db.execute(
        "SELECT name, image FROM colourways WHERE look_id = ? ORDER BY id",
        (row["id"],),
    ).fetchall()
    return Look.from_row(
        row,
        [Colourway(name=item["name"], image=item["image"]) for item in colourways],
    ).to_dict()


def get_looks() -> list:
    """返回 4 个造型及其换色、价格、尺码 (来自数据库)."""
    db = get_db()
    rows = db.execute("SELECT * FROM looks ORDER BY rowid").fetchall()
    return [_load_look(row) for row in rows]


def find_look(look_id) -> dict | None:
    """按 id 找造型, 找不到返回 None."""
    db = get_db()
    row = db.execute("SELECT * FROM looks WHERE id = ?", (look_id,)).fetchone()
    if row is None:
        return None
    return _load_look(row)


def get_materials() -> list:
    """返回 4 种面料 (来自数据库)."""
    db = get_db()
    rows = db.execute("SELECT * FROM materials ORDER BY rowid").fetchall()
    return [Material.from_row(row).to_dict() for row in rows]


def get_dyes() -> list:
    """返回 7 种天然染料 (来自数据库)."""
    db = get_db()
    rows = db.execute("SELECT * FROM dyes ORDER BY rowid").fetchall()
    return [Dye.from_row(row).to_dict() for row in rows]


def get_craft_steps() -> list:
    """返回 6 道工艺步骤 (来自数据库)."""
    db = get_db()
    rows = db.execute("SELECT * FROM craft_steps ORDER BY rowid").fetchall()
    return [CraftStep.from_row(row).to_dict() for row in rows]
