"""
services/return_service.py
Logic nghiệp vụ Hoàn hàng (UC9).

Luồng:
  1. Kiểm tra đơn hàng phải ở trạng thái Completed
  2. Kiểm tra số lượng hoàn không vượt quá số đã mua
  3. Tạo bản ghi return_orders + return_items
  4. Cộng lại tồn kho qua stock_logs
  5. Tính số tiền cần hoàn lại cho khách
  — Toàn bộ trong 1 SQL Transaction
"""
from datetime import datetime
from database.db_manager import db
from config import ORDER_STATUS_COMPLETED


class ReturnService:

    def _gen_return_code(self) -> str:
        return f"HH{datetime.now().strftime('%Y%m%d%H%M%S%f')}"

    # ----------------------------------------------------------------
    # TẠO PHIẾU HOÀN HÀNG
    # ----------------------------------------------------------------

    def create_return(self, order_id: int, items: list[dict],
                      reason: str, user_id: int) -> tuple[int, float, str]:
        """
        Tạo phiếu hoàn hàng cho đơn đã Completed.

        items = [{"order_item_id": int, "product_id": int,
                  "quantity": int, "price_sell": float}, ...]

        Trả về (return_id, refund_amount, return_code).
        """
        if not items:
            raise ValueError("Phiếu hoàn hàng phải có ít nhất 1 sản phẩm.")

        # Kiểm tra đơn hàng
        order = db.fetch_one(
            "SELECT id, order_code, status FROM orders WHERE id=?", (order_id,)
        )
        if not order:
            raise ValueError("Không tìm thấy đơn hàng.")
        if order["status"] != ORDER_STATUS_COMPLETED:
            raise ValueError("Chỉ có thể hoàn hàng cho đơn hàng đã hoàn thành (Completed).")

        # Kiểm tra số lượng hoàn không vượt quá số đã mua
        for item in items:
            oi = db.fetch_one(
                """SELECT oi.quantity, oi.price_sell, p.name,
                          COALESCE((
                              SELECT SUM(ri.quantity)
                              FROM return_items ri
                              JOIN return_orders ro ON ri.return_id = ro.id
                              WHERE ri.order_item_id = oi.id
                                AND ro.status = 'completed'
                          ), 0) AS already_returned
                   FROM order_items oi
                   JOIN products p ON oi.product_id = p.id
                   WHERE oi.id=? AND oi.order_id=?""",
                (item["order_item_id"], order_id)
            )
            if not oi:
                raise ValueError(f"Sản phẩm không thuộc đơn hàng này.")
            max_return = oi["quantity"] - oi["already_returned"]
            if item["quantity"] <= 0:
                raise ValueError(f"Số lượng hoàn phải lớn hơn 0.")
            if item["quantity"] > max_return:
                raise ValueError(
                    f"'{oi['name']}': số lượng hoàn ({item['quantity']}) "
                    f"vượt quá số có thể hoàn (còn {max_return})."
                )

        refund_amount = sum(i["quantity"] * i["price_sell"] for i in items)
        return_code = self._gen_return_code()

        conn = db.begin_transaction()
        try:
            # Tạo phiếu hoàn hàng
            cur = conn.execute(
                """INSERT INTO return_orders
                   (return_code, order_id, user_id, total_refund, reason, status)
                   VALUES (?,?,?,?,?,'completed')""",
                (return_code, order_id, user_id, refund_amount, reason)
            )
            return_id = cur.lastrowid

            # Xử lý từng sản phẩm hoàn
            for item in items:
                # Thêm chi tiết phiếu hoàn
                conn.execute(
                    """INSERT INTO return_items
                       (return_id, order_item_id, product_id, quantity, price_sell, subtotal)
                       VALUES (?,?,?,?,?,?)""",
                    (return_id, item["order_item_id"], item["product_id"],
                     item["quantity"], item["price_sell"],
                     item["quantity"] * item["price_sell"])
                )

                # Cộng lại tồn kho
                pid = item["product_id"]
                qty = item["quantity"]
                row = conn.execute(
                    "SELECT stock_qty FROM products WHERE id=?", (pid,)
                ).fetchone()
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
                     return_id, "return",
                     f"Hoàn hàng phiếu {return_code} — đơn {order['order_code']}", user_id)
                )

            db.commit(conn)
            return return_id, refund_amount, return_code

        except Exception as e:
            db.rollback(conn)
            raise RuntimeError(f"Lỗi tạo phiếu hoàn hàng: {e}")

    # ----------------------------------------------------------------
    # TRUY VẤN
    # ----------------------------------------------------------------

    def get_all(self, limit: int = 200) -> list[dict]:
        return db.fetch_all(
            """SELECT ro.*, o.order_code, c.full_name as customer_name,
                      c.phone as customer_phone,
                      u.full_name as staff_name
               FROM return_orders ro
               JOIN orders o ON ro.order_id = o.id
               LEFT JOIN customers c ON o.customer_id = c.id
               LEFT JOIN users u ON ro.user_id = u.id
               ORDER BY ro.created_at DESC LIMIT ?""",
            (limit,)
        )

    def get_by_id(self, return_id: int) -> dict | None:
        return db.fetch_one(
            """SELECT ro.*, o.order_code, c.full_name as customer_name,
                      c.phone as customer_phone
               FROM return_orders ro
               JOIN orders o ON ro.order_id = o.id
               LEFT JOIN customers c ON o.customer_id = c.id
               WHERE ro.id=?""",
            (return_id,)
        )

    def get_items(self, return_id: int) -> list[dict]:
        return db.fetch_all(
            """SELECT ri.*, p.name as product_name, p.code as product_code
               FROM return_items ri
               JOIN products p ON ri.product_id = p.id
               WHERE ri.return_id=?""",
            (return_id,)
        )

    def get_returnable_items(self, order_id: int) -> list[dict]:
        """Lấy danh sách sản phẩm trong đơn kèm số lượng còn có thể hoàn."""
        return db.fetch_all(
            """SELECT oi.id as order_item_id, oi.product_id, oi.quantity as sold_qty,
                      oi.price_sell, oi.subtotal,
                      p.name as product_name, p.code as product_code,
                      COALESCE((
                          SELECT SUM(ri.quantity)
                          FROM return_items ri
                          JOIN return_orders ro ON ri.return_id = ro.id
                          WHERE ri.order_item_id = oi.id
                            AND ro.status = 'completed'
                      ), 0) AS returned_qty
               FROM order_items oi
               JOIN products p ON oi.product_id = p.id
               WHERE oi.order_id=?""",
            (order_id,)
        )

    def search(self, keyword: str) -> list[dict]:
        kw = f"%{keyword}%"
        return db.fetch_all(
            """SELECT ro.*, o.order_code, c.full_name as customer_name,
                      c.phone as customer_phone
               FROM return_orders ro
               JOIN orders o ON ro.order_id = o.id
               LEFT JOIN customers c ON o.customer_id = c.id
               WHERE ro.return_code LIKE ? OR o.order_code LIKE ?
                  OR c.full_name LIKE ? OR c.phone LIKE ?
               ORDER BY ro.created_at DESC""",
            (kw, kw, kw, kw)
        )


return_service = ReturnService()
