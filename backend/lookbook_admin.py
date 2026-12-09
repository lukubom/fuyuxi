"""完全体 lookbook 商品的后台接口 (lb_* 表的 CRUD).

页面: /admin/lookbook -> web/admin-lookbook.html
接口: /api/admin/lb/*  —— 全部要求登录, 写操作过 CSRF (见 admin.py 的钩子)。

结构:
  GET    /api/admin/lb/looks                     商品列表 (含颜色数 / 热点数)
  POST   /api/admin/lb/looks                     新建商品 (连带一个单品 + 第一个颜色)
  GET    /api/admin/lb/looks/<id>                商品详情 (单品 / 颜色 / 变体 / 热点 / 特征 / 选项)
  PUT    /api/admin/lb/looks/<id>                改商品基本信息
  DELETE /api/admin/lb/looks/<id>                删商品 (级联删单品 / 颜色 / 热点)
  POST   /api/admin/lb/looks/<id>/items          加单品
  PUT    /api/admin/lb/items/<id>                改单品
  DELETE /api/admin/lb/items/<id>                删单品
  POST   /api/admin/lb/items/<id>/colourways     加颜色 (上传新模特图后调这个)
  PUT    /api/admin/lb/colourways/<id>           改颜色
  DELETE /api/admin/lb/colourways/<id>           删颜色
  POST   /api/admin/lb/colourways/<id>/variants  加 / 改变体 (无袖等)
  PUT    /api/admin/lb/variants/<id>
  DELETE /api/admin/lb/variants/<id>
  POST   /api/admin/lb/looks/<id>/hotspots       加热点 (圈选后调这个)
  PUT    /api/admin/lb/hotspots/<id>
  DELETE /api/admin/lb/hotspots/<id>
  POST   /api/admin/lb/looks/<id>/feats          加特征标签
  DELETE /api/admin/lb/feats/<id>
  GET    /api/admin/lb/options                   定制选项字典
  POST   /api/admin/lb/options                   新建选项
  PUT    /api/admin/lb/options/<id>
  DELETE /api/admin/lb/options/<id>
  PUT    /api/admin/lb/colourways/<id>/options   设该颜色可用的选项 (含各自的加价 / 位置)
  GET    /api/admin/lb/contact                   联系方式
  PUT    /api/admin/lb/contact                   改联系方式
  POST   /api/admin/lb/upload                    上传模特图 (存 web/lookbook/media/)
"""

from __future__ import annotations

import json
import logging
import uuid
from pathlib import Path

from flask import request

from .db import get_db
from .errors import ApiError, ok

logger = logging.getLogger(__name__)

# 模特图存这里 (和 lookbook 的其它图片同目录, 前端直接按 /lookbook/media/ 引用)
MEDIA_DIR = Path(__file__).resolve().parent.parent / "web" / "lookbook" / "media"
ALLOWED_EXT = {"png", "jpg", "jpeg", "webp"}
MAX_BYTES = 10 * 1024 * 1024


# ------------------------------------------------------------------ 工具


def _body() -> dict:
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise ApiError(400, "Request body must be a JSON object.")
    return payload


