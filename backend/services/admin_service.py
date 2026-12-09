"""fuyuxi 管理后台服务: 造型 / 换色 / 圈选区域的写操作.

只做商品相关, 数据库是唯一事实来源. 规则:
- 多表写入 (新建造型 + 换色 + 区域) 在一个事务里: 先全量校验,
  再依次 INSERT, 最后一次 commit; 任何一步出错就 rollback,
  绝不出现半边写入.
- 删除造型只删 looks 一行, 换色 / 区域 / 购物袋条目由数据库
  外键 ON DELETE CASCADE 级联删除 (见 backend/db.py).
- 上架/下架只改 looks.status: get_looks() 只返回 published,
  所以 draft 造型自动从网站 Looks 列表消失.
- 校验失败抛 ApiError(400), 由控制器层统一转为 JSON 信封.
作者: Xi (占位)
日期: 2026-12-09
"""

import logging
import re

import mysql.connector

from ..config import LOOK_SLUG_PATTERN
from ..db import get_db
from ..errors import ApiError

logger = logging.getLogger(__name__)

STATUSES = ("draft", "published")
MAX_PRICE_USD = 999999
MAX_REGIONS_PER_LOOK = 50

# looks 表字段 (按 backend/db.py 的实际列; 注意: 表里没有 sizes 列,
# 尺码是 backend/seed/common.py 的固定常量 S/M/L/XL, 由模型自动带出).
LOOK_FIELDS = ("name", "material", "description", "price_usd",
               "season", "image", "sort_order")


def _require_str(payload: dict, field: str, max_len: int) -> str:
    """取必填字符串字段: 缺失、非字符串或超长都报 400."""
    value = payload.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ApiError(400, f"Field '{field}' is required.")
    value = value.strip()
    if len(value) > max_len:
        raise ApiError(400, f"Field '{field}' is too long (max {max_len}).")
    return value


def _optional_str(payload: dict, field: str, max_len: int) -> str | None:
    """取可选字符串字段: 空串当作 None."""
    value = payload.get(field)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ApiError(400, f"Field '{field}' must be a string.")
    value = value.strip()
    if not value:
        return None
    if len(value) > max_len:
        raise ApiError(400, f"Field '{field}' is too long (max {max_len}).")
    return value


def _require_int(payload: dict, field: str, minimum: int, maximum: int) -> int:
    """取必填整数字段: 布尔值不算整数, 越界报 400."""
    value = payload.get(field)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ApiError(400, f"Field '{field}' must be an integer.")
    if value < minimum or value > maximum:
        raise ApiError(400, f"Field '{field}' must be between "
                            f"{minimum} and {maximum}.")
    return value


def _require_number(payload: dict, field: str) -> float:
    """取必填数字字段 (区域坐标用): 必须是 0-100 之间的数."""
    value = payload.get(field)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ApiError(400, f"Field '{field}' must be a number.")
    if value < 0 or value > 100:
        raise ApiError(400, f"Field '{field}' must be between 0 and 100.")
    return float(value)


def _validate_status(value) -> str:
    """status 只能是 draft / published."""
    if value not in STATUSES:
        raise ApiError(400, "Field 'status' must be 'draft' or 'published'.")
    return value


def _validate_slug(value) -> str:
    """造型 id 是 URL 共用的 slug: 小写字母、数字、连字符."""
    if not isinstance(value, str) or not re.match(LOOK_SLUG_PATTERN, value):
        raise ApiError(400, "Field 'id' must be a slug: lowercase letters, "
                            "digits and hyphens only.")
    return value


def _validate_look_fields(payload: dict, *, for_create: bool) -> dict:
    """校验造型字段, 返回清理后的字段字典 (只含白名单字段).

    season 列是 VARCHAR(32), 这里也只允许 32 字符 (不是 255).
    """
    cleaned = {}
    for field in ("name", "material", "description", "image"):
        max_len = 512 if field == "image" else 255
        if for_create or field in payload:
            cleaned[field] = _require_str(payload, field, max_len)
    if for_create or "season" in payload:
        cleaned["season"] = _require_str(payload, "season", 32)
    if for_create or "price_usd" in payload:
        cleaned["price_usd"] = _require_int(
            payload, "price_usd", 0, MAX_PRICE_USD)
    if "sort_order" in payload:
        cleaned["sort_order"] = _require_int(
            payload, "sort_order", -9999, 9999)
    return cleaned


