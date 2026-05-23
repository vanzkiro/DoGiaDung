"""
modules/partners.py
Quản lý Khách hàng (UC3) và Nhà cung cấp (UC4).
"""
from database.db_manager import db
from models.customer import Customer
from models.supplier import Supplier


# ── Hạng khách hàng theo tổng chi tiêu ──────────────────────
CUSTOMER_TIERS = [
    (10_000_000,  "🥇 Vàng",   "#D4AC0D", "#FEF9E7"),   # >= 10 triệu
    (5_000_000,   "🥈 Bạc",    "#7F8C8D", "#F2F3F4"),   # >= 5 triệu
    (1_000_000,     "🥉 Đồng",   "#A04000", "#FDFEFE"),   # >= 1 triệu
    (0,           "👤 Thường", "#2980B9", "#EBF5FB"),   # còn lại
]

def get_customer_tier(total_spent: float) -> tuple[str, str, str]:
    """Trả về (nhãn, màu chữ, màu nền) theo tổng chi tiêu."""
    for threshold, label, color, bg in CUSTOMER_TIERS:
        if total_spent >= threshold:
            return label, color, bg
    return "👤 Thường", "#2980B9", "#EBF5FB"


class CustomerModule:

    def get_all(self) -> list[Customer]:
        rows = db.fetch_all("SELECT * FROM customers WHERE is_active=1 ORDER BY full_name")
        return [Customer.from_dict(r) for r in rows]

    def get_inactive(self) -> list[Customer]:
        rows = db.fetch_all("SELECT * FROM customers WHERE is_active=0 ORDER BY full_name")
        return [Customer.from_dict(r) for r in rows]

    def search(self, keyword: str) -> list[Customer]:
        kw = f"%{keyword}%"
        rows = db.fetch_all(
            """SELECT * FROM customers WHERE is_active=1
               AND (full_name LIKE ? OR phone LIKE ? OR address LIKE ?)
               ORDER BY full_name""",
            (kw, kw, kw)
        )
        return [Customer.from_dict(r) for r in rows]

    def get_by_id(self, cid: int) -> Customer | None:
        row = db.fetch_one("SELECT * FROM customers WHERE id=?", (cid,))
        return Customer.from_dict(row) if row else None

    def get_by_phone(self, phone: str) -> Customer | None:
        row = db.fetch_one("SELECT * FROM customers WHERE phone=?", (phone,))
        return Customer.from_dict(row) if row else None

    def add(self, c: Customer) -> int:
        if db.fetch_one("SELECT id FROM customers WHERE phone=?", (c.phone,)):
            raise ValueError(f"Số điện thoại '{c.phone}' đã tồn tại.")
        return db.execute(
            "INSERT INTO customers (phone, full_name, address, email, note) VALUES (?,?,?,?,?)",
            (c.phone, c.full_name, c.address, c.email, c.note)
        )

    def update(self, c: Customer) -> bool:
        
        row = db.fetch_one("SELECT id FROM customers WHERE phone=? AND id!=?", (c.phone, c.id))
        if row:
            raise ValueError(f"Số điện thoại '{c.phone}' đã thuộc về khách hàng khác.")
        db.execute(
            "UPDATE customers SET phone=?, full_name=?, address=?, email=?, note=? WHERE id=?",
            (c.phone, c.full_name, c.address, c.email, c.note, c.id)
        )
        return True

    def soft_delete(self, cid: int):
        db.execute("UPDATE customers SET is_active=0 WHERE id=?", (cid,))

    def restore(self, cid: int):
        db.execute("UPDATE customers SET is_active=1 WHERE id=?", (cid,))

    def get_purchase_history(self, cid: int) -> list[dict]:
        return db.fetch_all(
            """SELECT o.order_code, o.final_amount, o.status, o.created_at
               FROM orders o WHERE o.customer_id=?
               ORDER BY o.created_at DESC""",
            (cid,)
        )

    def get_total_spent(self, cid: int) -> float:
        row = db.fetch_one(
            "SELECT SUM(final_amount) as total FROM orders WHERE customer_id=? AND status='Completed'",
            (cid,)
        )
        return row["total"] or 0.0 if row else 0.0

    def get_all_with_spent(self) -> list[dict]:
        """Lấy tất cả KH kèm tổng chi tiêu — dùng cho bảng phân hạng."""
        rows = db.fetch_all(
            """SELECT c.*,
                      COALESCE(SUM(CASE WHEN o.status='Completed'
                                   THEN o.final_amount ELSE 0 END), 0) AS total_spent
               FROM customers c
               LEFT JOIN orders o ON c.id = o.customer_id
               WHERE c.is_active = 1
               GROUP BY c.id
               ORDER BY total_spent DESC"""
        )
        return rows

    def search_with_spent(self, keyword: str) -> list[dict]:
        """Tìm KH kèm tổng chi tiêu."""
        kw = f"%{keyword}%"
        rows = db.fetch_all(
            """SELECT c.*,
                      COALESCE(SUM(CASE WHEN o.status='Completed'
                                   THEN o.final_amount ELSE 0 END), 0) AS total_spent
               FROM customers c
               LEFT JOIN orders o ON c.id = o.customer_id
               WHERE c.is_active = 1
                 AND (c.full_name LIKE ? OR c.phone LIKE ? OR c.address LIKE ?)
               GROUP BY c.id
               ORDER BY total_spent DESC""",
            (kw, kw, kw)
        )
        return rows


class SupplierModule:

    def get_all(self) -> list[Supplier]:
        rows = db.fetch_all("SELECT * FROM suppliers WHERE is_active=1 ORDER BY name")
        return [Supplier.from_dict(r) for r in rows]

    def get_inactive(self) -> list[Supplier]:
        rows = db.fetch_all("SELECT * FROM suppliers WHERE is_active=0 ORDER BY name")
        return [Supplier.from_dict(r) for r in rows]

    def search(self, keyword: str) -> list[Supplier]:
        kw = f"%{keyword}%"
        rows = db.fetch_all(
            """SELECT * FROM suppliers WHERE is_active=1
               AND (name LIKE ? OR code LIKE ? OR phone LIKE ?)
               ORDER BY name""",
            (kw, kw, kw)
        )
        return [Supplier.from_dict(r) for r in rows]

    def get_by_id(self, sid: int) -> Supplier | None:
        row = db.fetch_one("SELECT * FROM suppliers WHERE id=?", (sid,))
        return Supplier.from_dict(row) if row else None

    def add(self, s: Supplier) -> int:
        if db.fetch_one("SELECT id FROM suppliers WHERE code=?", (s.code,)):
            raise ValueError(f"Mã nhà cung cấp '{s.code}' đã tồn tại.")
        return db.execute(
            "INSERT INTO suppliers (code, name, phone, address, email, note) VALUES (?,?,?,?,?,?)",
            (s.code, s.name, s.phone, s.address, s.email, s.note)
        )

    def update(self, s: Supplier) -> bool:
        db.execute(
            "UPDATE suppliers SET name=?, phone=?, address=?, email=?, note=? WHERE id=?",
            (s.name, s.phone, s.address, s.email, s.note, s.id)
        )
        return True

    def soft_delete(self, sid: int):
        db.execute("UPDATE suppliers SET is_active=0 WHERE id=?", (sid,))

    def restore(self, sid: int):
        db.execute("UPDATE suppliers SET is_active=1 WHERE id=?", (sid,))


customer_module = CustomerModule()
supplier_module = SupplierModule()