def _num(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _str(value, default=""):
    return default if value is None else str(value)


def _opt(value):
    """空字符串 / None 统一成 None (写可空列用)."""
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _tech(value):
    """JSON 列可能是 str 或已解析对象; 统一成 list."""
    if value is None:
        return []
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return []
    return value if isinstance(value, list) else []


def _need(row, what):
    if row is None:
        raise ApiError(404, f"{what} not found.")
    return row


def _box_from(payload, prefix="box"):
    """box 可能是 [x1,y1,x2,y2] 数组或四个独立字段; 都返回四元组或 None."""
    if isinstance(payload.get(prefix), (list, tuple)) and len(payload[prefix]) == 4:
        vals = [_num(v) for v in payload[prefix]]
    else:
        keys = [prefix + "_x1", prefix + "_y1", prefix + "_x2", prefix + "_y2"]
        if not any(k in payload for k in keys):
            return None
        vals = [_num(payload.get(k)) for k in keys]
    if all(v == 0 for v in vals):
        return None
    return vals


def _dim_from(payload):
    w, h = payload.get("dim_w"), payload.get("dim_h")
    if w in (None, "") or h in (None, ""):
        return None, None
    try:
        return int(w), int(h)
    except (TypeError, ValueError):
        return None, None


def _sniff(head: bytes):
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    return None


# ------------------------------------------------------------------ 商品


def list_looks():
    db = get_db()
    rows = db.execute(
        "SELECT l.*,"
        " (SELECT COUNT(*) FROM lb_items i WHERE i.look_id=l.id) AS item_count,"
        " (SELECT COUNT(*) FROM lb_colourways c JOIN lb_items i ON i.id=c.item_id"
        "  WHERE i.look_id=l.id) AS colourway_count,"
        " (SELECT COUNT(*) FROM lb_hotspots h WHERE h.look_id=l.id) AS hotspot_count"
        " FROM lb_looks l ORDER BY l.sort_order, l.id"
    ).fetchall()
    out = []
    for r in rows:
        item = db.execute(
            "SELECT id, code, name, price, fabric FROM lb_items"
            " WHERE look_id=%s ORDER BY sort_order, id LIMIT 1", (r["id"],)
        ).fetchone()
        colourways = db.execute(
            "SELECT c.id, c.name, c.swatch, c.image, c.sort_order"
            " FROM lb_colourways c JOIN lb_items i ON i.id=c.item_id"
            " WHERE i.look_id=%s ORDER BY c.sort_order, c.id", (r["id"],)
        ).fetchall()
        out.append({
            "id": r["id"], "slug": r["slug"], "collab": r["collab"],
            "name_a": r["name_a"], "name_b": r["name_b"],
            "season": r["season"], "pose": r["pose"],
            "base_image": r["base_image"], "status": r["status"],
            "sort_order": r["sort_order"],
            "item_count": r["item_count"], "colourway_count": r["colourway_count"],
            "hotspot_count": r["hotspot_count"],
            "item": None if item is None else {
                "id": item["id"], "code": item["code"], "name": item["name"],
                "price": float(item["price"] or 0), "fabric": item["fabric"],
            },
            "colourways": [{
                "id": c["id"], "name": c["name"], "swatch": c["swatch"],
                "image": c["image"], "sort_order": c["sort_order"],
            } for c in colourways],
        })
    return out


def get_look(look_id: int):
    db = get_db()
    look = _need(db.execute(
        "SELECT * FROM lb_looks WHERE id=%s", (look_id,)
    ).fetchone(), "Look")

    items = db.execute(
        "SELECT * FROM lb_items WHERE look_id=%s ORDER BY sort_order, id",
        (look_id,),
    ).fetchall()

    out_items = []
    for item in items:
        cws = db.execute(
            "SELECT * FROM lb_colourways WHERE item_id=%s ORDER BY sort_order, id",
            (item["id"],),
        ).fetchall()
        out_cws = []
        for cw in cws:
            variants = db.execute(
                "SELECT * FROM lb_variants WHERE colourway_id=%s ORDER BY id",
                (cw["id"],),
            ).fetchall()
            opts = db.execute(
                "SELECT co.*, o.opt_key FROM lb_colourway_options co"
                " JOIN lb_options o ON o.id=co.option_id"
                " WHERE co.colourway_id=%s ORDER BY co.sort_order, o.sort_order",
                (cw["id"],),
            ).fetchall()
            out_cws.append({
                **{k: cw[k] for k in cw if k not in ("created_at", "updated_at")},
                "variants": [{k: v[k] for k in v
                              if k not in ("created_at", "updated_at")}
                             for v in variants],
                "options": [{
                    "option_id": o["option_id"], "opt_key": o["opt_key"],
                    "label": o["label"], "note": o["note"],
                    "delta": float(o["delta"] or 0),
                    "fx": float(o["fx"]), "fy": float(o["fy"]),
                    "fz": float(o["fz"]), "sort_order": o["sort_order"],
                } for o in opts],
            })
        out_items.append({
            **{k: item[k] for k in item
               if k not in ("created_at", "updated_at")},
            "price": float(item["price"] or 0),
            "colourways": out_cws,
        })

    hotspots = db.execute(
        "SELECT h.*, o.opt_key FROM lb_hotspots h"
        " LEFT JOIN lb_options o ON o.id=h.option_id"
        " WHERE h.look_id=%s"
        " ORDER BY h.colourway_id IS NULL DESC, h.colourway_id,"
        " h.variant_key IS NULL DESC, h.variant_key, h.sort_order, h.id",
        (look_id,),
    ).fetchall()
    feats = db.execute(
        "SELECT * FROM lb_feats WHERE look_id=%s"
        " ORDER BY colourway_id IS NULL DESC, colourway_id,"
        " variant_key IS NULL DESC, variant_key, sort_order, id",
        (look_id,),
    ).fetchall()

    return {
        **{k: look[k] for k in look if k not in ("created_at", "updated_at")},
        "items": out_items,
        "hotspots": [{**{k: h[k] for k in h
                         if k not in ("created_at", "updated_at")},
                      "tech": _tech(h["tech"]),
                      "x": float(h["x"]), "y": float(h["y"]),
                      "z": float(h["z"])} for h in hotspots],
        "feats": [{k: f[k] for k in f if k not in ("created_at", "updated_at")}
                  for f in feats],
    }


def create_look(payload: dict):
    db = get_db()
    collab = _str(payload.get("collab")).strip()
    if not collab:
        raise ApiError(400, "collab is required.")
    slug = _str(payload.get("slug")).strip() or collab.lower()
    slug = "".join(c if c.isalnum() else "-" for c in slug).strip("-")
    if not slug:
        raise ApiError(400, "slug must contain letters or digits.")
    if db.execute("SELECT 1 FROM lb_looks WHERE slug=%s", (slug,)).fetchone():
        raise ApiError(400, f"slug '{slug}' already exists.")
    box = _box_from(payload) or [0.1, 0.07, 0.9, 0.94]
    dw, dh = _dim_from(payload)
    nxt = db.execute(
        "SELECT COALESCE(MAX(sort_order), -1) + 1 AS n FROM lb_looks"
    ).fetchone()["n"]
    cur = db.execute(
        "INSERT INTO lb_looks (slug, collab, name_a, name_b, season, pose,"
        " base_image, dim_w, dim_h, box_x1, box_y1, box_x2, box_y2,"
        " sort_order, status)"
        " VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
        (slug, collab, _str(payload.get("name_a")), _str(payload.get("name_b")),
         _str(payload.get("season"), "SS27"), _str(payload.get("pose"), "front"),
         _str(payload.get("base_image")), dw, dh,
         box[0], box[1], box[2], box[3], nxt,
         _str(payload.get("status"), "published")),
    )
    look_id = cur.lastrowid
    # 新商品至少要有一个单品, 否则前台拿不到东西
    cur = db.execute(
        "INSERT INTO lb_items (look_id, code, name, price, fabric, colour,"
        " tag, `desc`, comp, x, y, z, side, sort_order)"
        " VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,0)",
        (look_id, _str(payload.get("code")), _str(payload.get("item_name"),
                                                   collab + " Gown"),
         _num(payload.get("price")), _str(payload.get("fabric")),
         _str(payload.get("colour")), _opt(payload.get("tag")),
         _opt(payload.get("desc")), _opt(payload.get("comp")),
         0.5, 0.32, 2.6, "right"),
    )
    item_id = cur.lastrowid
    # 第一个颜色也必须建: 前台按颜色索引取状态数据 (cw_data), 一个颜色都
    # 没有的商品会让整个前台页面报错。第一个颜色直接用刚上传的模特图。
    db.execute(
        "INSERT INTO lb_colourways (item_id, sort_order, name, swatch, image,"
        " dim_w, dim_h, box_x1, box_y1, box_x2, box_y2)"
        " VALUES (%s,0,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
        (item_id,
         _str(payload.get("colour_name")).strip()
         or _str(payload.get("colour")).strip() or "Default",
         _str(payload.get("swatch"), "#888888"),
         _str(payload.get("base_image")), dw, dh,
         box[0], box[1], box[2], box[3]),
    )
    db.commit()
    logger.info("lb_looks created: id=%s slug=%s", look_id, slug)
    return get_look(look_id)


def update_look(look_id: int, payload: dict):
    db = get_db()
    _need(db.execute("SELECT id FROM lb_looks WHERE id=%s", (look_id,)).fetchone(),
          "Look")
    fields, params = [], []
    for col in ("collab", "name_a", "name_b", "season", "pose", "base_image",
                "status"):
        if col in payload:
            fields.append(f"{col}=%s")
            params.append(_str(payload[col]))
    if "sort_order" in payload:
        fields.append("sort_order=%s")
        params.append(int(_num(payload["sort_order"])))
    if any(k in payload for k in ("dim_w", "dim_h")):
        dw, dh = _dim_from(payload)
        fields += ["dim_w=%s", "dim_h=%s"]
        params += [dw, dh]
    box = _box_from(payload)
    if box is not None:
        fields += ["box_x1=%s", "box_y1=%s", "box_x2=%s", "box_y2=%s"]
        params += box
    if not fields:
        raise ApiError(400, "No fields to update.")
    params.append(look_id)
    db.execute(f"UPDATE lb_looks SET {', '.join(fields)} WHERE id=%s",
               tuple(params))
    db.commit()
    return get_look(look_id)


def delete_look(look_id: int):
    db = get_db()
    _need(db.execute("SELECT id FROM lb_looks WHERE id=%s", (look_id,)).fetchone(),
          "Look")
    db.execute("DELETE FROM lb_looks WHERE id=%s", (look_id,))
    db.commit()
    return {"deleted": look_id}


# ------------------------------------------------------------------ 单品


def create_item(look_id: int, payload: dict):
    db = get_db()
    _need(db.execute("SELECT id FROM lb_looks WHERE id=%s", (look_id,)).fetchone(),
          "Look")
    name = _str(payload.get("name")).strip()
    if not name:
        raise ApiError(400, "name is required.")
    nxt = db.execute(
        "SELECT COALESCE(MAX(sort_order), -1) + 1 AS n FROM lb_items"
        " WHERE look_id=%s", (look_id,)
    ).fetchone()["n"]
    cur = db.execute(
        "INSERT INTO lb_items (look_id, code, name, price, fabric, colour,"
        " tag, `desc`, comp, x, y, z, side, sort_order)"
        " VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
        (look_id, _str(payload.get("code")), name, _num(payload.get("price")),
         _str(payload.get("fabric")), _str(payload.get("colour")),
         _opt(payload.get("tag")), _opt(payload.get("desc")),
         _opt(payload.get("comp")), _num(payload.get("x"), 0.5),
         _num(payload.get("y"), 0.32), _num(payload.get("z"), 2.6),
         _str(payload.get("side"), "right"), nxt),
    )
    db.commit()
    return get_look(look_id)


def update_item(item_id: int, payload: dict):
    db = get_db()
    item = _need(db.execute("SELECT * FROM lb_items WHERE id=%s", (item_id,)).fetchone(),
                 "Item")
    fields, params = [], []
    for col in ("code", "name", "fabric", "colour", "side"):
        if col in payload:
            fields.append(f"{col}=%s")
            params.append(_str(payload[col]))
    for col in ("tag", "desc", "comp"):
        if col in payload:
            fields.append(f"`{col}`=%s")
            params.append(_opt(payload[col]))
    for col in ("price", "x", "y", "z"):
        if col in payload:
            fields.append(f"{col}=%s")
            params.append(_num(payload[col]))
    if "sort_order" in payload:
        fields.append("sort_order=%s")
        params.append(int(_num(payload["sort_order"])))
    if not fields:
        raise ApiError(400, "No fields to update.")
    params.append(item_id)
    db.execute(f"UPDATE lb_items SET {', '.join(fields)} WHERE id=%s",
               tuple(params))
    db.commit()
    return get_look(item["look_id"])


def delete_item(item_id: int):
    db = get_db()
    item = _need(db.execute("SELECT * FROM lb_items WHERE id=%s", (item_id,)).fetchone(),
                 "Item")
    db.execute("DELETE FROM lb_items WHERE id=%s", (item_id,))
    db.commit()
    return get_look(item["look_id"])


# ------------------------------------------------------------------ 颜色


def create_colourway(item_id: int, payload: dict):
    db = get_db()
    item = _need(db.execute("SELECT * FROM lb_items WHERE id=%s", (item_id,)).fetchone(),
                 "Item")
    name = _str(payload.get("name")).strip()
    if not name:
        raise ApiError(400, "name is required.")
    nxt = db.execute(
        "SELECT COALESCE(MAX(sort_order), -1) + 1 AS n FROM lb_colourways"
        " WHERE item_id=%s", (item_id,)
    ).fetchone()["n"]
    box = _box_from(payload)
    dw, dh = _dim_from(payload)
    cur = db.execute(
        "INSERT INTO lb_colourways (item_id, sort_order, name, swatch, image,"
        " dim_w, dim_h, box_x1, box_y1, box_x2, box_y2, `desc`, tagline)"
        " VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
        (item_id, nxt, name, _str(payload.get("swatch"), "#888888"),
         _str(payload.get("image")), dw, dh,
         box[0] if box else None, box[1] if box else None,
         box[2] if box else None, box[3] if box else None,
         _opt(payload.get("desc")), _opt(payload.get("tagline"))),
    )
    cw_id = cur.lastrowid
    # 新颜色默认沿用第一个颜色的选项 (后台可再改)
    first = db.execute(
        "SELECT id FROM lb_colourways WHERE item_id=%s AND id<>%s"
        " ORDER BY sort_order, id LIMIT 1", (item_id, cw_id)
    ).fetchone()
    if first:
        db.execute(
            "INSERT IGNORE INTO lb_colourway_options"
            " (colourway_id, option_id, sort_order, label, note, delta,"
            " fx, fy, fz)"
            " SELECT %s, option_id, sort_order, label, note, delta, fx, fy, fz"
            " FROM lb_colourway_options WHERE colourway_id=%s",
            (cw_id, first["id"]),
        )
    db.commit()
    logger.info("lb_colourways created: id=%s item=%s name=%s", cw_id, item_id, name)
    return get_look(item["look_id"])


def update_colourway(cw_id: int, payload: dict):
    db = get_db()
    cw = _need(db.execute("SELECT * FROM lb_colourways WHERE id=%s", (cw_id,)).fetchone(),
               "Colourway")
    item = db.execute("SELECT look_id FROM lb_items WHERE id=%s",
                      (cw["item_id"],)).fetchone()
    fields, params = [], []
    for col in ("name", "swatch", "image"):
        if col in payload:
            fields.append(f"{col}=%s")
            params.append(_str(payload[col]))
    for col in ("desc", "tagline"):
        if col in payload:
            fields.append(f"`{col}`=%s")
            params.append(_opt(payload[col]))
    if "sort_order" in payload:
        fields.append("sort_order=%s")
        params.append(int(_num(payload["sort_order"])))
    if any(k in payload for k in ("dim_w", "dim_h")):
        dw, dh = _dim_from(payload)
        fields += ["dim_w=%s", "dim_h=%s"]
        params += [dw, dh]
    box = _box_from(payload)
    if box is not None:
        fields += ["box_x1=%s", "box_y1=%s", "box_x2=%s", "box_y2=%s"]
        params += box
    if not fields:
        raise ApiError(400, "No fields to update.")
    params.append(cw_id)
    db.execute(f"UPDATE lb_colourways SET {', '.join(fields)} WHERE id=%s",
               tuple(params))
    db.commit()
    return get_look(item["look_id"])


def delete_colourway(cw_id: int):
    db = get_db()
    cw = _need(db.execute("SELECT * FROM lb_colourways WHERE id=%s", (cw_id,)).fetchone(),
               "Colourway")
    left = db.execute(
        "SELECT COUNT(*) AS n FROM lb_colourways WHERE item_id=%s AND id<>%s",
        (cw["item_id"], cw_id),
    ).fetchone()["n"]
    if left == 0:
        raise ApiError(400, "Cannot delete the last colourway of an item.")
    db.execute("DELETE FROM lb_colourways WHERE id=%s", (cw_id,))
    db.commit()
    item = db.execute("SELECT look_id FROM lb_items WHERE id=%s",
                      (cw["item_id"],)).fetchone()
    return get_look(item["look_id"]) if item else {"deleted": cw_id}


# ------------------------------------------------------------------ 变体


def upsert_variant(cw_id: int, payload: dict):
    """变体按 (colourway, variant_key) 唯一, 存在就改, 不存在就建."""
    db = get_db()
    cw = _need(db.execute("SELECT * FROM lb_colourways WHERE id=%s", (cw_id,)).fetchone(),
               "Colourway")
    item = db.execute("SELECT look_id FROM lb_items WHERE id=%s",
                      (cw["item_id"],)).fetchone()
    key = _str(payload.get("variant_key"), "s").strip() or "s"
    box = _box_from(payload)
    dw, dh = _dim_from(payload)
    existing = db.execute(
        "SELECT id FROM lb_variants WHERE colourway_id=%s AND variant_key=%s",
        (cw_id, key),
    ).fetchone()
    if existing:
        fields, params = [], []
        for col in ("image",):
            if col in payload:
                fields.append(f"{col}=%s")
                params.append(_str(payload[col]))
        for col in ("desc", "tagline"):
            if col in payload:
                fields.append(f"`{col}`=%s")
                params.append(_opt(payload[col]))
        if any(k in payload for k in ("dim_w", "dim_h")):
            fields += ["dim_w=%s", "dim_h=%s"]
            params += [dw, dh]
        if box is not None:
            fields += ["box_x1=%s", "box_y1=%s", "box_x2=%s", "box_y2=%s"]
            params += box
        if fields:
            params.append(existing["id"])
            db.execute(
                f"UPDATE lb_variants SET {', '.join(fields)} WHERE id=%s",
                tuple(params))
    else:
        db.execute(
            "INSERT INTO lb_variants (colourway_id, variant_key, image,"
            " dim_w, dim_h, box_x1, box_y1, box_x2, box_y2, `desc`, tagline)"
            " VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (cw_id, key, _str(payload.get("image")), dw, dh,
             box[0] if box else None, box[1] if box else None,
             box[2] if box else None, box[3] if box else None,
             _opt(payload.get("desc")), _opt(payload.get("tagline"))),
        )
    db.commit()
    return get_look(item["look_id"])


