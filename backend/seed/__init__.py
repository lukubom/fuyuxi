"""fuyuxi 种子数据包: 每类数据一个模块, 只导出本域数据.

looks / materials / dyes / craft 各管一类, 共享常量在 common.py.
作者: Xi (占位)
日期: 2026-12-08
"""

from .common import (
    CURRENCY,
    HOME_FILMS,
    MADE_BY_HAND_VIDEO,
    SEASON,
    SIZES,
    STEP_DURATIONS_SECONDS,
    STEP_NAMES,
)
from .craft import CRAFT_STEPS
from .dyes import DYES
from .looks import LOOKS
from .materials import MATERIALS

__all__ = [
    "CRAFT_STEPS",
    "CURRENCY",
    "DYES",
    "HOME_FILMS",
    "LOOKS",
    "MADE_BY_HAND_VIDEO",
    "MATERIALS",
    "SEASON",
    "SIZES",
    "STEP_DURATIONS_SECONDS",
    "STEP_NAMES",
]
