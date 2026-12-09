"""完全体 lookbook 的商品数据层 (规范化表 <-> 前端扁平结构).

后台在 lb_* 表上做 CRUD; 前端仍然只认 /api/lookbook 返回的扁平结构
(looks / urls / main_feats / details / cw_data / opts), 所以这里做双向转换:

  build_lookbook_payload()   表 -> 前端结构 (GET /api/lookbook 用)
  migrate_from_json()        lookbook_data 的 JSON -> 表 (一次性反推)

前端结构 (与 web/lookbook/js/app.js 的同名变量一一对应):
  looks[i]        商品 + items[0] + items[0].cw[] (颜色, 含 slv 变体)
  urls[i]         商品默认模特图
  main_feats[i]   默认色的特征标签
  details[i]      默认色的热点列表
  cw_data[i]      {"0": {details, feats, opts, tagline},
                   "1": {details, feats, opts, tagline},
                   "1s": {details, feats, opts, tagline}, "2": {...}, ...}
  opts            全局定制选项

状态键规则 (app.js 的 stateKeyFor): 第 ci 个颜色 -> str(ci);
第 ci 个颜色 + 变体键 -> str(ci) + 变体键 (如 "1s" 无袖)。颜色数量不设上限。
"""

from __future__ import annotations

import json
import logging

from .db import get_db

logger = logging.getLogger(__name__)

# lb_colourways 的 NULL 表示"用商品默认图/默认描述", 组装时回退到这些字段。


def _dec(value):
    """DECIMAL -> float; None 保持 None."""
    return None if value is None else float(value)


def _box(row, prefix=""):
    """从一行里取 box 四元组; 任一为 None 就返回 None."""
    keys = [prefix + "box_x1", prefix + "box_y1", prefix + "box_x2", prefix + "box_y2"]
    vals = [_dec(row.get(k)) for k in keys]
    if any(v is None for v in vals):
        return None
    return vals


def _dim(row, prefix=""):
    w, h = row.get(prefix + "dim_w"), row.get(prefix + "dim_h")
    if not w or not h:
        return None
    return [int(w), int(h)]


def _tech(value):
    """JSON 列可能是 str 或已解析对象."""
    if value is None:
        return []
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return []
    return value if isinstance(value, list) else []


# ------------------------------------------------------------------ 读取


def _fetch_looks(db, only_published=True):
    sql = "SELECT * FROM lb_looks"
    if only_published:
        sql += " WHERE status='published'"
    sql += " ORDER BY sort_order, id"
    return db.execute(sql).fetchall()


def _fetch_options(db):
    return db.execute(
        "SELECT * FROM lb_options ORDER BY sort_order, id"
    ).fetchall()


def _opt_dict(row):
    return {
        "id": row["opt_key"],
        "label": row["label"],
        "note": row["note"] or "",
        "delta": float(row["delta"] or 0),
        "fx": _dec(row["fx"]) or 0.5,
        "fy": _dec(row["fy"]) or 0.5,
        "fz": _dec(row["fz"]) or 3,
    }


def _hotspot_dict(row, opt_key_by_id):
    return {
        "zone": row["zone"] or "",
        "label": row["label"],
        "note": row["note"] or "",
        "tech": _tech(row["tech"]),
        "opt": opt_key_by_id.get(row["option_id"]) if row["option_id"] else None,
        "side": row["side"] or "left",
        "x": _dec(row["x"]),
        "y": _dec(row["y"]),
        "z": _dec(row["z"]),
    }