def delete_variant(variant_id: int):
    db = get_db()
    v = _need(db.execute("SELECT * FROM lb_variants WHERE id=%s", (variant_id,)).fetchone(),
              "Variant")
    cw = db.execute("SELECT item_id FROM lb_colourways WHERE id=%s",
                    (v["colourway_id"],)).fetchone()
    db.execute("DELETE FROM lb_variants WHERE id=%s", (variant_id,))
    db.commit()
    item = db.execute("SELECT look_id FROM lb_items WHERE id=%s",
                      (cw["item_id"],)).fetchone()
    return get_look(item["look_id"])


# ------------------------------------------------------------------ 热点


def create_hotspot(look_id: int, payload: dict):
    db = get_db()
    _need(db.execute("SELECT id FROM lb_looks WHERE id=%s", (look_id,)).fetchone(),
          "Look")
    label = _str(payload.get("label")).strip()
    if not label:
        raise ApiError(400, "label is required.")
    cw_id = payload.get("colourway_id")
    cw_id = int(cw_id) if cw_id not in (None, "", 0, "0") else None
    variant_key = _opt(payload.get("variant_key"))
    nxt = db.execute(
        "SELECT COALESCE(MAX(sort_order), -1) + 1 AS n FROM lb_hotspots"
        " WHERE look_id=%s AND (colourway_id<=>%s) AND (variant_key<=>%s)",
        (look_id, cw_id, variant_key),
    ).fetchone()["n"]
    option_id = payload.get("option_id")
    option_id = int(option_id) if option_id not in (None, "", 0, "0") else None
    tech = payload.get("tech")
    if isinstance(tech, str):
        tech = [t.strip() for t in tech.split(",") if t.strip()]
    db.execute(
        "INSERT INTO lb_hotspots (look_id, colourway_id, variant_key, sort_order,"
        " zone, label, note, tech, option_id, side, x, y, z)"
        " VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
        (look_id, cw_id, variant_key, nxt, _str(payload.get("zone")), label,
         _opt(payload.get("note")),
         json.dumps(tech or [], ensure_ascii=False), option_id,
         _str(payload.get("side"), "left"), _num(payload.get("x"), 0.5),
         _num(payload.get("y"), 0.5), _num(payload.get("z"), 3)),
    )
    db.commit()
    return get_look(look_id)


