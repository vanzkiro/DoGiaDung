"""
modules/products.py
Controller cho màn hình Quản lý Sản phẩm (UC2).
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QLineEdit, QLabel, QDialog, QFormLayout, QComboBox,
    QSpinBox, QDoubleSpinBox, QTextEdit, QMessageBox, QHeaderView
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor

from services.product_service import product_service
from models.product import Product
from utils.helpers import format_currency
from utils.validators import validate_product_code, validate_required
from modules.auth import auth


class ProductDialog(QDialog):
    """Dialog Thêm / Sửa sản phẩm."""

    # Danh mục mặc định dùng khi không load được từ DB
    CATEGORIES_DEFAULT = [
        "Chăm sóc cá nhân", "Giải trí", "Khác", "Máy giặt",
        "Máy lọc nước", "Nhà bếp", "Nội thất", "Phụ kiện", "Quạt"
    ]

    def __init__(self, product: Product = None, parent=None):
        super().__init__(parent)
        self.product = product
        self.setWindowTitle("Thêm sản phẩm" if not product else "Sửa sản phẩm")
        self.setMinimumWidth(420)
        self._build_ui()
        if product:
            self._populate(product)

    def _build_ui(self):
        layout = QFormLayout(self)
        layout.setSpacing(10)

        self.txt_code = QLineEdit()
        self.txt_name = QLineEdit()
        self.cmb_category = QComboBox()
        # Load danh mục động từ DB
        try:
            cats = product_service.get_categories()
            self.cmb_category.addItems(cats if cats else self.CATEGORIES_DEFAULT)
        except Exception:
            self.cmb_category.addItems(self.CATEGORIES_DEFAULT)
        self.txt_unit = QLineEdit("Cái")
        self.spin_import = QDoubleSpinBox()
        self.spin_import.setMaximum(999_000_000)
        self.spin_import.setSuffix(" đ")
        self.spin_sell = QDoubleSpinBox()
        self.spin_sell.setMaximum(999_000_000)
        self.spin_sell.setSuffix(" đ")
        self.spin_warranty = QSpinBox()
        self.spin_warranty.setRange(0, 120)
        self.spin_warranty.setSuffix(" tháng")
        self.txt_desc = QTextEdit()
        self.txt_desc.setMaximumHeight(80)

        layout.addRow("Mã SP *", self.txt_code)
        layout.addRow("Tên SP *", self.txt_name)
        layout.addRow("Danh mục", self.cmb_category)
        layout.addRow("Đơn vị", self.txt_unit)
        layout.addRow("Giá nhập", self.spin_import)
        layout.addRow("Giá bán", self.spin_sell)
        layout.addRow("Bảo hành", self.spin_warranty)
        layout.addRow("Mô tả", self.txt_desc)

        btns = QHBoxLayout()
        self.btn_save = QPushButton("Lưu")
        btn_cancel = QPushButton("Hủy")
        btn_cancel.clicked.connect(self.reject)
        self.btn_save.clicked.connect(self._save)
        btns.addWidget(self.btn_save)
        btns.addWidget(btn_cancel)
        layout.addRow(btns)

    def _populate(self, p: Product):
        self.txt_code.setText(p.code)
        self.txt_code.setReadOnly(True)
        self.txt_name.setText(p.name)
        idx = self.cmb_category.findText(p.category)
        if idx >= 0:
            self.cmb_category.setCurrentIndex(idx)
        self.txt_unit.setText(p.unit)
        self.spin_import.setValue(p.price_import)
        self.spin_sell.setValue(p.price_sell)
        self.spin_warranty.setValue(p.warranty_months)
        self.txt_desc.setPlainText(p.description or "")

    def _save(self):
        code = self.txt_code.text().strip()
        name = self.txt_name.text().strip()

        ok, msg = validate_product_code(code)
        if not ok:
            QMessageBox.warning(self, "Lỗi", msg)
            return
        ok, msg = validate_required(name, "Tên sản phẩm")
        if not ok:
            QMessageBox.warning(self, "Lỗi", msg)
            return

        self.result_product = Product(
            id=self.product.id if self.product else None,
            code=code,
            name=name,
            category=self.cmb_category.currentText(),
            unit=self.txt_unit.text().strip() or "Cái",
            price_import=self.spin_import.value(),
            price_sell=self.spin_sell.value(),
            warranty_months=self.spin_warranty.value(),
            description=self.txt_desc.toPlainText().strip()
        )
        self.accept()


class ProductsWidget(QWidget):
    """Widget chính quản lý sản phẩm - nhúng vào tab."""

    COLS = ["Mã SP", "Tên sản phẩm", "Danh mục", "ĐVT", "Giá nhập", "Giá bán", "Tồn kho", "Bảo hành", "Trạng thái"]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.on_data_changed = None
        self._build_ui()
        self.load_data()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        # --- Thanh công cụ ---
        toolbar = QHBoxLayout()

        self.txt_search = QLineEdit()
        self.txt_search.setPlaceholderText("🔍 Tìm theo tên, mã...")
        self.txt_search.textChanged.connect(self.load_data)

        self.cmb_category_filter = QComboBox()
        self.cmb_category_filter.addItem("Tất cả danh mục")
        self._load_categories()
        self.cmb_category_filter.currentIndexChanged.connect(self.load_data)

        btn_add = QPushButton("➕ Thêm mới")
        btn_add.setStyleSheet(
            "background-color: #27AE60; color: white; font-weight: bold;"
            "padding: 6px 14px; border-radius: 5px; border: none;"
        )
        btn_add.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_add.clicked.connect(self._add_product)

        self.btn_edit = QPushButton("✏️ Sửa")
        self.btn_edit.setStyleSheet(
            "background-color: #2980B9; color: white; font-weight: bold;"
            "padding: 6px 14px; border-radius: 5px; border: none;"
        )
        self.btn_edit.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_edit.clicked.connect(self._edit_product)

        self.btn_del = QPushButton("🗑️ Ẩn")
        self.btn_del.setStyleSheet(
            "background-color: #7F8C8D; color: white; font-weight: bold;"
            "padding: 6px 14px; border-radius: 5px; border: none;"
        )
        self.btn_del.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_del.clicked.connect(self._delete_product)

        btn_show_hidden = QPushButton("🔄 Đã ẩn")
        btn_show_hidden.setStyleSheet(
            "background-color: #8E44AD; color: white; font-weight: bold;"
            "padding: 6px 14px; border-radius: 5px; border: none;"
        )
        btn_show_hidden.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_show_hidden.clicked.connect(self._show_inactive)

        toolbar.addWidget(self.txt_search, 4)
        toolbar.addWidget(QLabel("Danh mục:"))
        toolbar.addWidget(self.cmb_category_filter, 2)
        toolbar.addStretch(1)
        toolbar.addWidget(btn_add)
        toolbar.addWidget(self.btn_edit)
        toolbar.addWidget(self.btn_del)
        toolbar.addWidget(btn_show_hidden)

        layout.addLayout(toolbar)

        # --- Bảng sản phẩm ---
        self.table = QTableWidget()
        self.table.setColumnCount(len(self.COLS))
        self.table.setHorizontalHeaderLabels(self.COLS)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.doubleClicked.connect(self._edit_product)
        layout.addWidget(self.table)

        # --- Thống kê ---
        self.lbl_summary = QLabel()
        layout.addWidget(self.lbl_summary)

    def _load_categories(self):
        try:
            categories = product_service.get_categories()
            for cat in categories:
                self.cmb_category_filter.addItem(cat)
        except Exception:
            for cat in [
                "Chăm sóc cá nhân", "Giải trí", "Khác", "Máy giặt",
                "Máy lọc nước", "Nhà bếp", "Nội thất", "Phụ kiện", "Quạt"
            ]:
                self.cmb_category_filter.addItem(cat)

    def load_data(self):
        keyword = self.txt_search.text().strip()
        category = self.cmb_category_filter.currentText()

        filter_category = None if category == "Tất cả danh mục" else category
        products = product_service.search(keyword=keyword, category=filter_category)

        self.table.setRowCount(len(products))
        low_stock = 0

        can_view_import = auth.require_permission("view_price_import")

        for i, p in enumerate(products):
            items = [
                p.code,
                p.name,
                p.category or "",
                p.unit,
                format_currency(p.price_import) if can_view_import else "***",
                format_currency(p.price_sell),
                str(p.stock_qty),
                f"{p.warranty_months} tháng" if p.warranty_months else "Không BH",
                "Đang bán" if p.is_active else "Đã ẩn"
            ]

            for j, val in enumerate(items):
                cell = QTableWidgetItem(val)
                cell.setTextAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
                self.table.setItem(i, j, cell)

            if getattr(p, 'is_low_stock', False):
                for j in range(len(self.COLS)):
                    item = self.table.item(i, j)
                    if item:
                        item.setBackground(QColor("#FFF3CD"))
                low_stock += 1

        self._products = products

        total_value = sum(p.stock_qty * p.price_import for p in products)
        self.lbl_summary.setText(
            f"Tổng: {len(products)} sản phẩm  |  "
            f"⚠️ Sắp hết: {low_stock}  |  "
            f"Giá trị kho: {format_currency(total_value)}"
        )

    def _selected_product(self) -> Product | None:
        row = self.table.currentRow()
        if row < 0 or row >= len(self._products):
            return None
        return self._products[row]

    def _add_product(self):
        dlg = ProductDialog(parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            p = dlg.result_product
            try:
                if product_service.code_exists(p.code):
                    QMessageBox.warning(self, "Lỗi", f"Mã '{p.code}' đã tồn tại.")
                    return
                product_service.add(p)
                self.load_data()
                if callable(self.on_data_changed):
                    self.on_data_changed()
                QMessageBox.information(self, "Thành công", "Đã thêm sản phẩm mới.")
            except Exception as e:
                QMessageBox.critical(self, "Lỗi", str(e))

    def _edit_product(self):
        p = self._selected_product()
        if not p:
            QMessageBox.warning(self, "Thông báo", "Vui lòng chọn sản phẩm cần sửa.")
            return

        if not auth.require_permission("view_price_import"):
            p.price_import = 0

        dlg = ProductDialog(p, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            try:
                product_service.update(dlg.result_product)
                self.load_data()
                if callable(self.on_data_changed):
                    self.on_data_changed()
                QMessageBox.information(self, "Thành công", "Đã cập nhật sản phẩm.")
            except Exception as e:
                QMessageBox.critical(self, "Lỗi", str(e))

    def _delete_product(self):
        p = self._selected_product()
        if not p:
            QMessageBox.warning(self, "Thông báo", "Vui lòng chọn sản phẩm cần ẩn.")
            return
        reply = QMessageBox.question(
            self, "Xác nhận",
            f"Ẩn sản phẩm '{p.name}'?\n(Dữ liệu hóa đơn sẽ được giữ nguyên)",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            product_service.soft_delete(p.id)
            self.load_data()
            if callable(self.on_data_changed):
                self.on_data_changed()

    def _show_inactive(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Sản phẩm đã ẩn")
        dlg.setMinimumSize(720, 420)
        layout = QVBoxLayout(dlg)

        tbl = QTableWidget(0, 5)
        tbl.setHorizontalHeaderLabels(["Mã SP", "Tên sản phẩm", "Danh mục", "Giá nhập", "Giá bán"])
        tbl.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        tbl.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        tbl.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        tbl.setAlternatingRowColors(True)
        layout.addWidget(tbl)

        can_view_import = auth.require_permission("view_price_import")
        all_products = product_service.get_all(include_inactive=True)
        inactive = [p for p in all_products if not p.is_active]

        def load():
            tbl.setRowCount(len(inactive))
            for i, p in enumerate(inactive):
                tbl.setItem(i, 0, QTableWidgetItem(p.code))
                tbl.setItem(i, 1, QTableWidgetItem(p.name))
                tbl.setItem(i, 2, QTableWidgetItem(p.category or ""))
                tbl.setItem(i, 3, QTableWidgetItem(
                    format_currency(p.price_import) if can_view_import else "***"
                ))
                tbl.setItem(i, 4, QTableWidgetItem(format_currency(p.price_sell)))
        load()

        lbl_count = QLabel(f"Có {len(inactive)} sản phẩm đã ẩn")
        lbl_count.setStyleSheet("color: #7F8C8D; font-size: 11px;")
        layout.addWidget(lbl_count)

        btn_row = QHBoxLayout()
        btn_restore = QPushButton("✅ Khôi phục sản phẩm")
        btn_restore.setStyleSheet(
            "background-color:#27AE60;color:white;font-weight:bold;"
            "padding:7px 16px;border-radius:5px;border:none;"
        )
        btn_close = QPushButton("Đóng")
        btn_close.setStyleSheet(
            "padding:7px 16px;border:1px solid #BDC3C7;border-radius:5px;"
        )

        def do_restore():
            row = tbl.currentRow()
            if row < 0 or row >= len(inactive):
                QMessageBox.warning(dlg, "Thông báo", "Vui lòng chọn sản phẩm.")
                return
            p = inactive[row]
            reply = QMessageBox.question(
                dlg, "Xác nhận",
                f"Khôi phục sản phẩm '{p.name}'?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.Yes:
                product_service.restore(p.id)
                inactive.pop(row)
                load()
                lbl_count.setText(f"Có {len(inactive)} sản phẩm đã ẩn")
                self.load_data()
                if callable(self.on_data_changed):
                    self.on_data_changed()
                QMessageBox.information(dlg, "Thành công", f"Đã khôi phục '{p.name}'.")

        btn_restore.clicked.connect(do_restore)
        btn_close.clicked.connect(dlg.accept)
        btn_row.addStretch()
        btn_row.addWidget(btn_restore)
        btn_row.addWidget(btn_close)
        layout.addLayout(btn_row)
        dlg.exec()