def build_lookbook_payload(only_published=True) -> dict:
    """从 lb_* 表组装前端要的扁平结构.

    返回的键: looks / urls / main_feats / details / cw_data / opts。
    其余数据块 (str / txm / clabm / curs / materials / scenes /
    step_starts / dirs) 仍在 lookbook_data 表, 由调用方合并。
    """
    db = get_db()
    looks_rows = _fetch_looks(db, only_published)
    if not looks_rows:
        return {}

    opt_rows = _fetch_options(db)
    opt_key_by_id = {r["id"]: r["opt_key"] for r in opt_rows}
    opts = [_opt_dict(r) for r in opt_rows]

    looks, urls, main_feats, details, cw_data = [], [], [], [], []

    for look in looks_rows:
        lid = look["id"]
        items = db.execute(
            "SELECT * FROM lb_items WHERE look_id=%s ORDER BY sort_order, id",
            (lid,),
        ).fetchall()
        if not items:
            logger.warning("lb_looks id=%s 没有单品, 跳过", lid)
            continue

        item_out = []
        for item in items:
            cws = db.execute(
                "SELECT * FROM lb_colourways WHERE item_id=%s"
                " ORDER BY sort_order, id",
                (item["id"],),
            ).fetchall()
            cw_out = []
            for cw in cws:
                variants = db.execute(
                    "SELECT * FROM lb_variants WHERE colourway_id=%s",
                    (cw["id"],),
                ).fetchall()
                entry = {
                    "n": cw["name"],
                    "c": cw["swatch"] or "#888888",
                    "img": cw["image"] or "",
                }
                dim = _dim(cw)
                if dim:
                    entry["dim"] = dim
                box = _box(cw)
                if box:
                    entry["box"] = box
                if cw["desc"]:
                    entry["d"] = cw["desc"]
                if cw["tagline"]:
                    entry["tagline"] = cw["tagline"]
                for v in variants:
                    # 变体可以只有热点 / 特征 / 标语, 没有独立模特图;
                    # 没有图就不输出 slv, 否则前端会拿到空图破图。
                    if not v["image"]:
                        continue
                    slv = {"img": v["image"]}
                    vdim = _dim(v)
                    if vdim:
                        slv["dim"] = vdim
                    vbox = _box(v)
                    if vbox:
                        slv["box"] = vbox
                    if v["desc"]:
                        slv["d"] = v["desc"]
                    if v["tagline"]:
                        slv["tagline"] = v["tagline"]
                    entry["slv"] = slv
                cw_out.append(entry)

            item_out.append({
                "code": item["code"] or "",
                "name": item["name"],
                "price": float(item["price"] or 0),
                "fabric": item["fabric"] or "",
                "colour": item["colour"] or "",
                "tag": item["tag"] or "",
                "desc": item["desc"] or "",
                "comp": item["comp"] or "",
                "x": _dec(item["x"]),
                "y": _dec(item["y"]),
                "z": _dec(item["z"]),
                "side": item["side"] or "right",
                "cw": cw_out,
            })

        looks.append({
            "collab": look["collab"],
            "a": look["name_a"] or "",
            "b": look["name_b"] or "",
            "season": look["season"] or "",
            "pose": look["pose"] or "front",
            "dim": _dim(look) or [930, 1680],
            "box": _box(look) or [0.1, 0.07, 0.9, 0.94],
            "items": item_out,
        })
        urls.append(look["base_image"] or "")

        # 第一个单品 = 前端唯一认的单品; 它的颜色决定 cw_data 的状态键:
        #   第 ci 个颜色          -> str(ci)
        #   第 ci 个颜色 + 变体键  -> str(ci) + 变体键 (如 "1s" 无袖)
        # 颜色数量不设上限, 每个颜色都输出自己的热点 / 特征 / 选项 / 标语。
        first_item = items[0]
        cws = db.execute(
            "SELECT * FROM lb_colourways WHERE item_id=%s ORDER BY sort_order, id",
            (first_item["id"],),
        ).fetchall()
        default_cw = cws[0] if cws else None

        def hs_for(cw_id, variant_key):
            sql = ("SELECT * FROM lb_hotspots WHERE look_id=%s"
                   " AND colourway_id=%s")
            params = [lid, cw_id]
            if variant_key is None:
                sql += " AND variant_key IS NULL"
            else:
                sql += " AND variant_key=%s"
                params.append(variant_key)
            sql += " ORDER BY sort_order, id"
            rows = db.execute(sql, tuple(params)).fetchall()
            return [_hotspot_dict(r, opt_key_by_id) for r in rows]

        def feats_for(cw_id, variant_key):
            sql = ("SELECT feat FROM lb_feats WHERE look_id=%s"
                   " AND colourway_id=%s")
            params = [lid, cw_id]
            if variant_key is None:
                sql += " AND variant_key IS NULL"
            else:
                sql += " AND variant_key=%s"
                params.append(variant_key)
            sql += " ORDER BY sort_order, id"
            return [r["feat"] for r in db.execute(sql, tuple(params)).fetchall()]

        def opts_for(cw_id):
            """该颜色可用的定制选项.

            同一选项在不同颜色下 label / note / delta / 聚焦位置都可能不同
            (如 addsleeves 在四个 look 里分别是 Add Sheer Sleeves +180、
            Add Lace Cap Sleeves +140 …), 所以取 lb_colourway_options 的覆盖值,
            lb_options 只是 opt_key 的模板。
            """
            rows = db.execute(
                "SELECT o.opt_key, co.label, co.note, co.delta, co.fx, co.fy,"
                " co.fz FROM lb_colourway_options co"
                " JOIN lb_options o ON o.id=co.option_id"
                " WHERE co.colourway_id=%s ORDER BY co.sort_order, o.sort_order",
                (cw_id,),
            ).fetchall()
            return [{
                "id": r["opt_key"],
                "label": r["label"],
                "note": r["note"] or "",
                "delta": float(r["delta"] or 0),
                "fx": _dec(r["fx"]) or 0.5,
                "fy": _dec(r["fy"]) or 0.5,
                "fz": _dec(r["fz"]) or 3,
            } for r in rows]

        default_hs = hs_for(default_cw["id"], None) if default_cw else []
        details.append(default_hs)
        main_feats.append(
            feats_for(default_cw["id"], None) if default_cw else []
        )

        def variant_keys(cw_id):
            """该颜色下出现过的变体键 (lb_variants / 热点 / 特征三处都算).

            变体可以只有热点 / 特征 / 标语而没有 lb_variants 行,
            所以不能只查 lb_variants。
            """
            keys = set()
            for sql, params in (
                ("SELECT DISTINCT variant_key FROM lb_variants"
                 " WHERE colourway_id=%s AND variant_key IS NOT NULL",
                 (cw_id,)),
                ("SELECT DISTINCT variant_key FROM lb_hotspots"
                 " WHERE look_id=%s AND colourway_id=%s"
                 " AND variant_key IS NOT NULL", (lid, cw_id)),
                ("SELECT DISTINCT variant_key FROM lb_feats"
                 " WHERE look_id=%s AND colourway_id=%s"
                 " AND variant_key IS NOT NULL", (lid, cw_id)),
            ):
                for row in db.execute(sql, params).fetchall():
                    keys.add(row["variant_key"])
            return sorted(keys)

        state = {}
        for ci, cw in enumerate(cws):
            cw_id = cw["id"]
            state[str(ci)] = {
                "details": hs_for(cw_id, None),
                "feats": feats_for(cw_id, None),
                "opts": opts_for(cw_id),
                "tagline": cw["tagline"] or "",
            }
            for key in variant_keys(cw_id):
                slv = db.execute(
                    "SELECT * FROM lb_variants WHERE colourway_id=%s"
                    " AND variant_key=%s", (cw_id, key),
                ).fetchone()
                # 变体的 opts 交给前端覆盖成同色基础状态的 (app.js 的约定),
                # 这里给 None 保持与原数据一致。
                state[str(ci) + key] = {
                    "details": hs_for(cw_id, key),
                    "feats": feats_for(cw_id, key),
                    "opts": None,
                    "tagline": (slv["tagline"] if slv else None)
                    or cw["tagline"] or "",
                }
        if not state:
            # 一个颜色都没有的商品 (后台不该产生): 给一个空状态, 前台不至于崩。
            state["0"] = {"details": [], "feats": [], "opts": [],
                          "tagline": ""}
        cw_data.append(state)

    return {
        "looks": looks,
        "urls": urls,
        "main_feats": main_feats,
        "details": details,
        "cw_data": cw_data,
        "opts": opts,
    }


