"""fuyuxi 数据层: 4 个造型及其换色、价格、尺码.

价格为占位价格 (USD), 待 Xi 确认真实售价后再改.
作者: Xi (占位)
日期: 2026-12-08
"""

from .common import SEASON, SIZES

LOOKS = [
    {
        "id": "xiangyunsha",
        "name": "Xiangyunsha",
        "material": "Xiangyunsha",
        "description": "Gambiered Guangdong silk, hand-stitched fish-roe shibori.",
        "price_usd": 1280,
        "sizes": SIZES,
        "season": SEASON,
        "image": "assets/look-xiangyunsha.webp",
        "colourways": [
            {"name": "Classic", "image": "assets/look-xiangyunsha.webp"},
            {"name": "River Indigo", "image": "assets/look-xiangyunsha-river-indigo.webp"},
        ],
    },
    {
        "id": "atlas-silk",
        "name": "Atlas Silk",
        "material": "Atlas Silk",
        "description": "Ikat-woven atlas silk with feather and crescent motifs.",
        "price_usd": 980,
        "sizes": SIZES,
        "season": SEASON,
        "image": "assets/look-atlas-silk.webp",
        "colourways": [
            {"name": "Classic", "image": "assets/look-atlas-silk.webp"},
            {"name": "Emerald Ikat", "image": "assets/look-atlas-emerald-ikat.webp"},
        ],
    },
    {
        "id": "song-brocade",
        "name": "Song Brocade",
        "material": "Song Brocade",
        "description": "Song-style brocade with peony pattern, tailored gown.",
        "price_usd": 1180,
        "sizes": SIZES,
        "season": SEASON,
        "image": "assets/look-song-brocade.webp",
        "colourways": [
            {"name": "Classic", "image": "assets/look-song-brocade.webp"},
            {"name": "Antique Gold", "image": "assets/look-song-antique-gold.webp"},
        ],
    },
    {
        "id": "hualuo",
        "name": "Hualuo",
        "material": "Hualuo",
        "description": "Openwork hualuo gauze with floral embroidery and tulle.",
        "price_usd": 1080,
        "sizes": SIZES,
        "season": SEASON,
        "image": "assets/look-hualuo.webp",
        "colourways": [
            {"name": "Classic", "image": "assets/look-hualuo.webp"},
            {"name": "Champagne Gold", "image": "assets/look-hualuo-champagne-gold.webp"},
        ],
    },
]
