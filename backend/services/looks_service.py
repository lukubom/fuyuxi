"""fuyuxi 查询服务: 造型、面料、染料与工艺的只读查询.

只读 data 层, 不做校验, 不碰请求对象.
作者: Xi (占位)
日期: 2026-12-08
"""

from ..data import CRAFT_STEPS, DYES, LOOKS, MATERIALS


def get_looks() -> list:
    """返回 4 个造型及其换色、价格、尺码."""
    return LOOKS


def find_look(look_id) -> dict | None:
    """按 id 找造型, 找不到返回 None."""
    return next((item for item in LOOKS if item["id"] == look_id), None)


def get_materials() -> list:
    """返回 4 种面料."""
    return MATERIALS


def get_dyes() -> list:
    """返回 7 种天然染料."""
    return DYES


def get_craft_steps() -> list:
    """返回 6 道工艺步骤."""
    return CRAFT_STEPS
