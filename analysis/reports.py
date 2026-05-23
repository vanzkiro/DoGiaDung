"""
analysis/reports.py
Phân tích dữ liệu doanh thu, lợi nhuận, tồn kho bằng Pandas.
"""
try:
    import pandas as pd
    PANDAS_AVAILABLE = True
except ImportError:
    PANDAS_AVAILABLE = False

from database.db_manager import db
from datetime import datetime, timedelta


class ReportsModule:

    # ------------------------------------------------------------------ #
    # DOANH THU & LỢI NHUẬN
    # ------------------------------------------------------------------ #

    def revenue_by_period(self, start_date: str, end_date: str) -> dict:
        """
        Tổng hợp doanh thu và lợi nhuận theo khoảng thời gian.
        Doanh thu thực = tổng đơn hàng - tổng tiền hoàn trả.
        start_date, end_date: format 'YYYY-MM-DD'
        """
        rows = db.fetch_all(
            """SELECT o.created_at, o.final_amount,
                      SUM(oi.price_import * oi.quantity) as cost
               FROM orders o
               JOIN order_items oi ON o.id = oi.order_id
               WHERE o.status='Completed'
                 AND date(o.created_at) BETWEEN ? AND ?
               GROUP BY o.id""",
            (start_date, end_date)
        )
        if not rows:
            return {"revenue": 0, "gross_revenue": 0, "total_refund": 0,
                    "cost": 0, "profit": 0, "order_count": 0, "rows": []}

        refund_row = db.fetch_one(
            """SELECT COALESCE(SUM(total_refund), 0) as total_refund
               FROM return_orders
               WHERE status='completed'
                 AND date(created_at) BETWEEN ? AND ?""",
            (start_date, end_date)
        )
        total_refund   = refund_row["total_refund"] if refund_row else 0
        gross_revenue  = sum(r["final_amount"] for r in rows)
        revenue        = gross_revenue - total_refund
        cost           = sum(r["cost"] or 0 for r in rows)
        return {
            "revenue":       revenue,
            "gross_revenue": gross_revenue,
            "total_refund":  total_refund,
            "cost":          cost,
            "profit":        revenue - cost,
            "order_count":   len(rows),
            "rows":          rows
        }

    def revenue_by_day(self, start_date: str, end_date: str) -> list[dict]:
        """Doanh thu thuần theo ngày (đã trừ hoàn trả)."""
        rows = db.fetch_all(
            """SELECT date(o.created_at) as day,
                      SUM(o.final_amount) as gross_revenue,
                      COUNT(*) as orders
               FROM orders o
               WHERE o.status='Completed'
                 AND date(o.created_at) BETWEEN ? AND ?
               GROUP BY date(o.created_at)
               ORDER BY day""",
            (start_date, end_date)
        )
        refund_rows = db.fetch_all(
            """SELECT date(created_at) as day,
                      COALESCE(SUM(total_refund), 0) as total_refund
               FROM return_orders
               WHERE status='completed'
                 AND date(created_at) BETWEEN ? AND ?
               GROUP BY date(created_at)""",
            (start_date, end_date)
        )
        refund_map = {r["day"]: r["total_refund"] for r in refund_rows}
        for r in rows:
            refund = refund_map.get(r["day"], 0)
            r["total_refund"] = refund
            r["revenue"] = (r["gross_revenue"] or 0) - refund
        return rows

    def revenue_by_month(self, year: int) -> list[dict]:
        """Doanh thu thuần theo tháng (đã trừ hoàn trả)."""
        rows = db.fetch_all(
            """SELECT strftime('%m', created_at) as month,
                      SUM(final_amount) as gross_revenue, COUNT(*) as orders
               FROM orders WHERE status='Completed'
                 AND strftime('%Y', created_at)=?
               GROUP BY month ORDER BY month""",
            (str(year),)
        )
        refund_rows = db.fetch_all(
            """SELECT strftime('%m', created_at) as month,
                      COALESCE(SUM(total_refund), 0) as total_refund
               FROM return_orders
               WHERE status='completed'
                 AND strftime('%Y', created_at)=?
               GROUP BY month""",
            (str(year),)
        )
        refund_map = {r["month"]: r["total_refund"] for r in refund_rows}
        for r in rows:
            refund = refund_map.get(r["month"], 0)
            r["total_refund"] = refund
            r["revenue"] = (r["gross_revenue"] or 0) - refund
        return rows

    def top_products(self, limit: int = 10, start_date: str = None, end_date: str = None) -> list[dict]:
        """Top sản phẩm bán chạy nhất."""
        sql = """SELECT p.name, p.code, SUM(oi.quantity) as total_qty,
                        SUM(oi.subtotal) as total_revenue
                 FROM order_items oi
                 JOIN products p ON oi.product_id=p.id
                 JOIN orders o ON oi.order_id=o.id
                 WHERE o.status='Completed'"""
        params = []
        if start_date and end_date:
            sql += " AND date(o.created_at) BETWEEN ? AND ?"
            params += [start_date, end_date]
        sql += f" GROUP BY oi.product_id ORDER BY total_qty DESC LIMIT {limit}"
        return db.fetch_all(sql, tuple(params))

    # ------------------------------------------------------------------ #
    # TỒN KHO
    # ------------------------------------------------------------------ #

    def inventory_summary(self) -> dict:
        rows = db.fetch_all(
            """SELECT p.id, p.code, p.name, p.category, p.stock_qty,
                      p.price_import, p.price_sell,
                      (p.stock_qty * p.price_import) as stock_value
               FROM products p WHERE p.is_active=1
               ORDER BY p.stock_qty ASC"""
        )
        total_value = sum(r["stock_value"] or 0 for r in rows)
        from config import LOW_STOCK_THRESHOLD
        low_stock = [r for r in rows if r["stock_qty"] <= LOW_STOCK_THRESHOLD]
        return {
            "products": rows,
            "total_value": total_value,
            "low_stock": low_stock,
            "total_products": len(rows)
        }

    def stock_movement(self, product_id: int = None) -> list[dict]:
        if product_id:
            return db.fetch_all(
                """SELECT sl.*, p.name as product_name
                   FROM stock_logs sl JOIN products p ON sl.product_id=p.id
                   WHERE sl.product_id=? ORDER BY sl.created_at DESC""",
                (product_id,)
            )
        return db.fetch_all(
            """SELECT sl.*, p.name as product_name
               FROM stock_logs sl JOIN products p ON sl.product_id=p.id
               ORDER BY sl.created_at DESC LIMIT 500"""
        )

    # ------------------------------------------------------------------ #
    # KHÁCH HÀNG
    # ------------------------------------------------------------------ #

    def top_customers(self, limit: int = 10) -> list[dict]:
        return db.fetch_all(
            """SELECT c.full_name, c.phone,
                      COUNT(o.id) as order_count,
                      SUM(o.final_amount) as total_spent
               FROM customers c
               JOIN orders o ON c.id=o.customer_id
               WHERE o.status='Completed'
               GROUP BY c.id ORDER BY total_spent DESC LIMIT ?""",
            (limit,)
        )

    # ------------------------------------------------------------------ #
    # PANDAS DATAFRAMES (nếu Pandas được cài)
    # ------------------------------------------------------------------ #

    def get_revenue_dataframe(self, start_date: str, end_date: str):
        if not PANDAS_AVAILABLE:
            return None
        data = self.revenue_by_day(start_date, end_date)
        if not data:
            return None
        df = pd.DataFrame(data)
        df["day"] = pd.to_datetime(df["day"])
        df = df.set_index("day")
        return df

    def get_inventory_dataframe(self):
        if not PANDAS_AVAILABLE:
            return None
        summary = self.inventory_summary()
        return pd.DataFrame(summary["products"])


reports = ReportsModule()
