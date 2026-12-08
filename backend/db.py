"""fuyuxi 数据库层 (SQLite, Python 标准库 sqlite3, 零服务器).

职责: 每请求一个连接 (Flask g), 请求结束关闭;
建表 (不存在时) 与种子数据 (表空时才写入).
种子来源是 backend/seed/*, 数据模块本身不再被查询服务直接读取.
数据库文件永不提交 (.gitignore 已排除 *.db 与 /instance/).
作者: Xi (占位)
日期: 2026-12-08
"""

import logging
import sqlite3
from pathlib import Path

from flask import current_app, g

logger = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS looks (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    material TEXT NOT NULL,
    description TEXT NOT NULL,
    price_usd INTEGER NOT NULL,
    season TEXT NOT NULL,
    image TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS colourways (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    look_id TEXT NOT NULL REFERENCES looks(id),
    name TEXT NOT NULL,
    image TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS materials (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    image TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS dyes (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS craft_steps (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    step INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS bag_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    look_id TEXT NOT NULL,
    colourway TEXT NOT NULL,
    size TEXT NOT NULL,
    qty INTEGER NOT NULL,
    price_usd INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


def _connect(database_path):
    """打开一个 SQLite 连接, 行以字典方式访问."""
    if database_path == ":memory:":
        connection = sqlite3.connect(":memory:")
    else:
        path = Path(database_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(str(path))
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def get_db():
    """返回当前请求的数据库连接 (Flask g, 惰性创建).

    内存库 (:memory:) 在同一次应用内共享一个连接, 否则每请求
    一个新内存库会是空的; 文件库每请求一个连接, 请求结束关闭.
    """
    if "db" in g:
        return g.db
    config = current_app.config["FUYUXI_CONFIG"]
    if config.database_path == ":memory:":
        connection = current_app.extensions.setdefault(
            "fuyuxi_mem_db", _connect(":memory:")
        )
        g.db = connection
        g.db_shared = True
        return connection
    connection = _connect(config.database_path)
    g.db = connection
    return connection


def close_db(error=None):  # noqa: ANN001, ANN202
    """请求结束时关闭数据库连接 (共享内存库连接除外)."""
    connection = g.pop("db", None)
    shared = g.pop("db_shared", False)
    if connection is not None and not shared:
        connection.close()


def init_db() -> None:
    """建表 (不存在时才建), 可重复调用."""
    db = get_db()
    db.executescript(SCHEMA)
    db.commit()


def seed_db() -> dict:
    """表空时写入种子数据 (来自 backend/seed/*), 返回各表写入行数.

    种子只在表空时写一次, 重启不会重复插入.
    价格为占位价格 (USD), 待 Xi 确认真实售价后再改.
    """
    # 局部导入: 避免 db 与 data 层循环依赖.
    from .seed import CRAFT_STEPS, DYES, LOOKS, MATERIALS

    db = get_db()
    inserted = {"looks": 0, "materials": 0, "dyes": 0, "craft_steps": 0}
    if db.execute("SELECT COUNT(*) FROM looks").fetchone()[0] == 0:
        for look in LOOKS:
            db.execute(
                "INSERT INTO looks (id, name, material, description,"
                " price_usd, season, image) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (look["id"], look["name"], look["material"],
                 look["description"], look["price_usd"], look["season"],
                 look["image"]),
            )
            for colourway in look["colourways"]:
                db.execute(
                    "INSERT INTO colourways (look_id, name, image)"
                    " VALUES (?, ?, ?)",
                    (look["id"], colourway["name"], colourway["image"]),
                )
            inserted["looks"] += 1
    if db.execute("SELECT COUNT(*) FROM materials").fetchone()[0] == 0:
        for material in MATERIALS:
            db.execute(
                "INSERT INTO materials (id, name, description, image)"
                " VALUES (?, ?, ?, ?)",
                (material["id"], material["name"],
                 material["description"], material["image"]),
            )
            inserted["materials"] += 1
    if db.execute("SELECT COUNT(*) FROM dyes").fetchone()[0] == 0:
        for dye in DYES:
            db.execute(
                "INSERT INTO dyes (id, name) VALUES (?, ?)",
                (dye["id"], dye["name"]),
            )
            inserted["dyes"] += 1
    if db.execute("SELECT COUNT(*) FROM craft_steps").fetchone()[0] == 0:
        for step in CRAFT_STEPS:
            db.execute(
                "INSERT INTO craft_steps (id, name, step) VALUES (?, ?, ?)",
                (step["id"], step["name"], step["step"]),
            )
            inserted["craft_steps"] += 1
    db.commit()
    logger.info("seed_db: %s", inserted)
    return inserted
