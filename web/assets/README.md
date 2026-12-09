# web/assets — 媒体文件说明

本目录所有文件均为 缬岚 XIELAN 站内媒体, 由前端以相对路径引用,
例如 `assets/home-seg1.mp4`、`assets/look-xiangyunsha.webp`,
永不使用绝对路径 (`/assets/...`) 与外链 (`http...`)。

| 文件 | 内容 | 被谁引用 |
|---|---|---|
| home-seg1.mp4 | 首页影片第 1 段 (步骤 01–03) | web/index.html `#filmSeg1` |
| home-seg2.mp4 | 首页影片第 2 段 v2 (步骤 04–06, 含成品长裙 + No. 027 卡) | web/index.html `#filmSeg2` |
| made-by-hand.mp4 | Made by Hand 10 秒视频 (手工缝制、晾晒、走秀) | web/index.html `#handFilm` |
| look-xiangyunsha.webp | 造型 1 香云纱 (正身全身) | /api/looks (数据库) |
| look-atlas-silk.webp | 造型 2 Atlas Silk | 同上 |
| look-song-brocade.webp | 造型 3 宋锦 | 同上 |
| look-hualuo.webp | 造型 4 花罗 | 同上 |
| look-xiangyunsha-river-indigo.webp | 香云纱换色 River Indigo | 同上 (colourways) |
| look-atlas-emerald-ikat.webp | Atlas 换色 Emerald Ikat | 同上 |
| look-song-antique-gold.webp | 宋锦换色 Antique Gold | 同上 |
| look-hualuo-champagne-gold.webp | 花罗换色 Champagne Gold | 同上 |
| icon-whatsapp.svg | WhatsApp 线性图标 (气泡 + 电话, currentColor 单色) | 页眉/页脚联系图标 (`<use href="assets/icon-whatsapp.svg">`) |
| icon-telegram.svg | Telegram 线性图标 (纸飞机, currentColor 单色) | 页眉/页脚联系图标 (`<use href="assets/icon-telegram.svg">`) |
| material-fabrics.png | 4 联面料图 (香云纱 / Atlas / 宋锦 / 花罗) | web/index.html Materials 区 (静态头图; 每种面料另用自己的 m.image 画卡片) |
| natural-dyes.png | 天然染料平铺图 (靛蓝、茜草、栀子等) | 目前未被任何页面或 JS 引用 (死素材, 暂保留) |

注意: `home-seg2.mp4` 必须使用 v2 版本 (结尾为成品长裙, 无中文手写卡片);
旧版 v1 (结尾为披挂布料、卡片有中文手写) 已废弃, 不得使用。
换色图为真实重新生成的成衣图, 换色时换整张图, 不得用 CSS 滤镜整体变色。
前端没有内置的造型回落数据 (旧 FALLBACK_LOOKS 已删除): 造型、面料、
染料、工艺全部以数据库 `/api/*` 为准; 后端不可用时页面显示加载失败,
不显示旧数据。
