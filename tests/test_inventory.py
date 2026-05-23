"""
tests/test_inventory.py
Kiểm thử tự động cho module Quản lý Kho (inventory_service).
Chạy: python -m pytest tests/ -v
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import unittest
import sqlite3
import tempfile

# Patch DATABASE_PATH trước khi import các module
import config
_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
config.DATABASE_PATH = _tmp_db.name
_tmp_db.close()

from database.db_manager import db
from services.inventory_service import inventory_service
from services.product_service import product_service
from models.product import Product


def _add_sample_product(code="TEST001", stock=50) -> int:
    p = Product(code=code, name=f"SP Test {code}", category="Test",
                unit="Cái", price_import=100000, price_sell=150000,
                stock_qty=stock)
    return product_service.add(p)


class TestImportStock(unittest.TestCase):

    def setUp(self):
        """Thêm nhà cung cấp và sản phẩm mẫu."""
        db.execute(
            "INSERT OR IGNORE INTO suppliers (code, name) VALUES ('NCC_TEST', 'NCC Test')"
        )
        self.supplier_row = db.fetch_one(
            "SELECT id FROM suppliers WHERE code='NCC_TEST'"
        )
        self.supplier_id = self.supplier_row["id"]

    def test_import_increases_stock(self):
        """Nhập kho phải cộng đúng số lượng vào tồn kho."""
        pid = _add_sample_product("IMP001", stock=10)
        before = db.fetch_one("SELECT stock_qty FROM products WHERE id=?", (pid,))["stock_qty"]

        inventory_service.import_stock(
            supplier_id=self.supplier_id,
            items=[{"product_id": pid, "quantity": 20, "price_import": 100000}],
            note="Test import",
            user_id=1
        )

        after = db.fetch_one("SELECT stock_qty FROM products WHERE id=?", (pid,))["stock_qty"]
        self.assertEqual(after, before + 20)

    def test_import_creates_stock_log(self):
        """Nhập kho phải ghi lịch sử vào stock_logs."""
        pid = _add_sample_product("IMP002", stock=5)
        initial_logs = len(db.fetch_all("SELECT id FROM stock_logs WHERE product_id=?", (pid,)))

        inventory_service.import_stock(
            supplier_id=self.supplier_id,
            items=[{"product_id": pid, "quantity": 15, "price_import": 120000}],
            note="Test log",
            user_id=1
        )

        logs_after = db.fetch_all("SELECT * FROM stock_logs WHERE product_id=?", (pid,))
        self.assertEqual(len(logs_after), initial_logs + 1)
        self.assertEqual(logs_after[-1]["change_type"], "import")
        self.assertEqual(logs_after[-1]["qty_change"], 15)

    def test_import_creates_receipt(self):
        """Nhập kho phải tạo bản ghi phiếu nhập."""
        pid = _add_sample_product("IMP003", stock=0)
        count_before = len(db.fetch_all("SELECT id FROM import_receipts"))

        inventory_service.import_stock(
            supplier_id=self.supplier_id,
            items=[{"product_id": pid, "quantity": 10, "price_import": 90000}],
            note="Receipt test",
            user_id=1
        )

        count_after = len(db.fetch_all("SELECT id FROM import_receipts"))
        self.assertEqual(count_after, count_before + 1)

    def test_import_multiple_items(self):
        """Nhập nhiều sản phẩm cùng một phiếu."""
        pid1 = _add_sample_product("IMP004A", stock=0)
        pid2 = _add_sample_product("IMP004B", stock=0)

        inventory_service.import_stock(
            supplier_id=self.supplier_id,
            items=[
                {"product_id": pid1, "quantity": 10, "price_import": 100000},
                {"product_id": pid2, "quantity": 20, "price_import": 200000},
            ],
            note="Multi-item",
            user_id=1
        )

        s1 = db.fetch_one("SELECT stock_qty FROM products WHERE id=?", (pid1,))["stock_qty"]
        s2 = db.fetch_one("SELECT stock_qty FROM products WHERE id=?", (pid2,))["stock_qty"]
        self.assertEqual(s1, 10)
        self.assertEqual(s2, 20)


class TestExportStock(unittest.TestCase):

    def test_export_decreases_stock(self):
        """Xuất kho phải trừ đúng số lượng."""
        pid = _add_sample_product("EXP001", stock=30)

        inventory_service.export_stock(
            order_id=9999,
            items=[{"product_id": pid, "quantity": 10}],
            user_id=1
        )

        after = db.fetch_one("SELECT stock_qty FROM products WHERE id=?", (pid,))["stock_qty"]
        self.assertEqual(after, 20)

    def test_export_insufficient_stock_raises(self):
        """Xuất kho vượt tồn kho phải raise ValueError."""
        pid = _add_sample_product("EXP002", stock=5)

        with self.assertRaises(ValueError) as ctx:
            inventory_service.export_stock(
                order_id=9998,
                items=[{"product_id": pid, "quantity": 10}],
                user_id=1
            )
        self.assertIn("không đủ tồn kho", str(ctx.exception))

    def test_export_zero_stock_raises(self):
        """Xuất kho khi tồn = 0 phải raise ValueError."""
        pid = _add_sample_product("EXP003", stock=0)
        with self.assertRaises(ValueError):
            inventory_service.export_stock(
                order_id=9997,
                items=[{"product_id": pid, "quantity": 1}],
                user_id=1
            )

    def test_export_creates_log_with_negative_qty(self):
        """Xuất kho phải ghi log với qty_change âm."""
        pid = _add_sample_product("EXP004", stock=20)

        inventory_service.export_stock(
            order_id=9996,
            items=[{"product_id": pid, "quantity": 7}],
            user_id=1
        )

        logs = db.fetch_all(
            "SELECT * FROM stock_logs WHERE product_id=? AND ref_id=9996", (pid,)
        )
        self.assertEqual(len(logs), 1)
        self.assertEqual(logs[0]["qty_change"], -7)
        self.assertEqual(logs[0]["change_type"], "export")


class TestCheckAvailability(unittest.TestCase):

    def test_sufficient_stock(self):
        pid = _add_sample_product("CHK001", stock=100)
        ok, current = inventory_service.check_availability(pid, 50)
        self.assertTrue(ok)
        self.assertEqual(current, 100)

    def test_exact_stock(self):
        pid = _add_sample_product("CHK002", stock=5)
        ok, current = inventory_service.check_availability(pid, 5)
        self.assertTrue(ok)

    def test_insufficient_stock(self):
        pid = _add_sample_product("CHK003", stock=3)
        ok, current = inventory_service.check_availability(pid, 10)
        self.assertFalse(ok)
        self.assertEqual(current, 3)

    def test_nonexistent_product(self):
        ok, current = inventory_service.check_availability(999999, 1)
        self.assertFalse(ok)
        self.assertEqual(current, 0)


class TestStockLogs(unittest.TestCase):

    def setUp(self):
        db.execute(
            "INSERT OR IGNORE INTO suppliers (code, name) VALUES ('NCC_LOG', 'NCC Log Test')"
        )
        self.supplier_id = db.fetch_one(
            "SELECT id FROM suppliers WHERE code='NCC_LOG'"
        )["id"]

    def test_get_logs_returns_list(self):
        logs = inventory_service.get_stock_logs()
        self.assertIsInstance(logs, list)

    def test_get_logs_for_product(self):
        pid = _add_sample_product("LOG001", stock=10)
        inventory_service.import_stock(
            self.supplier_id,
            [{"product_id": pid, "quantity": 5, "price_import": 100000}],
            note="log test",
            user_id=1
        )
        logs = inventory_service.get_stock_logs(product_id=pid)
        self.assertGreaterEqual(len(logs), 1)
        for log in logs:
            self.assertEqual(log.product_id, pid)


if __name__ == "__main__":
    unittest.main(verbosity=2)