def update_hotspot(hotspot_id: int, payload: dict):
    db = get_db()
    h = _need(db.execute("SELECT * FROM lb_hotspots WHERE id=%s", (hotspot_id,)).fetchone(),
              "Hotspot")
    fields, params = [], []
    for col in ("zone", "label", "side"):
        if col in payload:
            fields.append(f"{col}=%s")
            params.append(_str(payload[col]))
    if "note" in payload:
        fields.append("note=%s")
        params.append(_opt(payload["note"]))
    for col in ("x", "y", "z"):
        if col in payload:
            fields.append(f"{col}=%s")
            params.append(_num(payload[col]))
    if "sort_order" in payload:
        fields.append("sort_order=%s")
        params.append(int(_num(payload["sort_order"])))
    if "colourway_id" in payload:
        v = payload["colourway_id"]
        fields.append("colourway_id=%s")
        params.append(int(v) if v not in (None, "", 0, "0") else None)
    if "variant_key" in payload:
        fields.append("variant_key=%s")
        params.append(_opt(payload["variant_key"]))
    if "option_id" in payload:
        v = payload["option_id"]
        fields.append("option_id=%s")
        params.append(int(v) if v not in (None, "", 0, "0") else None)
    if "tech" in payload:
        tech = payload["tech"]
        if isinstance(tech, str):
            tech = [t.strip() for t in tech.split(",") if t.strip()]
            fields.append("tech=%s")
        params.append(json.dumps(tech or [], ensure_ascii=False))
    if not fields:
        raise ApiError(400, "No fields to update.")
    params.append(hotspot_id)
    db.execute(f"UPDATE lb_hotspots SET {', '.join(fields)} WHERE id=%s",
               tuple(params))
    db.commit()
    return get_look(h["look_id"])


