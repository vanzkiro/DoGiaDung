"""
modules/inventory_import_dialog.py
Dialog tạo phiếu nhập kho – phiên bản cải tiến:
  • Auto-fill giá nhập khi chọn sản phẩm
  • Tìm kiếm sản phẩm có thể gõ (QLineEdit + QCompleter)
  • Fix bug index khi xóa hàng
  • Validation supplier_id null
  • Cảnh báo giá nhập = 0
"""

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout,
    QGroupBox, QLabel, QLineEdit, QSpinBox, QDoubleSpinBox,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem,
    QHeaderView, QMessageBox, QCompleter, QSizePolicy,
)
from PyQt6.QtCore import Qt, QSortFilterProxyModel, QStringListModel
from PyQt6.QtGui import QColor

from services.inventory_service import inventory_service
from services.product_service import product_service
from modules.partners import supplier_module
from modules.auth import auth
from utils.helpers import format_currency


# ---------------------------------------------------------------------------
# SearchableComboBox – QComboBox có ô tìm kiếm gõ được
# ---------------------------------------------------------------------------
class SearchableComboBox(QComboBox):
    """
    ComboBox cho phép người dùng gõ để lọc danh sách sản phẩm.
    Sử dụng QCompleter với PopupCompletion để hiện dropdown khi gõ.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setEditable(True)
        self.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.lineEdit().setPlaceholderText("🔍 Gõ mã hoặc tên sản phẩm...")

        # Completer
        self._completer = QCompleter(self)
        self._completer.setFilterMode(Qt.MatchFlag.MatchContains)
        self._completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self._completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        self.setCompleter(self._completer)

    def populate(self, items: list[str]):
        """Nạp danh sách item và cập nhật completer."""
        self.clear()
        self.addItems(items)
        model = QStringListModel(items, self._completer)
        self._completer.setModel(model)

    def current_text_exact(self) -> str:
        """Trả về text hiện tại (ưu tiên khớp với item trong list)."""
        txt = self.currentText().strip()
        # Nếu gõ partial và completer đã chọn → dùng completion prefix
        idx = self.findText(txt, Qt.MatchFlag.MatchExactly)
        if idx >= 0:
            return self.itemText(idx)
        # fallback: text đang gõ
        return txt


# ---------------------------------------------------------------------------
# ImportReceiptDialog – Dialog tạo phiếu nhập kho
# ---------------------------------------------------------------------------
class ImportReceiptDialog(QDialog):
    """Dialog tạo phiếu nhập kho (đã sửa toàn bộ bug + cải tiến UX)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Tạo Phiếu Nhập Kho")
        self.setMinimumSize(760, 520)
        self.receipt_data = None          # Kết quả trả về khi accept()
        self._items: list[dict] = []      # [{product_id, quantity, price_import, label}]
        self._suppliers: dict[str, int] = {}
        self._products: dict[str, dict]  = {}   # key=label, val={id, price}
        self._build_ui()
        self._load_data()

    # ── Xây dựng giao diện ────────────────────────────────────────────────
    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setSpacing(10)

        # ── Nhóm thông tin phiếu ──────────────────────────────────────────
        info_group  = QGroupBox("Thông tin phiếu nhập")
        info_layout = QFormLayout()
        info_layout.setHorizontalSpacing(16)

        self.cmb_supplier = QComboBox()
        self.cmb_supplier.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        self.txt_note = QLineEdit()
        self.txt_note.setPlaceholderText("Ghi chú tùy chọn…")

        info_layout.addRow("Nhà cung cấp *", self.cmb_supplier)
        info_layout.addRow("Ghi chú",        self.txt_note)
        info_group.setLayout(info_layout)
        root.addWidget(info_group)

        # ── Nhóm thêm mặt hàng ────────────────────────────────────────────
        item_group  = QGroupBox("Thêm mặt hàng")
        item_layout = QHBoxLayout()
        item_layout.setSpacing(8)

        # Sản phẩm – SearchableComboBox
        self.cmb_product = SearchableComboBox()
        self.cmb_product.setMinimumWidth(240)
        # Auto-fill giá khi chọn / gõ xong
        self.cmb_product.currentIndexChanged.connect(self._on_product_changed)
        self.cmb_product.lineEdit().editingFinished.connect(self._on_product_changed)

        # Số lượng
        self.spin_qty = QSpinBox()
        self.spin_qty.setRange(1, 9_999)
        self.spin_qty.setValue(1)
        self.spin_qty.setFixedWidth(72)

        # Giá nhập
        self.spin_price = QDoubleSpinBox()
        self.spin_price.setRange(0, 999_000_000)
        self.spin_price.setDecimals(0)
        self.spin_price.setSuffix(" đ")
        self.spin_price.setFixedWidth(130)
        self.spin_price.valueChanged.connect(self._on_price_changed)

        btn_add = QPushButton("➕ Thêm")
        btn_add.setStyleSheet(
            "background-color:#27AE60;color:white;font-weight:bold;"
            "padding:5px 14px;border-radius:5px;border:none;"
        )
        btn_add.clicked.connect(self._add_item)

        item_layout.addWidget(QLabel("Sản phẩm:"))
        item_layout.addWidget(self.cmb_product, 3)
        item_layout.addWidget(QLabel("SL:"))
        item_layout.addWidget(self.spin_qty)
        item_layout.addWidget(QLabel("Giá nhập:"))
        item_layout.addWidget(self.spin_price, 2)
        item_layout.addWidget(btn_add)
        item_group.setLayout(item_layout)
        root.addWidget(item_group)

        # ── Bảng mặt hàng đã thêm ─────────────────────────────────────────
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(
            ["Sản phẩm", "Số lượng", "Giá nhập", "Thành tiền", ""]
        )
        hdr = self.table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(4, 44)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        root.addWidget(self.table)

        # ── Thanh tổng tiền + nút ─────────────────────────────────────────
        btns = QHBoxLayout()
        self.lbl_total = QLabel("Tổng: 0 đ")
        self.lbl_total.setStyleSheet("font-weight:bold;font-size:14px;")

        btn_save = QPushButton("💾 Lưu phiếu nhập")
        btn_save.setStyleSheet(
            "background-color:#27AE60;color:white;font-weight:bold;"
            "padding:7px 18px;border-radius:5px;border:none;"
        )
        btn_cancel = QPushButton("Hủy")
        btn_cancel.setStyleSheet(
            "background-color:#7F8C8D;color:white;font-weight:bold;"
            "padding:7px 14px;border-radius:5px;border:none;"
        )
        btn_save.clicked.connect(self._save)
        btn_cancel.clicked.connect(self.reject)

        btns.addWidget(self.lbl_total)
        btns.addStretch()
        btns.addWidget(btn_save)
        btns.addWidget(btn_cancel)
        root.addLayout(btns)

    # ── Nạp dữ liệu từ service ────────────────────────────────────────────
    def _load_data(self):
        # Nhà cung cấp
        suppliers = supplier_module.get_all()
        self._suppliers = {s.name: s.id for s in suppliers}
        self.cmb_supplier.addItems(list(self._suppliers.keys()))

        # Sản phẩm
        products = product_service.get_all()
        self._products = {
            f"[{p.code}] {p.name}": {"id": p.id, "price": p.price_import or 0}
            for p in products
        }
        self.cmb_product.populate(list(self._products.keys()))

        # Auto-fill giá cho sản phẩm đầu tiên
        self._on_product_changed()

    # ── Auto-fill giá khi đổi sản phẩm ───────────────────────────────────
    def _on_product_changed(self):
        p_key = self.cmb_product.current_text_exact()
        info  = self._products.get(p_key)
        if info:
            self.spin_price.setValue(info["price"])

    # ── Realtime update thành tiền preview (optional) ─────────────────────
    def _on_price_changed(self):
        pass  # Có thể thêm preview ở đây nếu muốn

    # ── Thêm mặt hàng vào bảng ────────────────────────────────────────────
    def _add_item(self):
        p_key = self.cmb_product.current_text_exact()
        info  = self._products.get(p_key)
        if not info:
            QMessageBox.warning(
                self, "Chưa chọn sản phẩm",
                "Vui lòng chọn sản phẩm từ danh sách.\n"
                "Bạn có thể gõ mã hoặc tên để tìm nhanh."
            )
            self.cmb_product.setFocus()
            return

        price = self.spin_price.value()
        if price <= 0:
            reply = QMessageBox.question(
                self, "Giá nhập = 0",
                "Giá nhập đang là 0 đ.\nBạn có chắc muốn tiếp tục không?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                self.spin_price.setFocus()
                return

        qty      = self.spin_qty.value()
        subtotal = qty * price
        row      = self.table.rowCount()
        self.table.insertRow(row)

        for j, val in enumerate([
            p_key,
            str(qty),
            format_currency(price),
            format_currency(subtotal),
        ]):
            cell = QTableWidgetItem(val)
            if j in (1, 2, 3):
                cell.setTextAlignment(
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                )
            self.table.setItem(row, j, cell)

        # Nút xóa – dùng sender() để tránh lệch index
        btn_del = QPushButton("🗑️")
        btn_del.setToolTip("Xóa dòng này")
        btn_del.setStyleSheet(
            "border:none;background:transparent;font-size:16px;"
            "color:#E74C3C;"
        )
        btn_del.clicked.connect(self._remove_item)
        self.table.setCellWidget(row, 4, btn_del)

        self._items.append({
            "product_id":   info["id"],
            "quantity":     qty,
            "price_import": price,
            "_label":       p_key,   # chỉ dùng nội bộ để debug
        })
        self._update_total()

        # Reset input để thêm mặt hàng tiếp
        self.spin_qty.setValue(1)
        self.cmb_product.lineEdit().selectAll()
        self.cmb_product.setFocus()

    # ── Xóa hàng – tìm đúng row qua sender() ─────────────────────────────
    def _remove_item(self):
        """Xóa hàng tương ứng với nút 🗑️ được bấm."""
        btn = self.sender()
        for r in range(self.table.rowCount()):
            if self.table.cellWidget(r, 4) is btn:
                self.table.removeRow(r)
                if r < len(self._items):
                    self._items.pop(r)
                break
        self._update_total()

    # ── Cập nhật tổng tiền ────────────────────────────────────────────────
    def _update_total(self):
        total = sum(i["quantity"] * i["price_import"] for i in self._items)
        self.lbl_total.setText(f"Tổng: {format_currency(total)}")

    # ── Lưu phiếu ────────────────────────────────────────────────────────
    def _save(self):
        # Validation: phải có ít nhất 1 mặt hàng
        if not self._items:
            QMessageBox.warning(self, "Chưa có mặt hàng", "Vui lòng thêm ít nhất một mặt hàng.")
            return

        # Validation: supplier hợp lệ
        supplier_name = self.cmb_supplier.currentText()
        supplier_id   = self._suppliers.get(supplier_name)
        if not supplier_id:
            QMessageBox.warning(
                self, "Thiếu nhà cung cấp",
                "Vui lòng chọn nhà cung cấp trước khi lưu."
            )
            self.cmb_supplier.setFocus()
            return

        # Chỉ giữ các field cần thiết cho service (bỏ _label)
        items_clean = [
            {k: v for k, v in item.items() if not k.startswith("_")}
            for item in self._items
        ]

        self.receipt_data = {
            "supplier_id": supplier_id,
            "items":       items_clean,
            "note":        self.txt_note.text().strip(),
        }
        self.accept()