def _validate_region(region: dict, look_id: str, colourway_ids: set,
                     colourway_tmp_ids: set | None = None) -> dict:
    """校验一个圈选区域, 返回清理后的字段字典.

    colourway_id 是已入库换色的整数 id (替换已有造型的区域时用);
    colourway_tmp_id 是新建造型时客户端给换色的临时字符串标识
    (与同请求 colourways[] 里的 tmp_id 对应, 入库后再换成真实 id).
    两者只能给一个.
    """
    if not isinstance(region, dict):
        raise ApiError(400, "Each region must be an object.")
    x = _require_number(region, "x")
    y = _require_number(region, "y")
    w = _require_number(region, "w")
    h = _require_number(region, "h")
    if w <= 0 or h <= 0:
        raise ApiError(400, "Region width and height must be above 0.")
    if x + w > 100 or y + h > 100:
        raise ApiError(400, "Region must stay inside the image (x+w<=100, "
                            "y+h<=100).")
    colourway_id = region.get("colourway_id")
    colourway_tmp_id = region.get("colourway_tmp_id")
    if colourway_id is not None and colourway_tmp_id is not None:
        raise ApiError(400, "Region must use either 'colourway_id' or "
                            "'colourway_tmp_id', not both.")
    if colourway_id is not None:
        if isinstance(colourway_id, bool) or not isinstance(colourway_id, int):
            raise ApiError(400, "Field 'colourway_id' must be an integer.")
        if colourway_id not in colourway_ids:
            raise ApiError(400, f"Unknown colourway_id: {colourway_id}.")
    if colourway_tmp_id is not None:
        if not isinstance(colourway_tmp_id, str) or not colourway_tmp_id:
            raise ApiError(400, "Field 'colourway_tmp_id' must be a string.")
        if colourway_tmp_ids is None or colourway_tmp_id not in colourway_tmp_ids:
            raise ApiError(400, f"Unknown colourway_tmp_id: {colourway_tmp_id}.")
    return {
        "look_id": look_id,
        "colourway_id": colourway_id,
        "colourway_tmp_id": colourway_tmp_id,
        "x": x, "y": y, "w": w, "h": h,
        "part": _require_str(region, "part", 64),
        "fabric": _require_str(region, "fabric", 255),
        "color": _require_str(region, "color", 64),
        "note": _optional_str(region, "note", 65535),
    }


def _validate_colourway(item: dict) -> dict:
    """校验一个换色, 返回清理后的字段字典.

    tmp_id 是客户端给的临时字符串标识 (可选): 新建造型时区域用
    colourway_tmp_id 引用它, 入库后换成真实自增 id; 不入库.
    """
    if not isinstance(item, dict):
        raise ApiError(400, "Each colourway must be an object.")
    tmp_id = item.get("tmp_id")
    if tmp_id is not None:
        if not isinstance(tmp_id, str) or not tmp_id.strip():
            raise ApiError(400, "Field 'tmp_id' must be a non-empty string.")
        if len(tmp_id) > 64:
            raise ApiError(400, "Field 'tmp_id' is too long (max 64).")
        tmp_id = tmp_id.strip()
    return {
        "name": _require_str(item, "name", 255),
        "image": _require_str(item, "image", 512),
        "tmp_id": tmp_id,
    }


def _row_to_region(row) -> dict:
    """look_regions 表的一行转接口形状."""
    return {
        "id": row["id"], "look_id": row["look_id"],
        "colourway_id": row["colourway_id"],
        "x": float(row["x"]), "y": float(row["y"]),
        "w": float(row["w"]), "h": float(row["h"]),
        "part": row["part"], "fabric": row["fabric"],
        "color": row["color"], "note": row["note"],
    }


def _row_to_colourway(row) -> dict:
    """colourways 表的一行转接口形状."""
    return {"id": row["id"], "look_id": row["look_id"],
            "name": row["name"], "image": row["image"]}


def _look_exists(db, look_id: str) -> bool:
    """造型是否存在 (存在性校验用, 不按 status 过滤)."""
    row = db.execute(
        "SELECT id FROM looks WHERE id = %s", (look_id,)).fetchone()
    return row is not None


def _colourway_ids_for_look(db, look_id: str) -> set:
    """某造型全部换色的 id 集合 (区域校验用)."""
    rows = db.execute(
        "SELECT id FROM colourways WHERE look_id = %s", (look_id,)).fetchall()
    return {row["id"] for row in rows}