def delete_hotspot(hotspot_id: int):
    db = get_db()
    h = _need(db.execute("SELECT * FROM lb_hotspots WHERE id=%s", (hotspot_id,)).fetchone(),
              "Hotspot")
    db.execute("DELETE FROM lb_hotspots WHERE id=%s", (hotspot_id,))
    db.commit()
    return get_look(h["look_id"])


# ------------------------------------------------------------------ 特征


def create_feat(look_id: int, payload: dict):
    db = get_db()
    _need(db.execute("SELECT id FROM lb_looks WHERE id=%s", (look_id,)).fetchone(),
          "Look")
    feat = _str(payload.get("feat")).strip()
    if not feat:
        raise ApiError(400, "feat is required.")
    cw_id = payload.get("colourway_id")
    cw_id = int(cw_id) if cw_id not in (None, "", 0, "0") else None
    variant_key = _opt(payload.get("variant_key"))
    nxt = db.execute(
        "SELECT COALESCE(MAX(sort_order), -1) + 1 AS n FROM lb_feats"
        " WHERE look_id=%s AND (colourway_id<=>%s) AND (variant_key<=>%s)",
        (look_id, cw_id, variant_key),
    ).fetchone()["n"]
    db.execute(
        "INSERT INTO lb_feats (look_id, colourway_id, variant_key, sort_order,"
        " feat) VALUES (%s,%s,%s,%s,%s)",
        (look_id, cw_id, variant_key, nxt, feat),
    )
    db.commit()
    return get_look(look_id)


