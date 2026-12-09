"""fuyuxi 数据模型 (薄 dataclass, 只做行 <-> 字典转换).

to_dict() 与现有 /api/* 接口的 JSON 形状完全一致, 不增不减字段,
购物袋条目除外: 它另含 id (供删除用) 与 available (下架标记).
作者: Xi (占位)
日期: 2026-12-08
"""

from dataclasses import dataclass, field
from datetime import datetime

from .seed.common import SIZES


@dataclass
class Colourway:
    """造型换色: 名称 + 图片 (换整张图, 不用滤镜变色)."""

    name: str
    image: str

    def to_dict(self) -> dict:
        """返回 {"name": ..., "image": ...}."""
        return {"name": self.name, "image": self.image}


@dataclass
class Look:
    """造型: 与 /api/looks 返回的形状一致."""

    id: str
    name: str
    material: str
    description: str
    price_usd: int
    season: str
    image: str
    colourways: list = field(default_factory=list)
    sizes: list = field(default_factory=lambda: list(SIZES))

    @classmethod
    def from_row(cls, row, colourways=()):
        """从 looks 表的一行建模型, 换色由调用方传入."""
        return cls(
            id=row["id"], name=row["name"], material=row["material"],
            description=row["description"], price_usd=row["price_usd"],
            season=row["season"], image=row["image"],
            colourways=list(colourways),
        )

    def to_dict(self) -> dict:
        """返回 /api/looks 的造型形状 (含 colourways 与 sizes)."""
        return {
            "id": self.id, "name": self.name, "material": self.material,
            "description": self.description, "price_usd": self.price_usd,
            "sizes": list(self.sizes), "season": self.season,
            "image": self.image,
            "colourways": [item.to_dict() for item in self.colourways],
        }


@dataclass
class Material:
    """面料: 与 /api/materials 返回的形状一致."""

    id: str
    name: str
    description: str
    image: str

    @classmethod
    def from_row(cls, row):
        """从 materials 表的一行建模型."""
        return cls(id=row["id"], name=row["name"],
                   description=row["description"], image=row["image"])

    def to_dict(self) -> dict:
        """返回 {"id", "name", "description", "image"}."""
        return {"id": self.id, "name": self.name,
                "description": self.description, "image": self.image}


@dataclass
class Dye:
    """天然染料: 与 /api/dyes 返回的形状一致."""

    id: str
    name: str

    @classmethod
    def from_row(cls, row):
        """从 dyes 表的一行建模型."""
        return cls(id=row["id"], name=row["name"])

    def to_dict(self) -> dict:
        """返回 {"id", "name"}."""
        return {"id": self.id, "name": self.name}


@dataclass
class CraftStep:
    """工艺步骤: 与 /api/craft 返回的形状一致."""

    id: str
    name: str
    step: int

    @classmethod
    def from_row(cls, row):
        """从 craft_steps 表的一行建模型."""
        return cls(id=row["id"], name=row["name"], step=row["step"])

    def to_dict(self) -> dict:
        """返回 {"id", "name", "step"}."""
        return {"id": self.id, "name": self.name, "step": self.step}


@dataclass
class BagItem:
    """购物袋条目: 库里有 id、created_at 与 updated_at.

    接口返回 id (供 DELETE /api/bag/<id> 用) 与 available:
    所属造型被下架 (draft) 后条目仍保留、可删除, 但标记为不可用,
    前端据此把它排除在合计之外.
    """

    look_id: str
    colourway: str
    size: str
    qty: int
    price_usd: int
    id: int | None = None
    created_at: datetime | None = None
    available: bool = True

    @classmethod
    def from_row(cls, row):
        """从 bag_items 表的一行建模型."""
        return cls(look_id=row["look_id"], colourway=row["colourway"],
                   size=row["size"], qty=row["qty"],
                   price_usd=row["price_usd"], id=row["id"],
                   created_at=row["created_at"])

    def to_dict(self) -> dict:
        """返回购物袋条目的形状 (含 id 与 available)."""
        return {"id": self.id, "look_id": self.look_id,
                "colourway": self.colourway,
                "size": self.size, "qty": self.qty,
                "price_usd": self.price_usd,
                "available": self.available}
