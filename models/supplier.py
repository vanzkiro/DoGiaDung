from dataclasses import dataclass
from typing import Optional


@dataclass
class Supplier:
    id: Optional[int] = None
    code: str = ""
    name: str = ""
    phone: str = ""
    address: str = ""
    email: str = ""
    note: str = ""
    is_active: int = 1
    created_at: str = ""

    @classmethod
    def from_dict(cls, data: dict) -> "Supplier":
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})