def delete_feat(feat_id: int):
    db = get_db()
    f = _need(db.execute("SELECT * FROM lb_feats WHERE id=%s", (feat_id,)).fetchone(),
              "Feat")
    db.execute("DELETE FROM lb_feats WHERE id=%s", (feat_id,))
    db.commit()
    return get_look(f["look_id"])


# ------------------------------------------------------------------ 选项


def list_options():
    db = get_db()
    rows = db.execute(
        "SELECT o.*,"
        " (SELECT COUNT(*) FROM lb_colourway_options co"
        "  WHERE co.option_id=o.id) AS usage_count"
        " FROM lb_options o ORDER BY o.sort_order, o.id"
    ).fetchall()
    return [{**{k: r[k] for k in r if k not in ("created_at", "updated_at")},
             "delta": float(r["delta"] or 0),
             "fx": float(r["fx"]), "fy": float(r["fy"]), "fz": float(r["fz"]),
             "usage_count": r["usage_count"]} for r in rows]


def create_option(payload: dict):
    db = get_db()
    key = _str(payload.get("opt_key")).strip()
    label = _str(payload.get("label")).strip()
    if not key or not label:
        raise ApiError(400, "opt_key and label are required.")
    if db.execute("SELECT 1 FROM lb_options WHERE opt_key=%s", (key,)).fetchone():
        raise ApiError(400, f"opt_key '{key}' already exists.")
    nxt = db.execute(
        "SELECT COALESCE(MAX(sort_order), -1) + 1 AS n FROM lb_options"
    ).fetchone()["n"]
    cur = db.execute(
        "INSERT INTO lb_options (opt_key, label, note, delta, fx, fy, fz,"
        " sort_order) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
        (key, label, _opt(payload.get("note")), _num(payload.get("delta")),
         _num(payload.get("fx"), 0.5), _num(payload.get("fy"), 0.5),
         _num(payload.get("fz"), 3), nxt),
    )
    db.commit()
    return {"id": cur.lastrowid, "opt_key": key, "options": list_options()}


