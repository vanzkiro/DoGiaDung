"""
modules/returns.py
Giao diện Hoàn Hàng (UC9).

Gồm 2 phần:
  • Bảng lịch sử hoàn hàng (trên)
  • Nút "Tạo phiếu hoàn hàng" → mở ReturnDialog
"""
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QLabel, QDialog, QFormLayout, QSpinBox,
    QMessageBox, QHeaderView, QLineEdit, QGroupBox, QTextEdit,
    QSplitter, QFrame, QSizePolicy, QAbstractItemView
)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QColor, QFont

from services.return_service import return_service
from services.order_service import order_service
from modules.auth import auth
from utils.helpers import format_currency, format_datetime


# ─────────────────────────────────────────────────────────────────────────────
# DIALOG TẠO PHIẾU HOÀN HÀNG
# ─────────────────────────────────────────────────────────────────────────────

class ReturnDialog(QDialog):
    """Dialog nhập mã đơn hàng → chọn sản phẩm & số lượng hoàn."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Tạo phiếu hoàn hàng")
        self.setMinimumWidth(860)
        self.setMinimumHeight(680)
        self.resize(920, 720)
        self._order = None
        self._returnable = []
        self._build_ui()

    # ── UI ───────────────────────────────────────────────────────────────────

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setSpacing(14)
        root.setContentsMargins(28, 24, 28, 24)

        # Tiêu đề
        lbl_title = QLabel("📋  Tạo Phiếu Hoàn Hàng")
        lbl_title.setStyleSheet("font-size: 18px; font-weight: bold; color: #2C3E50; padding-bottom: 4px;")
        root.addWidget(lbl_title)

        # ── Bước 1: Tìm đơn hàng ─────────────────────────────────────────────
        grp_find = QGroupBox("Bước 1 — Nhập mã đơn hàng đã thanh toán")
        grp_find.setStyleSheet("QGroupBox { font-weight: bold; }")
        find_lay = QHBoxLayout(grp_find)
        find_lay.setSpacing(8)

        self.txt_order_code = QLineEdit()
        self.txt_order_code.setPlaceholderText("Nhập mã đơn, tên hoặc SĐT khách...")
        self.txt_order_code.setFixedHeight(40)
        self.txt_order_code.setStyleSheet("font-size: 13px; padding: 0 8px; border: 1px solid #BDC3C7; border-radius: 4px;")
        self.txt_order_code.returnPressed.connect(self._find_order)

        btn_find = QPushButton("🔍  Tìm đơn")
        btn_find.setFixedHeight(40)
        btn_find.setFixedWidth(120)
        btn_find.setStyleSheet(
            "background:#3498DB; color:white; font-weight:bold; font-size: 13px;"
            "border-radius:4px; padding:0 14px;"
        )
        btn_find.clicked.connect(self._find_order)

        self.lbl_order_info = QLabel("—")
        self.lbl_order_info.setStyleSheet("color: #555; font-size: 13px; padding: 4px 0;")

        find_lay.addWidget(QLabel("Mã đơn:"))
        find_lay.addWidget(self.txt_order_code, 1)
        find_lay.addWidget(btn_find)
        root.addWidget(grp_find)
        root.addWidget(self.lbl_order_info)

        # Bảng gợi ý đơn hàng (ẩn mặc định)
        self._tbl_suggest = QTableWidget()
        self._tbl_suggest.setColumnCount(4)
        self._tbl_suggest.setHorizontalHeaderLabels(["Mã đơn", "Khách hàng", "SĐT", "Tổng tiền"])
        self._tbl_suggest.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self._tbl_suggest.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._tbl_suggest.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._tbl_suggest.setFixedHeight(130)
        self._tbl_suggest.verticalHeader().setVisible(False)
        self._tbl_suggest.hide()
        self._tbl_suggest.doubleClicked.connect(self._on_suggest_double_click)
        lbl_hint = QLabel("💡 Double-click để chọn đơn hàng")
        lbl_hint.setStyleSheet("color: #7F8C8D; font-size: 11px;")
        lbl_hint.hide()
        self._lbl_suggest_hint = lbl_hint
        root.addWidget(self._tbl_suggest)
        root.addWidget(self._lbl_suggest_hint)

        # ── Bước 2: Chọn sản phẩm ────────────────────────────────────────────
        grp_items = QGroupBox("Bước 2 — Chọn sản phẩm và số lượng hoàn")
        grp_items.setStyleSheet("QGroupBox { font-weight: bold; }")
        items_lay = QVBoxLayout(grp_items)

        self.tbl_items = QTableWidget()
        self.tbl_items.setColumnCount(5)
        self.tbl_items.setHorizontalHeaderLabels(
            ["Mã SP", "Tên sản phẩm", "Đã mua", "Đã hoàn", "Số lượng hoàn"]
        )
        hdr = self.tbl_items.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.tbl_items.setColumnWidth(2, 80)
        self.tbl_items.setColumnWidth(3, 80)
        self.tbl_items.setColumnWidth(4, 140)
        self.tbl_items.verticalHeader().setDefaultSectionSize(42)
        self.tbl_items.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tbl_items.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tbl_items.setAlternatingRowColors(True)
        self.tbl_items.setMinimumHeight(200)
        self.tbl_items.setStyleSheet(
            "QTableWidget { font-size: 13px; gridline-color: #E0E0E0; color: #2C3E50; }"
            "QHeaderView::section { background: #E8EEF4; color: #2C3E50; font-weight: bold; font-size: 12px; padding: 6px; border: 1px solid #C8D0D8; }"
            "QTableWidget::item { color: #2C3E50; padding: 4px; }"
            "QTableWidget::item:selected { background: #D5E8F8; color: #1A252F; }"
            "QSpinBox { min-width: 110px; min-height: 30px; font-size: 13px; padding: 2px 6px; border: 1px solid #BDC3C7; border-radius: 3px; color: #2C3E50; background: white; }"
        )
        items_lay.addWidget(self.tbl_items)

        # Tổng tiền hoàn
        refund_row = QHBoxLayout()
        refund_row.addStretch()
        self.lbl_refund = QLabel("Tiền hoàn dự kiến: —")
        self.lbl_refund.setStyleSheet(
            "font-size: 15px; font-weight: bold; color: #E74C3C;"
            "padding: 8px 16px; background: #FEF9E7; border-radius: 6px;"
            "border: 1px solid #F9E79F;"
        )
        refund_row.addWidget(self.lbl_refund)
        items_lay.addLayout(refund_row)
        root.addWidget(grp_items)

        # ── Bước 3: Lý do ─────────────────────────────────────────────────────
        grp_reason = QGroupBox("Bước 3 — Lý do hoàn hàng")
        grp_reason.setStyleSheet("QGroupBox { font-weight: bold; }")
        reason_lay = QVBoxLayout(grp_reason)
        self.txt_reason = QTextEdit()
        self.txt_reason.setPlaceholderText("VD: Sản phẩm lỗi, không đúng mẫu mã...")
        self.txt_reason.setMinimumHeight(90)
        self.txt_reason.setStyleSheet("font-size: 13px; padding: 4px;")
        reason_lay.addWidget(self.txt_reason)
        root.addWidget(grp_reason)

        # ── Nút xác nhận ──────────────────────────────────────────────────────
        btn_row = QHBoxLayout()
        btn_row.addStretch()

        btn_cancel = QPushButton("Hủy")
        btn_cancel.setFixedHeight(42)
        btn_cancel.setFixedWidth(110)
        btn_cancel.setStyleSheet(
            "font-size: 13px; border:1px solid #BDC3C7; border-radius:5px; padding:0 18px;"
            "background: #F8F9FA; color: #555;"
        )
        btn_cancel.clicked.connect(self.reject)

        self.btn_confirm = QPushButton("✅  Xác nhận hoàn hàng")
        self.btn_confirm.setFixedHeight(42)
        self.btn_confirm.setMinimumWidth(200)
        self.btn_confirm.setEnabled(False)
        self.btn_confirm.setStyleSheet(
            "font-size: 13px; font-weight: bold; background:#E74C3C; color:white;"
            "border-radius:5px; padding:0 22px;"
        )
        self.btn_confirm.clicked.connect(self._confirm)

        btn_row.addWidget(btn_cancel)
        btn_row.addWidget(self.btn_confirm)
        root.addLayout(btn_row)

    # ── LOGIC ────────────────────────────────────────────────────────────────

    def _find_order(self):
        code = self.txt_order_code.text().strip()
        if not code:
            return

        # Tìm đơn Completed theo mã đơn, tên hoặc SĐT khách (kể cả khách lẻ)
        from database.db_manager import db as _db
        from models.order import Order as _Order
        kw = f"%{code}%"
        rows = _db.fetch_all(
            """SELECT o.*, c.full_name as customer_name, c.phone as customer_phone
               FROM orders o LEFT JOIN customers c ON o.customer_id = c.id
               WHERE o.status = 'Completed'
                 AND (o.order_code LIKE ?
                      OR COALESCE(c.full_name, '') LIKE ?
                      OR COALESCE(c.phone, '') LIKE ?)
               ORDER BY o.created_at DESC LIMIT 50""",
            (kw, kw, kw)
        )
        orders = [_Order.from_dict(r) for r in rows]

        if not orders:
            self.lbl_order_info.setText("❌ Không tìm thấy đơn hàng Completed nào khớp.")
            self.lbl_order_info.setStyleSheet("color: #E74C3C; font-size: 12px;")
            self._order = None
            self.tbl_items.setRowCount(0)
            self._tbl_suggest.setRowCount(0)
            self._tbl_suggest.hide()
            self.btn_confirm.setEnabled(False)
            return

        if len(orders) == 1:
            # Chỉ 1 kết quả → load luôn
            self._select_order(orders[0])
        else:
            # Nhiều kết quả → hiện bảng gợi ý
            self._show_suggestions(orders)

    def _show_suggestions(self, orders):
        self._tbl_suggest.setRowCount(0)
        for o in orders:
            row = self._tbl_suggest.rowCount()
            self._tbl_suggest.insertRow(row)
            self._tbl_suggest.setItem(row, 0, QTableWidgetItem(o.order_code))
            self._tbl_suggest.setItem(row, 1, QTableWidgetItem(o.customer_name or "Khách lẻ"))
            self._tbl_suggest.setItem(row, 2, QTableWidgetItem(o.customer_phone or ""))
            itm = QTableWidgetItem(format_currency(o.final_amount))
            itm.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self._tbl_suggest.setItem(row, 3, itm)
            self._tbl_suggest.item(row, 0).setData(Qt.ItemDataRole.UserRole, o)
        self.lbl_order_info.setText(f"🔍  Tìm thấy {len(orders)} đơn — double-click để chọn.")
        self.lbl_order_info.setStyleSheet("color: #2980B9; font-size: 12px;")
        self._tbl_suggest.show()
        self._lbl_suggest_hint.show()

    def _on_suggest_double_click(self, index):
        order = self._tbl_suggest.item(index.row(), 0).data(Qt.ItemDataRole.UserRole)
        if order:
            self.txt_order_code.setText(order.order_code)
            self._tbl_suggest.hide()
            self._lbl_suggest_hint.hide()
            self._select_order(order)

    def _select_order(self, order):
        self._order = order
        customer = order.customer_name or "Khách lẻ"
        self.lbl_order_info.setText(
            f"✅  Đơn {order.order_code} | Khách: {customer} | "
            f"Tổng: {format_currency(order.final_amount)} | "
            f"Ngày: {format_datetime(order.created_at)}"
        )
        self.lbl_order_info.setStyleSheet("color: #27AE60; font-size: 12px;")
        self._load_items(order.id)

    def _load_items(self, order_id: int):
        self._returnable = return_service.get_returnable_items(order_id)
        self.tbl_items.setRowCount(0)

        for row_data in self._returnable:
            row = self.tbl_items.rowCount()
            self.tbl_items.insertRow(row)

            # Mã SP
            self.tbl_items.setItem(row, 0, QTableWidgetItem(row_data["product_code"]))
            # Tên SP
            self.tbl_items.setItem(row, 1, QTableWidgetItem(row_data["product_name"]))
            # Đã mua
            itm_sold = QTableWidgetItem(str(row_data["sold_qty"]))
            itm_sold.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tbl_items.setItem(row, 2, itm_sold)
            # Đã hoàn
            already = row_data["returned_qty"]
            itm_returned = QTableWidgetItem(str(already))
            itm_returned.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if already > 0:
                itm_returned.setForeground(QColor("#E74C3C"))
            self.tbl_items.setItem(row, 3, itm_returned)

            # Spinbox số lượng hoàn (col 4) — không giới hạn max để user nhập tự do, validate ở _update_refund
            max_q = row_data["sold_qty"] - already
            spin = QSpinBox()
            spin.setMinimum(0)
            spin.setMaximum(9999)
            spin.setValue(0)
            spin.setEnabled(max_q > 0)
            spin.setFixedHeight(32)
            spin.setMinimumWidth(110)
            spin.setProperty("max_q", max_q)
            spin.setStyleSheet(
                "QSpinBox { font-size: 13px; padding: 2px 6px; border: 1px solid #BDC3C7; border-radius: 3px; }"
                "QSpinBox:disabled { background: #F0F0F0; color: #999; }"
            )
            spin.valueChanged.connect(self._update_refund)
            self.tbl_items.setCellWidget(row, 4, spin)

        self._update_refund()
        self.btn_confirm.setEnabled(True)

    def _update_refund(self):
        total = 0.0
        for row in range(self.tbl_items.rowCount()):
            spin = self.tbl_items.cellWidget(row, 4)
            if not spin:
                continue
            qty = spin.value()
            max_q = spin.property("max_q") or 0
            if qty > max_q:
                QMessageBox.warning(
                    self,
                    "Số lượng không hợp lệ",
                    f"Số lượng hoàn ({qty}) vượt quá số lượng có thể hoàn ({max_q})."
                    f"Vui lòng nhập lại!"
                )
                spin.blockSignals(True)
                spin.setValue(max_q)
                spin.blockSignals(False)
                qty = max_q
            if qty > 0:
                price = self._returnable[row]["price_sell"]
                total += qty * price
        self.lbl_refund.setText(
            f"Tiền hoàn dự kiến: {format_currency(total)}" if total > 0 else "Tiền hoàn dự kiến: —"
        )

    def _confirm(self):
        if not self._order:
            return

        reason = self.txt_reason.toPlainText().strip()
        if not reason:
            QMessageBox.warning(self, "Thiếu thông tin", "Vui lòng nhập lý do hoàn hàng.")
            return

        # Thu thập items được hoàn (qty > 0)
        items = []
        for row in range(self.tbl_items.rowCount()):
            spin = self.tbl_items.cellWidget(row, 4)
            qty = spin.value() if spin else 0
            if qty > 0:
                rd = self._returnable[row]
                items.append({
                    "order_item_id": rd["order_item_id"],
                    "product_id":    rd["product_id"],
                    "quantity":      qty,
                    "price_sell":    rd["price_sell"],
                })

        if not items:
            QMessageBox.warning(self, "Chưa chọn", "Vui lòng chọn ít nhất 1 sản phẩm để hoàn.")
            return

        refund = sum(i["quantity"] * i["price_sell"] for i in items)
        reply = QMessageBox.question(
            self, "Xác nhận hoàn hàng",
            f"Hoàn {len(items)} sản phẩm từ đơn {self._order.order_code}.\n"
            f"Số tiền hoàn lại cho khách: {format_currency(refund)}\n\n"
            "Tiếp tục?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        try:
            user = auth.get_current_user()
            return_id, refund_amount, return_code = return_service.create_return(
                order_id=self._order.id,
                items=items,
                reason=reason,
                user_id=user.id if user else 0,
            )
            QMessageBox.information(
                self, "Hoàn hàng thành công",
                f"✅  Phiếu hoàn hàng: {return_code}\n"
                f"Số tiền hoàn trả khách: {format_currency(refund_amount)}\n"
                f"Tồn kho đã được cập nhật."
            )
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "Lỗi", str(e))


# ─────────────────────────────────────────────────────────────────────────────
# WIDGET CHÍNH — TAB HOÀN HÀNG
# ─────────────────────────────────────────────────────────────────────────────

class ReturnsWidget(QWidget):
    """Tab Hoàn Hàng: lịch sử + tạo phiếu mới."""

    on_data_changed = None   # callback để main.py refresh inventory/products

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()
        self.load_data()

        # Tự động làm mới mỗi 3 giây
        self._auto_refresh = QTimer(self)
        self._auto_refresh.setInterval(3_000)
        self._auto_refresh.timeout.connect(self.load_data)
        self._auto_refresh.start()

    # ── UI ───────────────────────────────────────────────────────────────────

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setSpacing(10)
        root.setContentsMargins(16, 16, 16, 16)

        # ── Header ────────────────────────────────────────────────────────────
        header = QHBoxLayout()

        lbl_title = QLabel("↩  Quản Lý Hoàn Hàng")
        lbl_title.setStyleSheet("font-size: 18px; font-weight: bold; color: #2C3E50;")
        header.addWidget(lbl_title)
        header.addStretch()

        self.txt_search = QLineEdit()
        self.txt_search.setPlaceholderText("🔍  Tìm theo mã phiếu, mã đơn, tên/SĐT khách...")
        self.txt_search.setFixedWidth(320)
        self.txt_search.setFixedHeight(32)
        self.txt_search.textChanged.connect(self._on_search)
        header.addWidget(self.txt_search)

        btn_new = QPushButton("＋  Tạo phiếu hoàn hàng")
        btn_new.setFixedHeight(32)
        btn_new.setStyleSheet(
            "background:#E74C3C; color:white; font-weight:bold;"
            "border-radius:4px; padding:0 14px;"
        )
        btn_new.clicked.connect(self._open_create_dialog)
        header.addWidget(btn_new)



        root.addLayout(header)

        # ── Bảng lịch sử ──────────────────────────────────────────────────────
        self.tbl = QTableWidget()
        self.tbl.setColumnCount(7)
        self.tbl.setHorizontalHeaderLabels([
            "Mã phiếu HH", "Mã đơn hàng", "Khách hàng",
            "SĐT", "Tiền hoàn", "Nhân viên", "Thời gian"
        ])
        hdr = self.tbl.horizontalHeader()
        hdr.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.tbl.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tbl.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tbl.setAlternatingRowColors(True)
        self.tbl.verticalHeader().setVisible(False)
        self.tbl.setStyleSheet(
            "QTableWidget { font-size: 13px; color: #2C3E50; gridline-color: #E8E8E8; }"
            "QHeaderView::section { background: #E8EEF4; color: #2C3E50; font-weight: bold; font-size: 12px; padding: 6px; border: 1px solid #C8D0D8; }"
            "QTableWidget::item { color: #2C3E50; padding: 4px; }"
            "QTableWidget::item:selected { background: #D5E8F8; color: #1A252F; }"
        )
        self.tbl.doubleClicked.connect(self._view_detail)
        root.addWidget(self.tbl, 1)

        # ── Thống kê nhanh ────────────────────────────────────────────────────
        self.lbl_summary = QLabel("")
        self.lbl_summary.setStyleSheet("color: #7F8C8D; font-size: 12px;")
        root.addWidget(self.lbl_summary)

    # ── DATA ─────────────────────────────────────────────────────────────────

    def load_data(self):
        returns = return_service.get_all()
        self._fill_table(returns)

    def _on_search(self, text: str):
        kw = text.strip()
        if kw:
            returns = return_service.search(kw)
        else:
            returns = return_service.get_all()
        self._fill_table(returns)

    def _fill_table(self, returns: list[dict]):
        self.tbl.setRowCount(0)
        total_refund = 0.0

        for r in returns:
            row = self.tbl.rowCount()
            self.tbl.insertRow(row)

            self.tbl.setItem(row, 0, QTableWidgetItem(r.get("return_code", "")))
            self.tbl.setItem(row, 1, QTableWidgetItem(r.get("order_code", "")))
            self.tbl.setItem(row, 2, QTableWidgetItem(r.get("customer_name") or "Khách lẻ"))
            self.tbl.setItem(row, 3, QTableWidgetItem(r.get("customer_phone") or ""))

            refund = r.get("total_refund", 0)
            total_refund += refund
            itm_refund = QTableWidgetItem(format_currency(refund))
            itm_refund.setForeground(QColor("#E74C3C"))
            itm_refund.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.tbl.setItem(row, 4, itm_refund)

            self.tbl.setItem(row, 5, QTableWidgetItem(r.get("staff_name") or ""))
            self.tbl.setItem(row, 6, QTableWidgetItem(format_datetime(r.get("created_at", ""))))

            # Lưu return_id vào item ẩn
            self.tbl.item(row, 0).setData(Qt.ItemDataRole.UserRole, r.get("id"))

        count = len(returns)
        self.lbl_summary.setText(
            f"Tổng {count} phiếu hoàn  |  Tổng tiền hoàn: {format_currency(total_refund)}"
        )

    # ── ACTIONS ──────────────────────────────────────────────────────────────

    def _open_create_dialog(self):
        dlg = ReturnDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.load_data()
            if callable(self.on_data_changed):
                self.on_data_changed()

    def _view_detail(self, index):
        row = index.row()
        return_id = self.tbl.item(row, 0).data(Qt.ItemDataRole.UserRole)
        if not return_id:
            return

        r = return_service.get_by_id(return_id)
        items = return_service.get_items(return_id)
        if not r:
            return

        lines = [
            f"<b>Mã phiếu:</b> {r['return_code']}",
            f"<b>Mã đơn hàng:</b> {r['order_code']}",
            f"<b>Khách hàng:</b> {r.get('customer_name') or 'Khách lẻ'}  "
            f"({r.get('customer_phone') or '—'})",
            f"<b>Lý do:</b> {r.get('reason') or '—'}",
            f"<b>Tổng tiền hoàn:</b> <span style='color:#E74C3C;font-weight:bold'>"
            f"{format_currency(r.get('total_refund', 0))}</span>",
            f"<b>Thời gian:</b> {format_datetime(r.get('created_at', ''))}",
            "<hr>",
            "<b>Chi tiết sản phẩm hoàn:</b>",
        ]
        for it in items:
            lines.append(
                f"&nbsp;&nbsp;• [{it['product_code']}] {it['product_name']} — "
                f"SL: {it['quantity']} × {format_currency(it['price_sell'])} = "
                f"<b>{format_currency(it['subtotal'])}</b>"
            )

        from PyQt6.QtWidgets import QDialog, QTextBrowser, QVBoxLayout, QPushButton
        dlg = QDialog(self)
        dlg.setWindowTitle(f"Chi tiết phiếu hoàn — {r['return_code']}")
        dlg.setMinimumWidth(480)
        lay = QVBoxLayout(dlg)
        tb = QTextBrowser()
        tb.setHtml("<br>".join(lines))
        lay.addWidget(tb)
        btn_close = QPushButton("Đóng")
        btn_close.clicked.connect(dlg.accept)
        lay.addWidget(btn_close)
        dlg.exec()