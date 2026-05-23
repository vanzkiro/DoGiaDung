from dataclasses import dataclass
from typing import Optional


@dataclass
class Customer:
    id: Optional[int] = None
    phone: str = ""           # Khóa định danh duy nhất
    full_name: str = ""
    address: str = ""
    email: str = ""
    note: str = ""
    is_active: int = 1
    created_at: str = ""

    @classmethod
    def from_dict(cls, data: dict) -> "Customer":
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})