def list_looks_admin() -> list:
    """后台造型列表: 全部状态 (draft + published), 带换色数与区域数."""
    db = get_db()
    rows = db.execute(
        "SELECT l.*, "
        "(SELECT COUNT(*) FROM colourways c WHERE c.look_id = l.id)"
        " AS colourway_count, "
        "(SELECT COUNT(*) FROM look_regions r WHERE r.look_id = l.id)"
        " AS region_count "
        "FROM looks l ORDER BY l.sort_order, l.id"
    ).fetchall()
    result = []
    for row in rows:
        item = {key: row[key] for key in (
            "id", "name", "material", "description", "price_usd",
            "season", "image", "sort_order", "status")}
        item["colourway_count"] = row["colourway_count"]
        item["region_count"] = row["region_count"]
        result.append(item)
    return result


def get_look_admin(look_id: str) -> dict:
    """后台造型详情: 造型 + 换色 (带 id) + 圈选区域."""
    db = get_db()
    row = db.execute("SELECT * FROM looks WHERE id = %s", (look_id,)).fetchone()
    if row is None:
        raise ApiError(404, f"Unknown look_id: {look_id}.")
    item = {key: row[key] for key in (
        "id", "name", "material", "description", "price_usd",
        "season", "image", "sort_order", "status")}
    colourways = db.execute(
        "SELECT * FROM colourways WHERE look_id = %s ORDER BY id",
        (look_id,)).fetchall()
    item["colourways"] = [_row_to_colourway(r) for r in colourways]
    regions = db.execute(
        "SELECT * FROM look_regions WHERE look_id = %s ORDER BY id",
        (look_id,)).fetchall()
    item["regions"] = [_row_to_region(r) for r in regions]
    return item


def create_look(payload: dict) -> dict:
    """新建造型 (全新款型): 造型 + 换色 + 区域, 一个事务一起写入.

    请求体: 造型字段 + 可选 colourways[] / regions[].
    换色可带 tmp_id (客户端临时标识), 区域用 colourway_tmp_id
    引用它; 先插换色拿到真实 id, 再按映射插区域.
    先全量校验, 再依次 INSERT, 最后一次 commit; 任何一步失败
    都 rollback, 不留半边写入. 已有同 id 造型时报 409.
    默认 status='draft' (需手动发布后才出现在网站上).
    """
    if not isinstance(payload, dict):
        raise ApiError(400, "Request body must be a JSON object.")
    look_id = _validate_slug(payload.get("id"))
    fields = _validate_look_fields(payload, for_create=True)
    status = _validate_status(payload.get("status", "draft"))
    raw_colourways = payload.get("colourways", [])
    raw_regions = payload.get("regions", [])
    if not isinstance(raw_colourways, list):
        raise ApiError(400, "Field 'colourways' must be a list.")
    if not isinstance(raw_regions, list):
        raise ApiError(400, "Field 'regions' must be a list.")
    if len(raw_regions) > MAX_REGIONS_PER_LOOK:
        raise ApiError(400, f"At most {MAX_REGIONS_PER_LOOK} regions.")
    colourways = [_validate_colourway(item) for item in raw_colourways]
    tmp_ids = [item["tmp_id"] for item in colourways if item["tmp_id"]]
    if len(set(tmp_ids)) != len(tmp_ids):
        raise ApiError(400, "Colourway 'tmp_id' values must be unique.")
    regions = [_validate_region(item, look_id, set(), set(tmp_ids))
               for item in raw_regions]

    db = get_db()
    if _look_exists(db, look_id):
        raise ApiError(409, f"Look id already exists: {look_id}.")
    try:
        db.execute(
            "INSERT INTO looks (id, name, material, description,"
            " price_usd, season, image, sort_order, status)"
            " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (look_id, fields["name"], fields["material"],
             fields["description"], fields["price_usd"], fields["season"],
             fields["image"], fields.get("sort_order", 0), status),
        )
        tmp_id_to_real_id = {}
        for item in colourways:
            cursor = db.execute(
                "INSERT INTO colourways (look_id, name, image)"
                " VALUES (%s, %s, %s)",
                (look_id, item["name"], item["image"]),
            )
            if item["tmp_id"]:
                tmp_id_to_real_id[item["tmp_id"]] = cursor.lastrowid
        for region in regions:
            colourway_id = region["colourway_id"]
            if region["colourway_tmp_id"] is not None:
                colourway_id = tmp_id_to_real_id[region["colourway_tmp_id"]]
            db.execute(
                "INSERT INTO look_regions (look_id, colourway_id, x, y, w, h,"
                " part, fabric, color, note)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (look_id, colourway_id, region["x"], region["y"],
                 region["w"], region["h"], region["part"], region["fabric"],
                 region["color"], region["note"]),
            )
        db.commit()
    except ApiError:
        db.rollback()
        raise
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.exception("create_look failed, rolled back: %s", look_id)
        # 数据库内部错误不回客户端: 只记日志, 给通用提示.
        # 并发下撞上已存在的 id (唯一键冲突) 时按 409 处理.
        if isinstance(exc, mysql.connector.IntegrityError):
            raise ApiError(409,
                           f"Look id already exists: {look_id}.") from exc
        raise ApiError(400, "Failed to create look.") from exc
    logger.info("Admin created look %s (colourways=%d, regions=%d)",
                look_id, len(colourways), len(regions))
    return get_look_admin(look_id)


