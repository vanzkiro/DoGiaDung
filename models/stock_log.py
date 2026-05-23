from dataclasses import dataclass
from typing import Optional


@dataclass
class StockLog:
    id: Optional[int] = None
    product_id: Optional[int] = None
    product_name: str = ""    # Join
    change_type: str = ""     # 'import' | 'export' | 'adjust'
    qty_change: int = 0       # Dương = tăng, Âm = giảm
    qty_before: int = 0
    qty_after: int = 0
    ref_id: Optional[int] = None
    ref_type: str = ""        # 'import_receipt' | 'order'
    note: str = ""
    user_id: Optional[int] = None
    user_name: str = ""       # Join từ users
    created_at: str = ""

    @classmethod
    def from_dict(cls, data: dict) -> "StockLog":
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})

    @property
    def change_label(self) -> str:
        labels = {"import": "Nhập kho", "export": "Xuất kho", "adjust": "Điều chỉnh"}
        return labels.get(self.change_type, self.change_type)
