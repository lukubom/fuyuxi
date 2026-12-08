"""fuyuxi 数据层: 造型、面料、染料与工艺的静态数据.

说明:
- 只有 4 个造型, 不得虚构第 5 个造型.
- 所有媒体路径均为相对路径 assets/xxx, 与 web/assets 下的实际文件一一对应.
- 价格为占位价格 (USD), 待 Xi 确认真实售价后再改.
作者: Xi (占位)
日期: 2026-12-08
"""

# 通用常量
SEASON = "SS27"
SIZES = ["S", "M", "L", "XL"]
CURRENCY = "USD"

# 首页 6 步影片每步时长 (秒), 总计 20 秒, 与 web/js/app.js 中的常量保持一致.
STEP_DURATIONS_SECONDS = [3, 4, 3, 3, 4, 3]
STEP_NAMES = ["Select the silk", "Stitch", "Tie the fish-roe", "Dye in indigo",
              "Cut the thread", "The gown"]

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

MATERIALS = [
    {"id": "xiangyunsha", "name": "Xiangyunsha",
     "description": "Gambiered silk, dyed with yam and river mud, soft sheen.",
     "image": "assets/material-fabrics.png"},
    {"id": "atlas-silk", "name": "Atlas Silk",
     "description": "Ikat-woven silk with fine geometric motifs.",
     "image": "assets/material-fabrics.png"},
    {"id": "song-brocade", "name": "Song Brocade",
     "description": "Dense jacquard brocade in the Song dynasty manner.",
     "image": "assets/material-fabrics.png"},
    {"id": "hualuo", "name": "Hualuo",
     "description": "Light openwork gauze, breathable and sheer.",
     "image": "assets/material-fabrics.png"},
]

# 7 种天然染料 (与 Made by Hand 左环对应)
DYES = [
    {"id": "indigo", "name": "Indigo"},
    {"id": "madder", "name": "Madder"},
    {"id": "gardenia", "name": "Gardenia"},
    {"id": "sappanwood", "name": "Sappanwood"},
    {"id": "gallnut", "name": "Gallnut"},
    {"id": "persimmon", "name": "Persimmon"},
    {"id": "walnut", "name": "Walnut"},
]

# 6 道工艺 (与 Made by Hand 右环、首页 6 步对应)
CRAFT_STEPS = [
    {"id": "stitch", "name": "Stitch", "step": 2},
    {"id": "tie", "name": "Tie", "step": 3},
    {"id": "dye", "name": "Dye", "step": 4},
    {"id": "dry", "name": "Dry", "step": 5},
    {"id": "cut", "name": "Cut", "step": 5},
    {"id": "gown", "name": "Gown", "step": 6},
]

# 首页影片与 Made by Hand 视频 (相对路径)
HOME_FILMS = [
    {"id": "seg1", "src": "assets/home-seg1.mp4", "steps": [1, 2, 3]},
    {"id": "seg2", "src": "assets/home-seg2.mp4", "steps": [4, 5, 6]},
]
MADE_BY_HAND_VIDEO = "assets/made-by-hand.mp4"