def update_look(look_id: str, payload: dict) -> dict:
    """更新造型字段 (不改 id); status 也可随 PATCH 一起改.

    状态另有专用接口 POST /api/admin/looks/<id>/status, 两处都行.
    """
    if not isinstance(payload, dict):
        raise ApiError(400, "Request body must be a JSON object.")
    fields = _validate_look_fields(payload, for_create=False)
    if "status" in payload:
        fields["status"] = _validate_status(payload["status"])
    if not fields:
        raise ApiError(
            400,
            "No updatable field provided. To change status, use "
            "POST /api/admin/looks/<id>/status.")
    db = get_db()
    if not _look_exists(db, look_id):
        raise ApiError(404, f"Unknown look_id: {look_id}.")
    assignments = ", ".join(f"{key} = %s" for key in fields)
    values = list(fields.values()) + [look_id]
    try:
        db.execute(f"UPDATE looks SET {assignments} WHERE id = %s", values)
        db.commit()
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.exception("update_look failed, rolled back: %s", look_id)
        raise ApiError(400, "Failed to update look.") from exc
    logger.info("Admin updated look %s: %s", look_id, sorted(fields))
    return get_look_admin(look_id)


def set_look_status(look_id: str, payload: dict) -> dict:
    """上架 / 下架: 只改 status.

    published -> 网站 /api/looks 可见; draft -> 网站不显示.
    """
    if not isinstance(payload, dict):
        raise ApiError(400, "Request body must be a JSON object.")
    status = _validate_status(payload.get("status"))
    db = get_db()
    if not _look_exists(db, look_id):
        raise ApiError(404, f"Unknown look_id: {look_id}.")
    db.execute(
        "UPDATE looks SET status = %s WHERE id = %s", (status, look_id))
    db.commit()
    logger.info("Admin set look %s status=%s", look_id, status)
    return get_look_admin(look_id)


def delete_look(look_id: str) -> dict:
    """删除造型: 只删 looks 一行.

    换色、圈选区域、购物袋条目由数据库外键 ON DELETE CASCADE
    级联删除, 前端与购物袋里不会残留.
    """
    db = get_db()
    if not _look_exists(db, look_id):
        raise ApiError(404, f"Unknown look_id: {look_id}.")
    db.execute("DELETE FROM looks WHERE id = %s", (look_id,))
    db.commit()
    logger.info("Admin deleted look %s (cascade: colourways/regions/bag)",
                look_id)
    return {"id": look_id, "deleted": True}


def list_colourways(look_id: str) -> list:
    """某造型的换色列表."""
    db = get_db()
    if not _look_exists(db, look_id):
        raise ApiError(404, f"Unknown look_id: {look_id}.")
    rows = db.execute(
        "SELECT * FROM colourways WHERE look_id = %s ORDER BY id",
        (look_id,)).fetchall()
    return [_row_to_colourway(row) for row in rows]


def create_colourway(look_id: str, payload: dict) -> dict:
    """新配色: 给已有造型加一个换色 (名称 + 图片)."""
    if not isinstance(payload, dict):
        raise ApiError(400, "Request body must be a JSON object.")
    item = _validate_colourway(payload)
    db = get_db()
    if not _look_exists(db, look_id):
        raise ApiError(404, f"Unknown look_id: {look_id}.")
    cursor = db.execute(
        "INSERT INTO colourways (look_id, name, image) VALUES (%s, %s, %s)",
        (look_id, item["name"], item["image"]),
    )
    colourway_id = cursor.lastrowid
    db.commit()
    logger.info("Admin added colourway %s to look %s",
                item["name"], look_id)
    row = db.execute(
        "SELECT * FROM colourways WHERE id = %s", (colourway_id,)).fetchone()
    return _row_to_colourway(row)


