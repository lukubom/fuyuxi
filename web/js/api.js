/* fuyuxi/web/js/api.js
   后端请求客户端: 只负责 fetch /api/* 与内置回落数据.
   数据优先请求后端, 失败时回落到内置数据, 页面永不白屏.
   回落数据与 backend/seed/ 一致 (价格为占位价, 待确认). */

"use strict";

/* 内置回落数据 (后端不可用时使用, 与 backend/seed/ 一致) */
export var FALLBACK_LOOKS = [
  { id: "xiangyunsha", name: "Xiangyunsha", material: "Xiangyunsha",
    description: "Gambiered Guangdong silk, hand-stitched fish-roe shibori.",
    price_usd: 1280, sizes: ["S", "M", "L", "XL"], season: "SS27",
    image: "assets/look-xiangyunsha.webp",
    colourways: [{ name: "Classic", image: "assets/look-xiangyunsha.webp" },
                 { name: "River Indigo", image: "assets/look-xiangyunsha-river-indigo.webp" }] },
  { id: "atlas-silk", name: "Atlas Silk", material: "Atlas Silk",
    description: "Ikat-woven atlas silk with feather and crescent motifs.",
    price_usd: 980, sizes: ["S", "M", "L", "XL"], season: "SS27",
    image: "assets/look-atlas-silk.webp",
    colourways: [{ name: "Classic", image: "assets/look-atlas-silk.webp" },
                 { name: "Emerald Ikat", image: "assets/look-atlas-emerald-ikat.webp" }] },
  { id: "song-brocade", name: "Song Brocade", material: "Song Brocade",
    description: "Song-style brocade with peony pattern, tailored gown.",
    price_usd: 1180, sizes: ["S", "M", "L", "XL"], season: "SS27",
    image: "assets/look-song-brocade.webp",
    colourways: [{ name: "Classic", image: "assets/look-song-brocade.webp" },
                 { name: "Antique Gold", image: "assets/look-song-antique-gold.webp" }] },
  { id: "hualuo", name: "Hualuo", material: "Hualuo",
    description: "Openwork hualuo gauze with floral embroidery and tulle.",
    price_usd: 1080, sizes: ["S", "M", "L", "XL"], season: "SS27",
    image: "assets/look-hualuo.webp",
    colourways: [{ name: "Classic", image: "assets/look-hualuo.webp" },
                 { name: "Champagne Gold", image: "assets/look-hualuo-champagne-gold.webp" }] },
];
export var FALLBACK_MATERIALS = [
  { id: "xiangyunsha", name: "Xiangyunsha", description: "Gambiered silk, dyed with yam and river mud, soft sheen." },
  { id: "atlas-silk", name: "Atlas Silk", description: "Ikat-woven silk with fine geometric motifs." },
  { id: "song-brocade", name: "Song Brocade", description: "Dense jacquard brocade in the Song dynasty manner." },
  { id: "hualuo", name: "Hualuo", description: "Light openwork gauze, breathable and sheer." },
];
export var DYES = ["Indigo", "Madder", "Gardenia", "Sappanwood", "Gallnut", "Persimmon", "Walnut"];
export var CRAFT = ["Stitch", "Tie", "Dye", "Dry", "Cut", "Gown"];

/* GET /api/*, 失败回落到 fallback. 后端信封: {code: 0, data: ...}. */
export function fetchJson(path, fallback) {
  return fetch(path).then(function (r) {
    if (!r.ok) { throw new Error("HTTP " + r.status); }
    return r.json();
  }).then(function (body) {
    return (body && body.code === 0) ? body.data : fallback;
  }).catch(function () { return fallback; });
}

export function fetchLooks() {
  return fetchJson("/api/looks", FALLBACK_LOOKS);
}

export function fetchMaterials() {
  return fetchJson("/api/materials", FALLBACK_MATERIALS);
}

/* POST /api/bag: 同步购物袋到后端, 失败也不抛错 (本地购物袋为准). */
export function postBag(item) {
  return fetch("/api/bag", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(item),
  }).catch(function () {});
}
