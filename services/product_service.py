"""
services/product_service.py
Logic nghiệp vụ Sản phẩm (UC2): Thêm, Sửa, Xóa mềm sản phẩm.
"""
from datetime import datetime
from database.db_manager import db
from models.product import Product


class ProductService:

    # ------------------------------------------------------------------ 
    # CRUD

    def get_all(self, include_inactive: bool = False) -> list[Product]:
        sql = "SELECT * FROM products"
        if not include_inactive:
            sql += " WHERE is_active = 1"
        sql += " ORDER BY name"
        rows = db.fetch_all(sql)
        return [Product.from_dict(r) for r in rows]

    def search(self, keyword: str = "", category: str = None) -> list[Product]:
        """
        Tìm kiếm sản phẩm theo từ khóa và/hoặc danh mục.
        """
        kw = f"%{keyword}%" if keyword else None
        
        sql = "SELECT * FROM products WHERE 1=1"
        params = []

        # Lọc theo trạng thái active
        sql += " AND is_active = 1"

        # Lọc theo từ khóa
        if kw:
            sql += " AND (name LIKE ? OR code LIKE ? OR category LIKE ?)"
            params.extend([kw, kw, kw])

        # Lọc theo danh mục
        if category:
            sql += " AND category = ?"
            params.append(category)

        sql += " ORDER BY name"

        rows = db.fetch_all(sql, tuple(params))
        return [Product.from_dict(r) for r in rows]

    def get_by_id(self, product_id: int) -> Product | None:
        row = db.fetch_one("SELECT * FROM products WHERE id = ?", (product_id,))
        return Product.from_dict(row) if row else None

    def get_by_code(self, code: str) -> Product | None:
        row = db.fetch_one("SELECT * FROM products WHERE code = ?", (code,))
        return Product.from_dict(row) if row else None

    def add(self, p: Product) -> int:
        return db.execute(
            """INSERT INTO products
               (code, name, category, unit, price_import, price_sell, stock_qty,
                description, warranty_months, is_active)
               VALUES (?,?,?,?,?,?,?,?,?,1)""",
            (p.code, p.name, p.category, p.unit, p.price_import,
             p.price_sell, p.stock_qty, p.description, p.warranty_months)
        )

    def update(self, p: Product) -> bool:
        affected = db.execute(
            """UPDATE products SET
               name=?, category=?, unit=?, price_import=?, price_sell=?,
               description=?, warranty_months=?,
               updated_at=datetime('now','localtime')
               WHERE id=?""",
            (p.name, p.category, p.unit, p.price_import, p.price_sell,
             p.description, p.warranty_months, p.id)
        )
        return affected > 0

    def soft_delete(self, product_id: int) -> bool:
        db.execute(
            "UPDATE products SET is_active=0, updated_at=datetime('now','localtime') WHERE id=?",
            (product_id,)
        )
        return True

    def restore(self, product_id: int) -> bool:
        db.execute(
            "UPDATE products SET is_active=1, updated_at=datetime('now','localtime') WHERE id=?",
            (product_id,)
        )
        return True

    # ------------------------------------------------------------------
    # THỐNG KÊ & HỖ TRỢ

    def get_low_stock(self) -> list[Product]:
        from config import LOW_STOCK_THRESHOLD
        rows = db.fetch_all(
            "SELECT * FROM products WHERE is_active=1 AND stock_qty <= ? ORDER BY stock_qty",
            (LOW_STOCK_THRESHOLD,)
        )
        return [Product.from_dict(r) for r in rows]

    def get_categories(self) -> list[str]:
        """Lấy danh sách tất cả danh mục (dùng cho filter)"""
        rows = db.fetch_all(
            "SELECT DISTINCT category FROM products WHERE category IS NOT NULL AND category != '' ORDER BY category"
        )
        return [r["category"] for r in rows if r["category"]]

    def code_exists(self, code: str, exclude_id: int = None) -> bool:
        if exclude_id:
            row = db.fetch_one(
                "SELECT id FROM products WHERE code=? AND id!=?", (code, exclude_id)
            )
        else:
            row = db.fetch_one("SELECT id FROM products WHERE code=?", (code,))
        return row is not None


product_service = ProductService()