def update_option(option_id: int, payload: dict):
    db = get_db()
    _need(db.execute("SELECT id FROM lb_options WHERE id=%s", (option_id,)).fetchone(),
          "Option")
    fields, params = [], []
    for col in ("opt_key", "label"):
        if col in payload:
            fields.append(f"{col}=%s")
            params.append(_str(payload[col]))
    if "note" in payload:
        fields.append("note=%s")
        params.append(_opt(payload["note"]))
    for col in ("delta", "fx", "fy", "fz"):
        if col in payload:
            fields.append(f"{col}=%s")
            params.append(_num(payload[col]))
    if "sort_order" in payload:
        fields.append("sort_order=%s")
        params.append(int(_num(payload["sort_order"])))
    if not fields:
        raise ApiError(400, "No fields to update.")
    params.append(option_id)
    db.execute(f"UPDATE lb_options SET {', '.join(fields)} WHERE id=%s",
               tuple(params))
    db.commit()
    return {"options": list_options()}


def delete_option(option_id: int):
    db = get_db()
    _need(db.execute("SELECT id FROM lb_options WHERE id=%s", (option_id,)).fetchone(),
          "Option")
    db.execute("DELETE FROM lb_options WHERE id=%s", (option_id,))
    db.commit()
    return {"options": list_options()}


