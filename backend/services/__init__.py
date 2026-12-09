"""fuyuxi 服务层包: 每个服务只做一类业务.

health_service 管 Go 可达性, looks_service 管造型/面料/染料/工艺查询,
bag_service 管数据库购物袋, admin_service 管后台商品写操作.
服务只依赖 db 与 config, 不依赖控制器.
作者: Xi (占位)
日期: 2026-12-08
"""

from .admin_service import (
    create_colourway,
    create_look,
    delete_colourway,
    delete_look,
    delete_region,
    get_look_admin,
    list_colourways,
    list_looks_admin,
    list_regions,
    replace_regions,
    set_look_status,
    update_colourway,
    update_look,
)
from .bag_service import add_to_bag, clear_bag, delete_bag_item, list_bag
from .health_service import check_go_media
from .looks_service import find_look, get_craft_steps, get_dyes, get_looks, get_materials

__all__ = [
    "add_to_bag",
    "check_go_media",
    "clear_bag",
    "create_colourway",
    "create_look",
    "delete_bag_item",
    "delete_colourway",
    "delete_look",
    "delete_region",
    "find_look",
    "get_craft_steps",
    "get_dyes",
    "get_look_admin",
    "get_looks",
    "get_materials",
    "list_bag",
    "list_colourways",
    "list_looks_admin",
    "list_regions",
    "replace_regions",
    "set_look_status",
    "update_colourway",
    "update_look",
]
