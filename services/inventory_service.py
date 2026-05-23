"""
services/inventory_service.py
Logic nghiệp vụ Kho (UC5): Nhập kho, Xuất kho, Lịch sử tồn kho.
Đây là "trái tim" của hệ thống quản lý kho.
"""
from datetime import datetime
from database.db_manager import db
from models.stock_log import StockLog


class InventoryService:
    # NHẬP KHO (từ nhà cung cấp)-------------------------------

    def import_stock(self, supplier_id: int, items: list[dict], note: str, user_id: int) -> int:
        """
        Tạo phiếu nhập kho và cộng tồn kho.
        items = [{"product_id": int, "quantity": int, "price_import": float}, ...]
        Trả về receipt_id.
        """
        conn = db.begin_transaction()
        try:
            # Tạo mã phiếu nhập
            receipt_code = f"PN{datetime.now().strftime('%Y%m%d%H%M%S%f')}"
            total = sum(i["quantity"] * i["price_import"] for i in items)

            # Tạo phiếu nhập
            cur = conn.execute(
                """INSERT INTO import_receipts (receipt_code, supplier_id, user_id, total_amount, note)
                   VALUES (?,?,?,?,?)""",
                (receipt_code, supplier_id, user_id, total, note)
            )
            receipt_id = cur.lastrowid

            # Xử lý từng mặt hàng
            for item in items:
                pid = item["product_id"]
                qty = item["quantity"]
                price = item["price_import"]

                # Chi tiết phiếu nhập
                conn.execute(
                    """INSERT INTO import_items (receipt_id, product_id, quantity, price_import, subtotal)
                       VALUES (?,?,?,?,?)""",
                    (receipt_id, pid, qty, price, qty * price)
                )

                # Lấy tồn kho hiện tại
                row = conn.execute("SELECT stock_qty FROM products WHERE id=?", (pid,)).fetchone()
                qty_before = row["stock_qty"] if row else 0
                qty_after = qty_before + qty

                # Cộng tồn kho
                conn.execute(
                    """UPDATE products SET stock_qty=?, price_import=?,
                       updated_at=datetime('now','localtime') WHERE id=?""",
                    (qty_after, price, pid)
                )

                # Ghi log kho
                conn.execute(
                    """INSERT INTO stock_logs
                       (product_id, change_type, qty_change, qty_before, qty_after,
                        ref_id, ref_type, note, user_id)
                       VALUES (?,?,?,?,?,?,?,?,?)""",
                    (pid, "import", qty, qty_before, qty_after,
                     receipt_id, "import_receipt", f"Phiếu nhập {receipt_code}", user_id)
                )

            db.commit(conn)
            return receipt_id

        except Exception as e:
            db.rollback(conn)
            raise RuntimeError(f"Lỗi nhập kho: {e}")

    # XUẤT KHO (cho đơn hàng)-------------------------------
    def export_stock(self, order_id: int, items: list[dict], user_id: int, conn=None) -> None:
        """
        Trừ tồn kho khi xác nhận đơn hàng.
        Được gọi từ OrderService trong cùng 1 transaction.
        items = [{"product_id": int, "quantity": int}, ...]
        """
        manage_conn = conn is None
        if manage_conn:
            conn = db.begin_transaction()

        try:
            for item in items:
                pid = item["product_id"]
                qty = item["quantity"]

                row = conn.execute("SELECT stock_qty FROM products WHERE id=?", (pid,)).fetchone()
                if not row:
                    raise ValueError(f"Không tìm thấy sản phẩm ID={pid}")

                qty_before = row["stock_qty"]
                if qty_before < qty:
                    # Lấy tên sản phẩm để thông báo rõ hơn
                    p = conn.execute("SELECT name FROM products WHERE id=?", (pid,)).fetchone()
                    pname = p["name"] if p else f"ID={pid}"
                    raise ValueError(f"Sản phẩm '{pname}' không đủ tồn kho (còn {qty_before}, cần {qty})")

                qty_after = qty_before - qty

                conn.execute(
                    "UPDATE products SET stock_qty=?, updated_at=datetime('now','localtime') WHERE id=?",
                    (qty_after, pid)
                )

                conn.execute(
                    """INSERT INTO stock_logs
                       (product_id, change_type, qty_change, qty_before, qty_after,
                        ref_id, ref_type, note, user_id)
                       VALUES (?,?,?,?,?,?,?,?,?)""",
                    (pid, "export", -qty, qty_before, qty_after,
                     order_id, "order", f"Xuất kho cho đơn hàng ID={order_id}", user_id)
                )

            if manage_conn:
                db.commit(conn)

        except Exception:
            if manage_conn:
                db.rollback(conn)
            raise

    def reverse_export(self, order_id: int, items: list[dict], user_id: int, conn=None) -> None:
        """Hoàn kho khi hủy đơn hàng đã Confirmed."""
        manage_conn = conn is None
        if manage_conn:
            conn = db.begin_transaction()
        try:
            for item in items:
                pid = item["product_id"]
                qty = item["quantity"]
                row = conn.execute("SELECT stock_qty FROM products WHERE id=?", (pid,)).fetchone()
                qty_before = row["stock_qty"] if row else 0
                qty_after = qty_before + qty

                conn.execute(
                    "UPDATE products SET stock_qty=?, updated_at=datetime('now','localtime') WHERE id=?",
                    (qty_after, pid)
                )
                conn.execute(
                    """INSERT INTO stock_logs
                       (product_id, change_type, qty_change, qty_before, qty_after,
                        ref_id, ref_type, note, user_id)
                       VALUES (?,?,?,?,?,?,?,?,?)""",
                    (pid, "import", qty, qty_before, qty_after,
                     order_id, "order", f"Hoàn kho hủy đơn ID={order_id}", user_id)
                )
            if manage_conn:
                db.commit(conn)
        except Exception:
            if manage_conn:
                db.rollback(conn)
            raise

    # ------------------------------------------------------------------ #
    # KIỂM TRA TỒN KHO
    # ------------------------------------------------------------------ #

    def check_availability(self, product_id: int, quantity: int) -> tuple[bool, int]:
        """Trả về (đủ_hàng, tồn_kho_hiện_tại)."""
        row = db.fetch_one("SELECT stock_qty FROM products WHERE id=?", (product_id,))
        if not row:
            return False, 0
        current = row["stock_qty"]
        return current >= quantity, current

    # LỊCH SỬ KHO---------------------------------------

    def get_stock_logs(self, product_id: int = None, limit: int = 200) -> list[StockLog]:
        if product_id:
            rows = db.fetch_all(
                """SELECT sl.*, p.name as product_name,
                          COALESCE(u.full_name, 'Hệ thống') as user_name
                   FROM stock_logs sl
                   JOIN products p ON sl.product_id=p.id
                   LEFT JOIN users u ON sl.user_id=u.id
                   WHERE sl.product_id=?
                   ORDER BY sl.created_at DESC LIMIT ?""",
                (product_id, limit)
            )
        else:
            rows = db.fetch_all(
                """SELECT sl.*, p.name as product_name,
                          COALESCE(u.full_name, 'Hệ thống') as user_name
                   FROM stock_logs sl
                   JOIN products p ON sl.product_id=p.id
                   LEFT JOIN users u ON sl.user_id=u.id
                   ORDER BY sl.created_at DESC LIMIT ?""",
                (limit,)
            )
        return [StockLog.from_dict(r) for r in rows]

    def get_import_receipts(self) -> list[dict]:
        return db.fetch_all(
            """SELECT ir.*, s.name as supplier_name
               FROM import_receipts ir
               LEFT JOIN suppliers s ON ir.supplier_id=s.id
               ORDER BY ir.created_at DESC"""
        )

    def get_receipt_detail(self, receipt_id: int) -> list[dict]:
        return db.fetch_all(
            """SELECT ii.*, p.name as product_name, p.code as product_code
               FROM import_items ii JOIN products p ON ii.product_id=p.id
               WHERE ii.receipt_id=?""",
            (receipt_id,)
        )


inventory_service = InventoryService()