def set_colourway_options(cw_id: int, payload: dict):
    """整批替换该颜色可用的选项 (含各自的加价 / 聚焦位置).

    body: {"options": [{"option_id": 1, "label": "...", "delta": 90,
                        "fx": .5, "fy": .86, "fz": 3.2, "note": "..."}]}
    """
    db = get_db()
    cw = _need(db.execute("SELECT * FROM lb_colourways WHERE id=%s", (cw_id,)).fetchone(),
               "Colourway")
    item = db.execute("SELECT look_id FROM lb_items WHERE id=%s",
                      (cw["item_id"],)).fetchone()
    items = payload.get("options")
    if not isinstance(items, list):
        raise ApiError(400, "'options' must be a list.")
    db.execute("DELETE FROM lb_colourway_options WHERE colourway_id=%s", (cw_id,))
    for order, o in enumerate(items):
        if not isinstance(o, dict):
            continue
        oid = o.get("option_id")
        if oid in (None, "", 0, "0"):
            continue
        opt = db.execute("SELECT * FROM lb_options WHERE id=%s", (int(oid),)).fetchone()
        if not opt:
            continue
        db.execute(
            "INSERT INTO lb_colourway_options (colourway_id, option_id,"
            " sort_order, label, note, delta, fx, fy, fz)"
            " VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (cw_id, int(oid), order,
             _str(o.get("label"), opt["label"]),
             _opt(o.get("note")) if "note" in o else opt["note"],
             _num(o.get("delta"), float(opt["delta"] or 0)),
             _num(o.get("fx"), float(opt["fx"])),
             _num(o.get("fy"), float(opt["fy"])),
             _num(o.get("fz"), float(opt["fz"]))),
        )
    db.commit()
    return get_look(item["look_id"])


# ------------------------------------------------------------------ 联系方式


def get_contact():
    row = get_db().execute(
        "SELECT whatsapp_number, telegram_username FROM lb_contact WHERE id=1"
    ).fetchone()
    return {
        "whatsapp_number": (row or {}).get("whatsapp_number") or "",
        "telegram_username": (row or {}).get("telegram_username") or "",
    }


def update_contact(payload: dict):
    db = get_db()
    wa = _str(payload.get("whatsapp_number")).strip()
    tg = _str(payload.get("telegram_username")).strip().lstrip("@")
    db.execute(
        "INSERT INTO lb_contact (id, whatsapp_number, telegram_username)"
        " VALUES (1,%s,%s)"
        " ON DUPLICATE KEY UPDATE whatsapp_number=VALUES(whatsapp_number),"
        " telegram_username=VALUES(telegram_username)",
        (wa, tg),
    )
    db.commit()
    logger.info("lb_contact updated: wa=%s tg=%s", bool(wa), bool(tg))
    return get_contact()


# ------------------------------------------------------------------ 上传


def upload_model_image():
    """上传模特图到 web/lookbook/media/, 返回前端可直接用的 /lookbook/media/ 路径."""
    if "file" not in request.files:
        raise ApiError(400, "No file uploaded (field name must be 'file').")
    upload = request.files["file"]
    if not upload.filename:
        raise ApiError(400, "No file selected.")
    ext = (upload.filename.rsplit(".", 1)[-1].lower()
           if "." in upload.filename else "")
    if ext not in ALLOWED_EXT:
        raise ApiError(400, "Only webp, jpg, jpeg and png images are allowed.")
    head = upload.read(12)
    if not head:
        raise ApiError(400, "Uploaded file is empty.")
    kind = _sniff(head)
    expected = {"png": "png", "jpg": "jpeg", "jpeg": "jpeg", "webp": "webp"}[ext]
    if kind != expected:
        raise ApiError(400, "File content does not match its extension "
                            f"(expected {expected} image).")
    data = head + upload.read(MAX_BYTES + 1 - len(head))
    if len(data) > MAX_BYTES:
        raise ApiError(400, "File is too large (max 10 MB).")
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    safe = f"{uuid.uuid4().hex}.{ext}"
    (MEDIA_DIR / safe).write_bytes(data)
    logger.info("lb model image uploaded: %s (%d bytes)", safe, len(data))
    return {"path": f"/lookbook/media/{safe}", "filename": safe}
