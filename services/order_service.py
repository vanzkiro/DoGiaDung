"""
services/order_service.py
Logic nghiệp vụ Đơn hàng (UC6 + UC7): Tạo, Sửa, Xác nhận, Hủy, Thanh toán đơn hàng.
Phối hợp với inventory_service để xuất kho khi xác nhận.

Thay đổi v2:
  - Bỏ hoàn toàn trạng thái Pending
  - Tạo đơn mới → thẳng Confirmed (Chờ thanh toán) + xuất kho luôn
  - update_order: cho phép sửa đơn Confirmed (hoàn kho cũ → xuất kho mới)
  - confirm_order: giữ lại để tương thích nhưng chỉ là no-op nếu đã Confirmed
"""
from datetime import datetime
from database.db_manager import db
from models.order import Order, OrderItem
from services.inventory_service import inventory_service
from config import (ORDER_STATUS_PENDING, ORDER_STATUS_CONFIRMED,
                    ORDER_STATUS_COMPLETED, ORDER_STATUS_CANCELLED)


class OrderService:

    def _gen_order_code(self) -> str:
        return f"DH{datetime.now().strftime('%Y%m%d%H%M%S%f')}"

    # ----------------------------------------------------------------
    # TẠO ĐƠN HÀNG → Confirmed + xuất kho luôn
    # ----------------------------------------------------------------

    def create_order(self, customer_id: int, items: list[dict],
                     discount: float, note: str, user_id: int,
                     status: str = None) -> int:
        """
        Tạo đơn hàng mới với trạng thái Confirmed (Chờ thanh toán).
        Xuất kho ngay khi tạo.
        items = [{"product_id": int, "quantity": int, "price_sell": float, "price_import": float}]
        Trả về order_id.
        """
        if not items:
            raise ValueError("Đơn hàng phải có ít nhất 1 sản phẩm.")

        # Luôn dùng Confirmed, bỏ qua tham số status cũ
        initial_status = ORDER_STATUS_CONFIRMED

        total = sum(i["quantity"] * i["price_sell"] for i in items)
        final = total - discount
        order_code = self._gen_order_code()

        conn = db.begin_transaction()
        try:
            # Kiểm tra tồn kho trước
            for item in items:
                row = conn.execute(
                    "SELECT stock_qty, name FROM products WHERE id=?",
                    (item["product_id"],)
                ).fetchone()
                if not row or row["stock_qty"] < item["quantity"]:
                    pname = row["name"] if row else f"ID={item['product_id']}"
                    avail = row["stock_qty"] if row else 0
                    raise ValueError(
                        f"'{pname}' không đủ tồn kho (còn {avail}, cần {item['quantity']})"
                    )

            # Tạo đơn hàng
            cur = conn.execute(
                """INSERT INTO orders
                   (order_code, customer_id, user_id, total_amount, discount,
                    final_amount, status, note)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (order_code, customer_id, user_id, total, discount, final,
                 initial_status, note)
            )
            order_id = cur.lastrowid

            # Thêm sản phẩm vào đơn
            for item in items:
                subtotal = item["quantity"] * item["price_sell"]
                conn.execute(
                    """INSERT INTO order_items
                       (order_id, product_id, quantity, price_sell, price_import, subtotal)
                       VALUES (?,?,?,?,?,?)""",
                    (order_id, item["product_id"], item["quantity"],
                     item["price_sell"], item.get("price_import", 0), subtotal)
                )

            # Xuất kho ngay
            for item in items:
                pid = item["product_id"]
                qty = item["quantity"]
                row = conn.execute(
                    "SELECT stock_qty FROM products WHERE id=?", (pid,)
                ).fetchone()
                qty_before = row["stock_qty"]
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
                     order_id, "order", f"Xuất kho đơn {order_code}", user_id)
                )

            db.commit(conn)

            # Tự khôi phục khách hàng nếu đang bị ẩn
            if customer_id:
                db.execute(
                    "UPDATE customers SET is_active=1 WHERE id=? AND is_active=0",
                    (customer_id,)
                )

            return order_id

        except Exception as e:
            db.rollback(conn)
            raise RuntimeError(f"Lỗi tạo đơn hàng: {e}")

    # ----------------------------------------------------------------
    # XÁC NHẬN ĐƠN — giữ lại để tương thích, không làm gì nếu đã Confirmed
    # ----------------------------------------------------------------

    def confirm_order(self, order_id: int, user_id: int) -> None:
        """
        Tương thích ngược. Đơn mới đã là Confirmed khi tạo nên hàm này
        chỉ xử lý đơn Pending cũ (nếu còn trong DB).
        """
        order = self.get_order_detail(order_id)
        if not order:
            raise ValueError("Không tìm thấy đơn hàng.")

        # Nếu đã Confirmed rồi thì không cần làm gì
        if order.status == ORDER_STATUS_CONFIRMED:
            return

        if order.status != ORDER_STATUS_PENDING:
            raise ValueError(
                f"Không thể xác nhận đơn ở trạng thái: {order.status}"
            )

        # Xử lý đơn Pending cũ: xuất kho + chuyển Confirmed
        conn = db.begin_transaction()
        try:
            for item in order.items:
                pid = item.product_id
                qty = item.quantity
                row = conn.execute(
                    "SELECT stock_qty, name FROM products WHERE id=?", (pid,)
                ).fetchone()
                if not row or row["stock_qty"] < qty:
                    pname = row["name"] if row else f"ID={pid}"
                    avail = row["stock_qty"] if row else 0
                    raise ValueError(
                        f"'{pname}' không đủ tồn kho (còn {avail}, cần {qty})"
                    )
                qty_before = row["stock_qty"]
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
                     order_id, "order", f"Xuất kho đơn {order.order_code}", user_id)
                )

            conn.execute(
                "UPDATE orders SET status=?, updated_at=datetime('now','localtime') WHERE id=?",
                (ORDER_STATUS_CONFIRMED, order_id)
            )
            db.commit(conn)

        except Exception as e:
            db.rollback(conn)
            raise RuntimeError(f"Lỗi xác nhận đơn: {e}")

    # ----------------------------------------------------------------
    # THANH TOÁN (Confirmed → Completed)
    # ----------------------------------------------------------------
    def complete_payment(self, order_id: int, paid_amount: float,
                        payment_method: str = "Tiền mặt") -> tuple[float, str]:
        order = self.get_by_id(order_id)
        if not order:
            raise ValueError("Không tìm thấy đơn hàng.")
        if order.status != ORDER_STATUS_CONFIRMED:
            raise ValueError("Chỉ thanh toán được đơn hàng ở trạng thái Chờ thanh toán.")
        if paid_amount < order.final_amount:
            raise ValueError("Số tiền thanh toán không đủ.")

        invoice_code = f"HD{datetime.now().strftime('%Y%m%d%H%M%S%f')}"
        
        # Tính % giảm giá từ total_amount và discount
        discount_pct = round(
            (order.discount / order.total_amount * 100) if order.total_amount > 0 else 0,
            1
        )

        conn = db.begin_transaction()
        try:
            conn.execute(
                """UPDATE orders SET paid_amount=?, status=?,
                updated_at=datetime('now','localtime') WHERE id=?""",
                (paid_amount, ORDER_STATUS_COMPLETED, order_id)
            )
            conn.execute(
                """INSERT INTO invoices
                (invoice_code, order_id, customer_id, user_id,
                    total_amount, discount, discount_pct, final_amount, paid_amount,
                    payment_method, note)
                VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (invoice_code, order_id, order.customer_id, order.user_id,
                order.total_amount, order.discount, discount_pct,   # ← THÊM discount_pct
                order.final_amount, paid_amount, payment_method, order.note)
            )
            db.commit(conn)
        except Exception as e:
            db.rollback(conn)
            raise RuntimeError(f"Lỗi thanh toán: {e}")

        change = paid_amount - order.final_amount
        return change, invoice_code

    # ----------------------------------------------------------------
    # HỦY ĐƠN HÀNG
    # ----------------------------------------------------------------

    def cancel_order(self, order_id: int, user_id: int) -> None:
        order = self.get_order_detail(order_id)
        if not order:
            raise ValueError("Không tìm thấy đơn hàng.")
        if order.status == ORDER_STATUS_COMPLETED:
            raise ValueError("Không thể hủy đơn hàng đã hoàn thành.")
        if order.status == ORDER_STATUS_CANCELLED:
            raise ValueError("Đơn hàng đã được hủy trước đó.")

        conn = db.begin_transaction()
        try:
            # Đơn Confirmed đã xuất kho → hoàn kho khi hủy
            if order.status in (ORDER_STATUS_CONFIRMED, ORDER_STATUS_PENDING):
                for item in order.items:
                    pid = item.product_id
                    qty = item.quantity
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
                         order_id, "order",
                         f"Hoàn kho hủy đơn {order.order_code}", user_id)
                    )

            conn.execute(
                "UPDATE orders SET status=?, updated_at=datetime('now','localtime') WHERE id=?",
                (ORDER_STATUS_CANCELLED, order_id)
            )
            db.commit(conn)
        except Exception as e:
            db.rollback(conn)
            raise RuntimeError(f"Lỗi hủy đơn: {e}")

    # ----------------------------------------------------------------
    # CẬP NHẬT ĐƠN (Confirmed — hoàn kho cũ, xuất kho mới)
    # ----------------------------------------------------------------

    def update_order(self, order_id: int, customer_id: int, items: list[dict],
                     discount: float, note: str) -> None:
        """
        Cập nhật đơn hàng Confirmed:
        1. Hoàn kho các sản phẩm cũ
        2. Kiểm tra & xuất kho sản phẩm mới
        3. Cập nhật DB
        """
        order = self.get_order_detail(order_id)
        if not order:
            raise ValueError("Không tìm thấy đơn hàng.")
        if order.status not in (ORDER_STATUS_CONFIRMED, ORDER_STATUS_PENDING):
            raise ValueError(
                f"Chỉ cập nhật được đơn hàng đang chờ thanh toán "
                f"(hiện tại: {order.status})."
            )

        total = sum(i["quantity"] * i["price_sell"] for i in items)
        final = total - discount

        # fk=False: tắt FOREIGN KEY *trước* BEGIN để tránh lỗi khi
        # DELETE order_items cũ rồi INSERT lại trong cùng transaction
        conn = db.begin_transaction(fk=False)
        try:
            # ── Bước 1: Hoàn kho sản phẩm cũ ──────────────────────────
            for old_item in order.items:
                pid = old_item.product_id
                qty = old_item.quantity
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
                     order_id, "order",
                     f"Hoàn kho sửa đơn {order.order_code}", 0)
                )

            # ── Bước 2: Kiểm tra tồn kho mới ───────────────────────────
            for item in items:
                row = conn.execute(
                    "SELECT stock_qty, name FROM products WHERE id=?",
                    (item["product_id"],)
                ).fetchone()
                if not row or row["stock_qty"] < item["quantity"]:
                    pname = row["name"] if row else f"ID={item['product_id']}"
                    avail = row["stock_qty"] if row else 0
                    raise ValueError(
                        f"'{pname}' không đủ tồn kho (còn {avail}, cần {item['quantity']})"
                    )

            # ── Bước 3: Cập nhật đơn hàng ──────────────────────────────
            conn.execute(
                """UPDATE orders
                   SET customer_id=?, total_amount=?, discount=?, final_amount=?,
                       note=?, updated_at=datetime('now','localtime')
                   WHERE id=?""",
                (customer_id, total, discount, final, note, order_id)
            )
            conn.execute("DELETE FROM order_items WHERE order_id=?", (order_id,))
            for item in items:
                subtotal = item["quantity"] * item["price_sell"]
                conn.execute(
                    """INSERT INTO order_items
                       (order_id, product_id, quantity, price_sell, price_import, subtotal)
                       VALUES (?,?,?,?,?,?)""",
                    (order_id, item["product_id"], item["quantity"],
                     item["price_sell"], item.get("price_import", 0), subtotal)
                )

            # ── Bước 4: Xuất kho sản phẩm mới ──────────────────────────
            for item in items:
                pid = item["product_id"]
                qty = item["quantity"]
                row = conn.execute(
                    "SELECT stock_qty FROM products WHERE id=?", (pid,)
                ).fetchone()
                qty_before = row["stock_qty"]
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
                     order_id, "order",
                     f"Xuất kho sửa đơn {order.order_code}", 0)
                )

            db.commit(conn)

        except Exception as e:
            db.rollback(conn)
            raise RuntimeError(f"Lỗi cập nhật đơn: {e}")

    # ----------------------------------------------------------------
    # ----------------------------------------------------------------

    def get_by_id(self, order_id: int) -> Order | None:
        row = db.fetch_one(
            """SELECT o.*, c.full_name as customer_name, c.phone as customer_phone
               FROM orders o LEFT JOIN customers c ON o.customer_id=c.id
               WHERE o.id=?""",
            (order_id,)
        )
        return Order.from_dict(row) if row else None

    def get_order_detail(self, order_id: int) -> Order | None:
        order = self.get_by_id(order_id)
        if not order:
            return None
        rows = db.fetch_all(
            """SELECT oi.*, p.name as product_name, p.code as product_code,
               p.warranty_months as warranty_months
               FROM order_items oi JOIN products p ON oi.product_id=p.id
               WHERE oi.order_id=?""",
            (order_id,)
        )
        order.items = [OrderItem.from_dict(r) for r in rows]
        return order

    def get_all(self, status: str = None, limit: int = 200) -> list[Order]:
        if status:
            rows = db.fetch_all(
                """SELECT o.*, c.full_name as customer_name, c.phone as customer_phone
                   FROM orders o LEFT JOIN customers c ON o.customer_id=c.id
                   WHERE o.status=? ORDER BY o.created_at DESC LIMIT ?""",
                (status, limit)
            )
        else:
            rows = db.fetch_all(
                """SELECT o.*, c.full_name as customer_name, c.phone as customer_phone
                   FROM orders o LEFT JOIN customers c ON o.customer_id=c.id
                   ORDER BY o.created_at DESC LIMIT ?""",
                (limit,)
            )
        return [Order.from_dict(r) for r in rows]

    def search(self, keyword: str) -> list[Order]:
        kw = f"%{keyword}%"
        rows = db.fetch_all(
            """SELECT o.*, c.full_name as customer_name, c.phone as customer_phone
               FROM orders o LEFT JOIN customers c ON o.customer_id=c.id
               WHERE o.order_code LIKE ? OR c.full_name LIKE ? OR c.phone LIKE ?
               ORDER BY o.created_at DESC""",
            (kw, kw, kw)
        )
        return [Order.from_dict(r) for r in rows]

    # ----------------------------------------------------------------
    # HÓA ĐƠN
    # ----------------------------------------------------------------

    def get_invoice_by_order(self, order_id: int) -> dict | None:
        return db.fetch_one(
            """SELECT inv.*, c.full_name as customer_name, c.phone as customer_phone,
                      c.address as customer_address
               FROM invoices inv
               LEFT JOIN customers c ON inv.customer_id=c.id
               WHERE inv.order_id=?""",
            (order_id,)
        )

    def get_invoice_by_code(self, invoice_code: str) -> dict | None:
        return db.fetch_one(
            """SELECT inv.*, c.full_name as customer_name, c.phone as customer_phone,
                      c.address as customer_address
               FROM invoices inv
               LEFT JOIN customers c ON inv.customer_id=c.id
               WHERE inv.invoice_code=?""",
            (invoice_code,)
        )

    def get_all_invoices(self, limit: int = 200) -> list[dict]:
        return db.fetch_all(
            """SELECT inv.*, c.full_name as customer_name, c.phone as customer_phone
               FROM invoices inv
               LEFT JOIN customers c ON inv.customer_id=c.id
               ORDER BY inv.created_at DESC LIMIT ?""",
            (limit,)
        )


order_service = OrderService()