from dataclasses import dataclass
from typing import Optional


@dataclass
class Product:
    id: Optional[int] = None
    code: str = ""
    name: str = ""
    category: str = ""
    unit: str = "Cái"
    price_import: float = 0.0
    price_sell: float = 0.0
    stock_qty: int = 0
    description: str = ""
    warranty_months: int = 12
    is_active: int = 1
    created_at: str = ""
    updated_at: str = ""

    @classmethod
    def from_dict(cls, data: dict) -> "Product":
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})

    @property
    def profit_margin(self) -> float:
        if self.price_import > 0:
            return ((self.price_sell - self.price_import) / self.price_import) * 100
        return 0.0

    @property
    def is_low_stock(self) -> bool:
        from config import LOW_STOCK_THRESHOLD
        return self.stock_qty <= LOW_STOCK_THRESHOLD

    def display_name(self) -> str:
        return f"[{self.code}] {self.name}"
