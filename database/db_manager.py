import sqlite3
import os
from config import DATABASE_PATH, SCHEMA_PATH


class DatabaseManager:
    """Quản lý kết nối và thực thi SQL với hỗ trợ Transaction."""

    def __init__(self):
        self._conn = None
        self._ensure_db()

    def _ensure_db(self):
        """Tạo database nếu chưa tồn tại."""
        os.makedirs(os.path.dirname(DATABASE_PATH), exist_ok=True)
        conn = sqlite3.connect(DATABASE_PATH)
        conn.execute("PRAGMA foreign_keys = ON")
        with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
            conn.executescript(f.read())
        conn.commit()
        conn.close()

    def get_connection(self, fk: bool = True):
        """Trả về kết nối SQLite với row_factory."""
        conn = sqlite3.connect(DATABASE_PATH)
        conn.row_factory = sqlite3.Row
        # fk=False dùng khi cần tắt FK trước BEGIN (PRAGMA phải trước BEGIN)
        conn.execute(f"PRAGMA foreign_keys = {'ON' if fk else 'OFF'}")
        return conn

    # ------------------------------------------------------------------ #
    #  CÁC PHƯƠNG THỨC TRUY VẤN CƠ BẢN
    # ------------------------------------------------------------------ #

    def fetch_all(self, sql: str, params: tuple = ()) -> list:
        """Truy vấn nhiều hàng, trả về list[dict]."""
        with self.get_connection() as conn:
            cur = conn.execute(sql, params)
            return [dict(row) for row in cur.fetchall()]

    def fetch_one(self, sql: str, params: tuple = ()):
        """Truy vấn một hàng, trả về dict hoặc None."""
        with self.get_connection() as conn:
            cur = conn.execute(sql, params)
            row = cur.fetchone()
            return dict(row) if row else None

    def execute(self, sql: str, params: tuple = ()) -> int:
        """Thực thi INSERT/UPDATE/DELETE, trả về lastrowid."""
        with self.get_connection() as conn:
            cur = conn.execute(sql, params)
            conn.commit()
            return cur.lastrowid

    def execute_many(self, sql: str, params_list: list) -> None:
        """Thực thi nhiều lệnh cùng loại (batch)."""
        with self.get_connection() as conn:
            conn.executemany(sql, params_list)
            conn.commit()

    # ------------------------------------------------------------------ #
    #  TRANSACTION (quan trọng cho Đơn hàng + Kho)
    # ------------------------------------------------------------------ #

    def begin_transaction(self, fk: bool = True):
        """
        Bắt đầu transaction, trả về connection để dùng tiếp.

        Tham số:
            fk=True  → bật FOREIGN KEY (mặc định, an toàn)
            fk=False → tắt FOREIGN KEY TRƯỚC khi BEGIN
                       (dùng khi cần DELETE + INSERT lại trong cùng transaction
                        mà không vi phạm FK tạm thời, ví dụ: update_order)
        """
        conn = self.get_connection(fk=fk)   # PRAGMA phải trước BEGIN
        conn.isolation_level = None          # Chuyển sang manual commit
        conn.execute("BEGIN")
        return conn

    @staticmethod
    def commit(conn):
        conn.execute("COMMIT")
        conn.close()

    @staticmethod
    def rollback(conn):
        try:
            conn.execute("ROLLBACK")
        except Exception:
            pass
        finally:
            conn.close()

    # ------------------------------------------------------------------ #
    #  TIỆN ÍCH
    # ------------------------------------------------------------------ #

    def table_exists(self, table_name: str) -> bool:
        row = self.fetch_one(
            "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
            (table_name,)
        )
        return row is not None

    def get_last_insert_id(self, table: str) -> int:
        row = self.fetch_one(f"SELECT MAX(id) as id FROM {table}")
        return row["id"] if row else 0


# Singleton instance dùng chung toàn app
db = DatabaseManager()