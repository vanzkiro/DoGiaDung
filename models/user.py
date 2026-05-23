from dataclasses import dataclass, field
from typing import Optional


@dataclass
class User:
    id: Optional[int] = None
    username: str = ""
    password: str = ""        # Đã hash SHA-256
    full_name: str = ""
    role: str = "staff"       # 'admin' | 'staff'
    is_active: int = 1
    created_at: str = ""

    @classmethod
    def from_dict(cls, data: dict) -> "User":
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})

    def is_admin(self) -> bool:
        return self.role == "admin"

    def has_permission(self, perm: str) -> bool:
        from config import PERMISSIONS
        return perm in PERMISSIONS.get(self.role, [])
