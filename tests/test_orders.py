"""
tests/test_orders.py
Kiểm thử tự động cho module Quản lý Đơn hàng (order_service).
Chạy: python -m pytest tests/ -v
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import unittest
import tempfile

import config
if "test" not in config.DATABASE_PATH:
    _tmp = tempfile.NamedTemporaryFile(suffix="_orders_test.db", delete=False)
    config.DATABASE_PATH = _tmp.name
    _tmp.close()

from database.db_manager import db
from services.order_service import order_service
from services.product_service import product_service
from models.product import Product
from config import (ORDER_STATUS_PENDING, ORDER_STATUS_CONFIRMED,
                    ORDER_STATUS_COMPLETED, ORDER_STATUS_CANCELLED)


def _setup_product(code="OTEST001", stock=100) -> int:
    existing = db.fetch_one("SELECT id FROM products WHERE code=?", (code,))
    if existing:
        db.execute("UPDATE products SET stock_qty=? WHERE code=?", (stock, code))
        return existing["id"]
    p = Product(code=code, name=f"SP {code}", unit="Cái",
                price_import=80000, price_sell=120000, stock_qty=stock)
    return product_service.add(p)


def _setup_customer(phone="0909000001") -> int:
    existing = db.fetch_one("SELECT id FROM customers WHERE phone=?", (phone,))
    if existing:
        return existing["id"]
    return db.execute(
        "INSERT INTO customers (phone, full_name) VALUES (?,?)",
        (phone, "Khách Test")
    )


def _make_order_items(pid: int, qty: int = 2, price: float = 120000) -> list:
    return [{"product_id": pid, "quantity": qty, "price_sell": price, "price_import": 80000}]


class TestCreateOrder(unittest.TestCase):

    def setUp(self):
        self.pid = _setup_product("ORD_CREATE", stock=50)
        self.cid = _setup_customer("0901010101")

    def test_create_order_returns_id(self):
        oid = order_service.create_order(
            customer_id=self.cid,
            items=_make_order_items(self.pid, qty=2),
            discount=0,
            note="Test tạo đơn",
            user_id=1
        )
        self.assertIsNotNone(oid)
        self.assertGreater(oid, 0)

    def test_create_order_status_is_pending(self):
        oid = order_service.create_order(
            customer_id=self.cid,
            items=_make_order_items(self.pid, qty=1),
            discount=0, note="", user_id=1
        )
        order = order_service.get_by_id(oid)
        self.assertEqual(order.status, ORDER_STATUS_PENDING)

    def test_create_order_stock_not_affected(self):
        """Tạo đơn Pending KHÔNG được trừ tồn kho."""
        before = db.fetch_one("SELECT stock_qty FROM products WHERE id=?", (self.pid,))["stock_qty"]
        order_service.create_order(
            customer_id=self.cid,
            items=_make_order_items(self.pid, qty=5),
            discount=0, note="Pending no stock change", user_id=1
        )
        after = db.fetch_one("SELECT stock_qty FROM products WHERE id=?", (self.pid,))["stock_qty"]
        self.assertEqual(before, after)

    def test_create_order_calculates_total(self):
        oid = order_service.create_order(
            customer_id=self.cid,
            items=_make_order_items(self.pid, qty=3, price=100000),
            discount=50000, note="", user_id=1
        )
        order = order_service.get_by_id(oid)
        self.assertAlmostEqual(order.total_amount, 300000)
        self.assertAlmostEqual(order.final_amount, 250000)

    def test_create_order_empty_items_raises(self):
        with self.assertRaises(ValueError):
            order_service.create_order(
                customer_id=self.cid, items=[], discount=0, note="", user_id=1
            )

    def test_create_order_has_items(self):
        oid = order_service.create_order(
            customer_id=self.cid,
            items=_make_order_items(self.pid, qty=2),
            discount=0, note="", user_id=1
        )
        full = order_service.get_order_detail(oid)
        self.assertEqual(len(full.items), 1)
        self.assertEqual(full.items[0].quantity, 2)


class TestConfirmOrder(unittest.TestCase):

    def setUp(self):
        self.pid = _setup_product("ORD_CONFIRM", stock=100)
        self.cid = _setup_customer("0902020202")

    def test_confirm_reduces_stock(self):
        oid = order_service.create_order(
            self.cid, _make_order_items(self.pid, qty=5), 0, "", 1
        )
        before = db.fetch_one("SELECT stock_qty FROM products WHERE id=?", (self.pid,))["stock_qty"]
        order_service.confirm_order(oid, user_id=1)
        after = db.fetch_one("SELECT stock_qty FROM products WHERE id=?", (self.pid,))["stock_qty"]
        self.assertEqual(after, before - 5)

    def test_confirm_changes_status(self):
        oid = order_service.create_order(
            self.cid, _make_order_items(self.pid, qty=1), 0, "", 1
        )
        order_service.confirm_order(oid, user_id=1)
        order = order_service.get_by_id(oid)
        self.assertEqual(order.status, ORDER_STATUS_CONFIRMED)

    def test_confirm_insufficient_stock_raises(self):
        """Xác nhận khi không đủ hàng phải raise RuntimeError."""
        # Đặt tồn kho = 0
        db.execute("UPDATE products SET stock_qty=0 WHERE id=?", (self.pid,))
        oid = order_service.create_order(
            self.cid, _make_order_items(self.pid, qty=10), 0, "", 1
        )
        with self.assertRaises(RuntimeError):
            order_service.confirm_order(oid, user_id=1)
        # Khôi phục tồn kho cho các test khác
        db.execute("UPDATE products SET stock_qty=100 WHERE id=?", (self.pid,))

    def test_confirm_non_pending_raises(self):
        """Xác nhận đơn không Pending phải raise ValueError."""
        oid = order_service.create_order(
            self.cid, _make_order_items(self.pid, qty=1), 0, "", 1
        )
        order_service.confirm_order(oid, user_id=1)
        # Xác nhận lần 2
        with self.assertRaises((ValueError, RuntimeError)):
            order_service.confirm_order(oid, user_id=1)


class TestCancelOrder(unittest.TestCase):

    def setUp(self):
        self.pid = _setup_product("ORD_CANCEL", stock=50)
        self.cid = _setup_customer("0903030303")

    def test_cancel_pending_order(self):
        oid = order_service.create_order(
            self.cid, _make_order_items(self.pid, qty=3), 0, "", 1
        )
        order_service.cancel_order(oid, user_id=1)
        order = order_service.get_by_id(oid)
        self.assertEqual(order.status, ORDER_STATUS_CANCELLED)

    def test_cancel_confirmed_restores_stock(self):
        """Hủy đơn đã Confirmed phải hoàn lại tồn kho."""
        oid = order_service.create_order(
            self.cid, _make_order_items(self.pid, qty=8), 0, "", 1
        )
        before_confirm = db.fetch_one(
            "SELECT stock_qty FROM products WHERE id=?", (self.pid,)
        )["stock_qty"]

        order_service.confirm_order(oid, user_id=1)
        after_confirm = db.fetch_one(
            "SELECT stock_qty FROM products WHERE id=?", (self.pid,)
        )["stock_qty"]
        self.assertEqual(after_confirm, before_confirm - 8)

        order_service.cancel_order(oid, user_id=1)
        after_cancel = db.fetch_one(
            "SELECT stock_qty FROM products WHERE id=?", (self.pid,)
        )["stock_qty"]
        self.assertEqual(after_cancel, before_confirm)

    def test_cancel_completed_order_raises(self):
        """Không thể hủy đơn đã hoàn thành."""
        oid = order_service.create_order(
            self.cid, _make_order_items(self.pid, qty=1), 0, "", 1
        )
        order_service.confirm_order(oid, user_id=1)
        order_service.complete_payment(oid, paid_amount=120000)

        with self.assertRaises(ValueError):
            order_service.cancel_order(oid, user_id=1)


class TestPayment(unittest.TestCase):

    def setUp(self):
        self.pid = _setup_product("ORD_PAY", stock=200)
        self.cid = _setup_customer("0904040404")

    def test_payment_completes_order(self):
        oid = order_service.create_order(
            self.cid, _make_order_items(self.pid, qty=2, price=100000), 0, "", 1
        )
        order_service.confirm_order(oid, user_id=1)
        order_service.complete_payment(oid, paid_amount=200000)

        order = order_service.get_by_id(oid)
        self.assertEqual(order.status, ORDER_STATUS_COMPLETED)

    def test_payment_returns_correct_change(self):
        oid = order_service.create_order(
            self.cid, _make_order_items(self.pid, qty=1, price=150000), 0, "", 1
        )
        order_service.confirm_order(oid, user_id=1)
        change = order_service.complete_payment(oid, paid_amount=200000)
        self.assertAlmostEqual(change, 50000)

    def test_underpayment_raises(self):
        oid = order_service.create_order(
            self.cid, _make_order_items(self.pid, qty=1, price=200000), 0, "", 1
        )
        order_service.confirm_order(oid, user_id=1)
        with self.assertRaises(ValueError):
            order_service.complete_payment(oid, paid_amount=100000)

    def test_payment_on_non_confirmed_raises(self):
        oid = order_service.create_order(
            self.cid, _make_order_items(self.pid, qty=1), 0, "", 1
        )
        with self.assertRaises(ValueError):
            order_service.complete_payment(oid, paid_amount=200000)


class TestUpdateOrder(unittest.TestCase):

    def setUp(self):
        self.pid = _setup_product("ORD_UPDATE", stock=100)
        self.cid = _setup_customer("0905050505")

    def test_update_pending_order(self):
        oid = order_service.create_order(
            self.cid, _make_order_items(self.pid, qty=2), 0, "Ghi chú cũ", 1
        )
        order_service.update_order(
            oid, self.cid,
            _make_order_items(self.pid, qty=4, price=120000),
            discount=10000, note="Ghi chú mới"
        )
        order = order_service.get_by_id(oid)
        self.assertAlmostEqual(order.total_amount, 480000)
        self.assertEqual(order.note, "Ghi chú mới")

    def test_update_confirmed_order_raises(self):
        oid = order_service.create_order(
            self.cid, _make_order_items(self.pid, qty=1), 0, "", 1
        )
        order_service.confirm_order(oid, user_id=1)
        with self.assertRaises(ValueError):
            order_service.update_order(
                oid, self.cid,
                _make_order_items(self.pid, qty=2),
                0, ""
            )


class TestSearch(unittest.TestCase):

    def setUp(self):
        self.pid = _setup_product("ORD_SEARCH", stock=100)
        self.cid = _setup_customer("0906060606")
        order_service.create_order(
            self.cid, _make_order_items(self.pid), 0, "", 1
        )

    def test_search_by_customer_phone(self):
        results = order_service.search("0906060606")
        self.assertGreater(len(results), 0)

    def test_search_by_order_code_prefix(self):
        results = order_service.search("DH")
        self.assertGreater(len(results), 0)

    def test_search_no_result(self):
        results = order_service.search("XXXXXXXXXX999")
        self.assertEqual(len(results), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
