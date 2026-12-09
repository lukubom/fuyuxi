"""fuyuxi 数据层: 6 道工艺步骤 (按工序顺序编号 1..6).

step 是工艺本身的六道工序 (选料除外, 从缝绞开始): 1 缝、2 绞、
3 染、4 晾、5 拆线、6 成衣. 与首页 6 步影片的步数是两回事:
影片每步有时长, 这里只有工序顺序, 不要混用.
作者: Xi (占位)
日期: 2026-12-08
"""

CRAFT_STEPS = [
    {"id": "stitch", "name": "Stitch", "step": 1},
    {"id": "tie", "name": "Tie", "step": 2},
    {"id": "dye", "name": "Dye", "step": 3},
    {"id": "dry", "name": "Dry", "step": 4},
    {"id": "cut", "name": "Cut", "step": 5},
    {"id": "gown", "name": "Gown", "step": 6},
]
