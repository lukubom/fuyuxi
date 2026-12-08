"""fuyuxi 数据层共享常量.

只有 4 个造型, 不得虚构第 5 个造型.
所有媒体路径均为相对路径 assets/xxx, 与 web/assets 下的实际文件一一对应.
价格为占位价格 (USD), 待 Xi 确认真实售价后再改.
作者: Xi (占位)
日期: 2026-12-08
"""

# 通用常量
SEASON = "SS27"
SIZES = ["S", "M", "L", "XL"]
CURRENCY = "USD"

# 首页 6 步影片每步时长 (秒), 总计 20 秒, 与 web/js/steps.js 中的常量保持一致.
STEP_DURATIONS_SECONDS = [3, 4, 3, 3, 4, 3]
STEP_NAMES = ["Select the silk", "Stitch", "Tie the fish-roe", "Dye in indigo",
              "Cut the thread", "The gown"]

# 首页影片与 Made by Hand 视频 (相对路径)
HOME_FILMS = [
    {"id": "seg1", "src": "assets/home-seg1.mp4", "steps": [1, 2, 3]},
    {"id": "seg2", "src": "assets/home-seg2.mp4", "steps": [4, 5, 6]},
]
MADE_BY_HAND_VIDEO = "assets/made-by-hand.mp4"