# ------------------------------------------------------------------ 迁移


def migrate_from_json() -> dict:
    """把 lookbook_data 里的商品 JSON 反推进 lb_* 表.

    幂等: lb_looks 已有数据时直接返回 {"skipped": True}。
    返回各表写入行数。
    """
    db = get_db()
    inserted = {
        "looks": 0, "items": 0, "colourways": 0, "variants": 0,
        "hotspots": 0, "feats": 0, "options": 0, "cw_options": 0,
    }
    if db.execute("SELECT COUNT(*) AS n FROM lb_looks").fetchone()["n"]:
        return {"skipped": True}

    rows = db.execute(
        "SELECT `key`, payload FROM lookbook_data"
        " WHERE `key` IN ('looks','urls','main_feats','details','cw_data','opts')"
    ).fetchall()
    data = {}
    for r in rows:
        v = r["payload"]
        data[r["key"]] = json.loads(v) if isinstance(v, str) else v

    looks_json = data.get("looks") or []
    urls = data.get("urls") or []
    main_feats = data.get("main_feats") or []
    details = data.get("details") or []
    cw_data = data.get("cw_data") or []
    opts_json = data.get("opts") or []

    # 1) 定制选项字典 (lb_options): 全局 OPTS 是模板; cw_data 里还有
    #    4 个只在特定颜色下出现的 opt_key (addsleeves / mandarin /
    #    peplum / sleeveless), 一并建进字典, 各自的具体值存在
    #    lb_colourway_options (同一 opt_key 在不同颜色下 label / delta /
    #    聚焦位置都不同)。
    opt_id_by_key = {}
    opt_order = 0
    for o in opts_json:
        cur = db.execute(
            "INSERT INTO lb_options (opt_key, label, note, delta, fx, fy, fz,"
            " sort_order) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
            (o["id"], o.get("label", ""), o.get("note", ""),
             float(o.get("delta", 0)), float(o.get("fx", 0.5)),
             float(o.get("fy", 0.5)), float(o.get("fz", 3)), opt_order),
        )
        opt_id_by_key[o["id"]] = cur.lastrowid
        opt_order += 1
        inserted["options"] += 1

    for cd in cw_data:
        for state in (cd or {}).values():
            for o in (state.get("opts") or []):
                key = o.get("id")
                if not key or key in opt_id_by_key:
                    continue
                cur = db.execute(
                    "INSERT INTO lb_options (opt_key, label, note, delta,"
                    " fx, fy, fz, sort_order) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                    (key, o.get("label", ""), o.get("note", ""),
                     float(o.get("delta", 0)), float(o.get("fx", 0.5)),
                     float(o.get("fy", 0.5)), float(o.get("fz", 3)),
                     opt_order),
                )
                opt_id_by_key[key] = cur.lastrowid
                opt_order += 1
                inserted["options"] += 1

    def opt_id(key):
        return opt_id_by_key.get(key) if key else None

    def insert_hotspots(look_id, cw_id, variant_key, hs_list):
        for order, h in enumerate(hs_list or []):
            db.execute(
                "INSERT INTO lb_hotspots (look_id, colourway_id, variant_key,"
                " sort_order, zone, label, note, tech, option_id, side, x, y, z)"
                " VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                (look_id, cw_id, variant_key, order, h.get("zone", ""),
                 h.get("label", ""), h.get("note", ""),
                 json.dumps(h.get("tech") or [], ensure_ascii=False),
                 opt_id(h.get("opt")), h.get("side", "left"),
                 float(h.get("x", 0.5)), float(h.get("y", 0.5)),
                 float(h.get("z", 3))),
            )
            inserted["hotspots"] += 1

    def insert_feats(look_id, cw_id, variant_key, feat_list):
        for order, f in enumerate(feat_list or []):
            db.execute(
                "INSERT INTO lb_feats (look_id, colourway_id, variant_key,"
                " sort_order, feat) VALUES (%s,%s,%s,%s,%s)",
                (look_id, cw_id, variant_key, order, f),
            )
            inserted["feats"] += 1

    def insert_cw_options(cw_id, opt_list):
        """写该颜色可用的选项, 带上该颜色自己的 label / note / delta / 聚焦位置."""
        for order, o in enumerate(opt_list or []):
            oid = opt_id_by_key.get(o.get("id"))
            if not oid:
                continue
            db.execute(
                "INSERT IGNORE INTO lb_colourway_options"
                " (colourway_id, option_id, sort_order, label, note, delta,"
                " fx, fy, fz) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                (cw_id, oid, order, o.get("label", ""), o.get("note", ""),
                 float(o.get("delta", 0)), float(o.get("fx", 0.5)),
                 float(o.get("fy", 0.5)), float(o.get("fz", 3))),
            )
            inserted["cw_options"] += 1

    # 2) 商品 / 单品 / 颜色 / 变体
    for li, look in enumerate(looks_json):
        dim = look.get("dim") or [930, 1680]
        box = look.get("box") or [0.1, 0.07, 0.9, 0.94]
        slug = (look.get("collab") or "look-%d" % li).lower()
        slug = "".join(c if c.isalnum() else "-" for c in slug).strip("-")
        cur = db.execute(
            "INSERT INTO lb_looks (slug, collab, name_a, name_b, season, pose,"
            " base_image, dim_w, dim_h, box_x1, box_y1, box_x2, box_y2,"
            " sort_order, status)"
            " VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'published')",
            (slug, look.get("collab", ""), look.get("a", ""), look.get("b", ""),
             look.get("season", ""), look.get("pose", "front"),
             urls[li] if li < len(urls) else "",
             int(dim[0]), int(dim[1]),
             float(box[0]), float(box[1]), float(box[2]), float(box[3]),
             li),
        )
        look_id = cur.lastrowid
        inserted["looks"] += 1

        items = look.get("items") or []
        item_ids = []
        for ii, item in enumerate(items):
            cur = db.execute(
                "INSERT INTO lb_items (look_id, code, name, price, fabric,"
                " colour, tag, `desc`, comp, x, y, z, side, sort_order)"
                " VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                (look_id, item.get("code", ""), item.get("name", ""),
                 float(item.get("price", 0)), item.get("fabric", ""),
                 item.get("colour", ""), item.get("tag", ""),
                 item.get("desc", ""), item.get("comp", ""),
                 float(item.get("x", 0.5)), float(item.get("y", 0.3)),
                 float(item.get("z", 2.6)), item.get("side", "right"), ii),
            )
            item_id = cur.lastrowid
            item_ids.append(item_id)
            inserted["items"] += 1

            cw_ids = []
            for ci, cw in enumerate(item.get("cw") or []):
                cdim = cw.get("dim")
                cbox = cw.get("box")
                cur = db.execute(
                    "INSERT INTO lb_colourways (item_id, sort_order, name,"
                    " swatch, image, dim_w, dim_h, box_x1, box_y1, box_x2,"
                    " box_y2, `desc`, tagline)"
                    " VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (item_id, ci, cw.get("n", ""), cw.get("c", "#888888"),
                     cw.get("img", ""),
                     int(cdim[0]) if cdim else None,
                     int(cdim[1]) if cdim else None,
                     float(cbox[0]) if cbox else None,
                     float(cbox[1]) if cbox else None,
                     float(cbox[2]) if cbox else None,
                     float(cbox[3]) if cbox else None,
                     cw.get("d"), cw.get("tagline")),
                )
                cw_id = cur.lastrowid
                cw_ids.append(cw_id)
                inserted["colourways"] += 1

                slv = cw.get("slv")
                if slv:
                    sdim = slv.get("dim")
                    sbox = slv.get("box")
                    db.execute(
                        "INSERT INTO lb_variants (colourway_id, variant_key,"
                        " image, dim_w, dim_h, box_x1, box_y1, box_x2, box_y2,"
                        " `desc`, tagline)"
                        " VALUES (%s,'s',%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                        (cw_id, slv.get("img", ""),
                         int(sdim[0]) if sdim else None,
                         int(sdim[1]) if sdim else None,
                         float(sbox[0]) if sbox else None,
                         float(sbox[1]) if sbox else None,
                         float(sbox[2]) if sbox else None,
                         float(sbox[3]) if sbox else None,
                         slv.get("d"), slv.get("tagline")),
                    )
                    inserted["variants"] += 1

        # 3) 热点 / 特征 / 选项关联 (按 cw_data 的状态键)
        state = cw_data[li] if li < len(cw_data) else {}
        if not item_ids:
            continue
        first_cw_ids = db.execute(
            "SELECT id FROM lb_colourways WHERE item_id=%s"
            " ORDER BY sort_order, id",
            (item_ids[0],),
        ).fetchall()
        cw_ids = [r["id"] for r in first_cw_ids]

        # 第二色的 tagline 存在 cw_data[i]["1"].tagline, 不在 looks[].cw[] 里,
        # 迁移时补进 lb_colourways.tagline。
        s1_tagline = (state.get("1") or {}).get("tagline")
        if len(cw_ids) > 1 and s1_tagline:
            db.execute(
                "UPDATE lb_colourways SET tagline=%s WHERE id=%s",
                (s1_tagline, cw_ids[1]),
            )

        # 默认色
        if cw_ids:
            insert_hotspots(look_id, cw_ids[0], None,
                            details[li] if li < len(details) else [])
            insert_feats(look_id, cw_ids[0], None,
                         main_feats[li] if li < len(main_feats) else [])
            insert_cw_options(cw_ids[0], (state.get("0") or {}).get("opts"))

        # 第二色 + 无袖变体
        if len(cw_ids) > 1:
            s1 = state.get("1") or {}
            insert_hotspots(look_id, cw_ids[1], None, s1.get("details"))
            insert_feats(look_id, cw_ids[1], None, s1.get("feats"))
            insert_cw_options(cw_ids[1], s1.get("opts"))
            s1s = state.get("1s")
            if s1s:
                # 原数据里 1s 可以只有热点 / 特征 / 标语, 没有独立模特图;
                # 这里补一个空的 lb_variants 行, 让后台能看到并编辑这个变体。
                db.execute(
                    "INSERT IGNORE INTO lb_variants (colourway_id,"
                    " variant_key, image, tagline) VALUES (%s,'s','',%s)",
                    (cw_ids[1], s1s.get("tagline")),
                )
                inserted["variants"] += 1
                insert_hotspots(look_id, cw_ids[1], "s", s1s.get("details"))
                insert_feats(look_id, cw_ids[1], "s", s1s.get("feats"))

    # 4) 联系方式: 从环境变量初始化一行 (后台上可改)
    db.execute(
        "INSERT IGNORE INTO lb_contact (id, whatsapp_number, telegram_username)"
        " VALUES (1, '', '')"
    )

    db.commit()
    logger.info("migrate_from_json: %s", inserted)
    return inserted
