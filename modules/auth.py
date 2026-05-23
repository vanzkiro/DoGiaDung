"""
modules/auth.py
Xử lý đăng nhập, phân quyền và quản lý tài khoản người dùng.
"""
import hashlib
from database.db_manager import db
from models.user import User


class AuthModule:

    _current_user: User | None = None

    # ------------------------------------------------------------------
    # XÁC THỰC

    def hash_password(self, plain: str) -> str:
        return hashlib.sha256(plain.encode()).hexdigest()

    def login(self, username: str, password: str) -> User | None:
        hashed = self.hash_password(password)
        row = db.fetch_one(
            "SELECT * FROM users WHERE username=? AND password=? AND is_active=1",
            (username, hashed)
        )
        if row:
            self._current_user = User.from_dict(row)
            return self._current_user
        return None

    def logout(self):
        self._current_user = None

    def get_current_user(self) -> User | None:
        return self._current_user

    def is_logged_in(self) -> bool:
        return self._current_user is not None

    def require_permission(self, perm: str) -> bool:
        if not self._current_user:
            return False
        return self._current_user.has_permission(perm)

    # ------------------------------------------------------------------
    # QUẢN LÝ NGƯỜI DÙNG

    def get_all_users(self) -> list[User]:
        rows = db.fetch_all("SELECT * FROM users ORDER BY full_name")
        return [User.from_dict(r) for r in rows]

    def add_user(self, username: str, plain_password: str,
                 full_name: str, role: str) -> int:
        if db.fetch_one("SELECT id FROM users WHERE username=?", (username,)):
            raise ValueError(f"Tên đăng nhập '{username}' đã tồn tại.")
        return db.execute(
            "INSERT INTO users (username, password, full_name, role) VALUES (?,?,?,?)",
            (username, self.hash_password(plain_password), full_name, role)
        )

    def change_password(self, user_id: int, old_plain: str, new_plain: str) -> bool:
        hashed_old = self.hash_password(old_plain)
        row = db.fetch_one("SELECT id FROM users WHERE id=? AND password=?", (user_id, hashed_old))
        if not row:
            raise ValueError("Mật khẩu cũ không đúng.")
        db.execute(
            "UPDATE users SET password=? WHERE id=?",
            (self.hash_password(new_plain), user_id)
        )
        return True

    def admin_reset_password(self, user_id: int, new_plain: str):
        db.execute(
            "UPDATE users SET password=? WHERE id=?",
            (self.hash_password(new_plain), user_id)
        )

    def toggle_user_status(self, user_id: int):
        db.execute(
            "UPDATE users SET is_active = CASE WHEN is_active=1 THEN 0 ELSE 1 END WHERE id=?",
            (user_id,)
        )

    def update_role(self, user_id: int, role: str):
        db.execute("UPDATE users SET role=? WHERE id=?", (role, user_id))


auth = AuthModule()
