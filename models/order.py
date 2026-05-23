from dataclasses import dataclass, field
from typing import Optional, List


@dataclass
class OrderItem:
    id: Optional[int] = None
    order_id: Optional[int] = None
    product_id: Optional[int] = None
    product_name: str = ""    # Join từ bảng products
    product_code: str = ""
    quantity: int = 1
    price_sell: float = 0.0
    price_import: float = 0.0
    subtotal: float = 0.0
    warranty_months: int = 0

    @classmethod
    def from_dict(cls, data: dict) -> "OrderItem":
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class Order:
    id: Optional[int] = None
    order_code: str = ""
    customer_id: Optional[int] = None
    customer_name: str = ""   # Join từ bảng customers
    customer_phone: str = ""
    user_id: Optional[int] = None
    total_amount: float = 0.0
    discount: float = 0.0
    final_amount: float = 0.0
    paid_amount: float = 0.0
    status: str = "Pending"
    note: str = ""
    created_at: str = ""
    updated_at: str = ""
    items: List[OrderItem] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict) -> "Order":
        fields = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**fields)

    @property
    def change_amount(self) -> float:
        return self.paid_amount - self.final_amount

    def recalculate(self):
        self.total_amount = sum(i.subtotal for i in self.items)
        self.final_amount = self.total_amount - self.discount