def update_colourway(colourway_id: int, payload: dict) -> dict:
    """更新换色名称 / 图片."""
    if not isinstance(payload, dict):
        raise ApiError(400, "Request body must be a JSON object.")
    fields = {}
    if "name" in payload:
        fields["name"] = _require_str(payload, "name", 255)
    if "image" in payload:
        fields["image"] = _require_str(payload, "image", 512)
    if not fields:
        raise ApiError(400, "No updatable field provided.")
    db = get_db()
    row = db.execute(
        "SELECT * FROM colourways WHERE id = %s", (colourway_id,)).fetchone()
    if row is None:
        raise ApiError(404, f"Unknown colourway id: {colourway_id}.")
    assignments = ", ".join(f"{key} = %s" for key in fields)
    values = list(fields.values()) + [colourway_id]
    try:
        db.execute(f"UPDATE colourways SET {assignments} WHERE id = %s", values)
        db.commit()
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.exception("update_colourway failed, rolled back: %s",
                         colourway_id)
        raise ApiError(400, "Failed to update colourway.") from exc
    row = db.execute(
        "SELECT * FROM colourways WHERE id = %s", (colourway_id,)).fetchone()
    if row is None:
        raise ApiError(404, f"Unknown colourway id: {colourway_id}.")
    return _row_to_colourway(row)


def delete_colourway(colourway_id: int) -> dict:
    """删除换色: 属于它的圈选区域由外键级联删除."""
    db = get_db()
    row = db.execute(
        "SELECT id FROM colourways WHERE id = %s", (colourway_id,)).fetchone()
    if row is None:
        raise ApiError(404, f"Unknown colourway id: {colourway_id}.")
    db.execute("DELETE FROM colourways WHERE id = %s", (colourway_id,))
    db.commit()
    logger.info("Admin deleted colourway %s", colourway_id)
    return {"id": colourway_id, "deleted": True}


def list_regions(look_id: str) -> list:
    """某造型的圈选区域列表."""
    db = get_db()
    if not _look_exists(db, look_id):
        raise ApiError(404, f"Unknown look_id: {look_id}.")
    rows = db.execute(
        "SELECT * FROM look_regions WHERE look_id = %s ORDER BY id",
        (look_id,)).fetchall()
    return [_row_to_region(row) for row in rows]


def replace_regions(look_id: str, payload: dict) -> list:
    """批量保存圈选区域: 一次请求替换该造型的全部区域.

    先全量校验, 再在一个事务里 DELETE 旧区域 + INSERT 新区域,
    一次 commit; 校验失败或写入失败时旧区域原样保留.
    """
    if not isinstance(payload, dict):
        raise ApiError(400, "Request body must be a JSON object.")
    raw_regions = payload.get("regions")
    if not isinstance(raw_regions, list):
        raise ApiError(400, "Field 'regions' must be a list.")
    if len(raw_regions) > MAX_REGIONS_PER_LOOK:
        raise ApiError(400, f"At most {MAX_REGIONS_PER_LOOK} regions.")
    db = get_db()
    if not _look_exists(db, look_id):
        raise ApiError(404, f"Unknown look_id: {look_id}.")
    colourway_ids = _colourway_ids_for_look(db, look_id)
    regions = [_validate_region(item, look_id, colourway_ids)
               for item in raw_regions]
    try:
        db.execute("DELETE FROM look_regions WHERE look_id = %s", (look_id,))
        for region in regions:
            db.execute(
                "INSERT INTO look_regions (look_id, colourway_id, x, y, w, h,"
                " part, fabric, color, note)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (look_id, region["colourway_id"], region["x"], region["y"],
                 region["w"], region["h"], region["part"], region["fabric"],
                 region["color"], region["note"]),
            )
        db.commit()
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.exception("replace_regions failed, rolled back: %s", look_id)
        raise ApiError(400, "Failed to save regions.") from exc
    logger.info("Admin replaced regions for look %s (%d regions)",
                look_id, len(regions))
    return list_regions(look_id)


def delete_region(region_id: int) -> dict:
    """删除单个圈选区域."""
    db = get_db()
    row = db.execute(
        "SELECT id FROM look_regions WHERE id = %s", (region_id,)).fetchone()
    if row is None:
        raise ApiError(404, f"Unknown region id: {region_id}.")
    db.execute("DELETE FROM look_regions WHERE id = %s", (region_id,))
    db.commit()
    return {"id": region_id, "deleted": True}
