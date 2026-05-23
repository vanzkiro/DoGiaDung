"""
modules/inventory.py
Controller màn hình Quản lý Kho (UC5): Nhập kho, Xem lịch sử, Cảnh báo.
"""
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QLabel, QDialog, QFormLayout, QComboBox, QSpinBox,
    QDoubleSpinBox, QTextEdit, QMessageBox, QTabWidget, QHeaderView,
    QLineEdit, QGroupBox, QDialogButtonBox, QFrame
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont

from services.inventory_service import inventory_service
from services.product_service import product_service
from modules.partners import supplier_module
from modules.auth import auth
from utils.helpers import format_currency, format_datetime
from modules.inventory_import_dialog import ImportReceiptDialog
# Dialog xem chi tiết phiếu NHẬP kho (nhấn đúp)
class ImportReceiptDetailDialog(QDialog):
    """Hiển thị chi tiết phiếu nhập kho khi nhấn đúp."""

    def __init__(self, receipt: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Chi Tiết Phiếu Nhập – {receipt.get('receipt_code', '')}")
        self.setMinimumSize(640, 460)
        self._build_ui(receipt)

    def _build_ui(self, r: dict):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        # Thông tin phiếu
        info_group = QGroupBox("Thông tin phiếu nhập")
        info_layout = QFormLayout()
        info_layout.setHorizontalSpacing(16)

        def _field(text: str) -> QLabel:
            lbl = QLabel(str(text))
            lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            return lbl

        info_layout.addRow("Mã phiếu:",     _field(r.get("receipt_code") or "—"))
        info_layout.addRow("Nhà cung cấp:", _field(r.get("supplier_name") or "—"))
        info_layout.addRow("Tổng tiền:",    _field(format_currency(r.get("total_amount", 0))))
        info_layout.addRow("Ghi chú:",      _field(r.get("note") or "—"))
        info_layout.addRow("Ngày tạo:",     _field(format_datetime(r.get("created_at") or "")))
        info_group.setLayout(info_layout)
        layout.addWidget(info_group)

        # Danh sách mặt hàng
        items_group = QGroupBox("Danh sách mặt hàng nhập")
        items_layout = QVBoxLayout()

        tbl = QTableWidget()
        tbl.setColumnCount(5)
        tbl.setHorizontalHeaderLabels(["Mã SP", "Tên sản phẩm", "Số lượng", "Giá nhập", "Thành tiền"])
        tbl.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        tbl.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        tbl.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        tbl.setAlternatingRowColors(True)
        tbl.verticalHeader().setVisible(False)

        receipt_id = r.get("id")
        if receipt_id:
            details = inventory_service.get_receipt_detail(receipt_id)
            tbl.setRowCount(len(details))
            for i, d in enumerate(details):
                subtotal = d.get("subtotal") or (d.get("quantity", 0) * d.get("price_import", 0))
                row_data = [
                    d.get("product_code") or "—",
                    d.get("product_name") or "—",
                    str(d.get("quantity", 0)),
                    format_currency(d.get("price_import", 0)),
                    format_currency(subtotal),
                ]
                for j, val in enumerate(row_data):
                    cell = QTableWidgetItem(str(val))
                    if j in (2, 3, 4):
                        cell.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                    tbl.setItem(i, j, cell)

        items_layout.addWidget(tbl)
        items_group.setLayout(items_layout)
        layout.addWidget(items_group)

        btn_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        btn_box.rejected.connect(self.reject)
        layout.addWidget(btn_box)


# =============================================================================
# Dialog xem chi tiết một dòng lịch sử kho (nhấn đúp)
class StockLogDetailDialog(QDialog):
    """Hiển thị chi tiết một giao dịch kho khi nhấn đúp vào lịch sử."""

    _TYPE_LABELS = {
        "import": ("📦 Nhập kho",   "#27AE60"),
        "export": ("📤 Xuất kho",   "#E74C3C"),
        "adjust": ("🔧 Điều chỉnh", "#2980B9"),
    }

    def __init__(self, log, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Chi Tiết Giao Dịch Kho")
        self.setMinimumSize(420, 320)
        self._build_ui(log)

    def _build_ui(self, log):
        layout = QVBoxLayout(self)
        layout.setSpacing(14)

        change_type = getattr(log, "change_type", "")
        label_text, color = self._TYPE_LABELS.get(change_type, (change_type, "#555"))

        title_lbl = QLabel(label_text)
        title_lbl.setFont(QFont("", 15, QFont.Weight.Bold))
        title_lbl.setStyleSheet(f"color: {color}; padding-bottom: 4px;")
        layout.addWidget(title_lbl)

        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFrameShadow(QFrame.Shadow.Sunken)
        layout.addWidget(line)

        form = QFormLayout()
        form.setHorizontalSpacing(20)
        form.setVerticalSpacing(8)

        def _val(text: str) -> QLabel:
            lbl = QLabel(str(text))
            lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            return lbl

        qty_change = getattr(log, "qty_change", 0)
        qty_str    = f"+{qty_change}" if qty_change > 0 else str(qty_change)
        qty_color  = "#27AE60" if qty_change > 0 else "#E74C3C"

        qty_lbl = QLabel(qty_str)
        qty_lbl.setStyleSheet(f"color: {qty_color}; font-weight: bold;")

        form.addRow("Sản phẩm:",    _val(getattr(log, "product_name", "—")))
        form.addRow("Thay đổi SL:", qty_lbl)
        form.addRow("Tồn trước:",   _val(getattr(log, "qty_before", "—")))
        form.addRow("Tồn sau:",     _val(getattr(log, "qty_after",  "—")))
        form.addRow("Ghi chú:",     _val(getattr(log, "note", "—") or "—"))
        form.addRow("Thời gian:",   _val(format_datetime(getattr(log, "created_at", "") or "")))

        layout.addLayout(form)
        layout.addStretch()

        btn_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        btn_box.rejected.connect(self.reject)
        layout.addWidget(btn_box)


# =============================================================================
# Widget chính: Quản lý Kho
class InventoryWidget(QWidget):
    """Widget chính quản lý kho."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._receipts          = []   # toàn bộ phiếu nhập từ DB
        self._logs              = []   # toàn bộ lịch sử kho từ DB
        self._filtered_receipts = []   # sau khi áp filter tìm kiếm
        self._filtered_logs     = []   # sau khi áp filter lịch sử
        self.on_data_changed    = None # callback do MainWindow gắn vào
        self._build_ui()
        self.load_data()

    # ── Xây dựng giao diện 
    def _build_ui(self):
        layout = QVBoxLayout(self)
        tabs = QTabWidget()

        # Tab 1: Phiếu nhập kho 
        tab_import    = QWidget()
        import_layout = QVBoxLayout(tab_import)

        toolbar = QHBoxLayout()
        btn_import = QPushButton("📦 Tạo phiếu nhập kho")
        btn_import.setStyleSheet(
            "background-color: #27AE60; color: white; font-weight: bold;"
            "padding: 7px 16px; border-radius: 5px; border: none;"
        )
        btn_import.clicked.connect(self._create_receipt)

        self.txt_receipt_search = QLineEdit()
        self.txt_receipt_search.setPlaceholderText("🔍 Tìm mã phiếu hoặc nhà cung cấp...")
        self.txt_receipt_search.setMinimumWidth(260)
        self.txt_receipt_search.textChanged.connect(self._filter_receipts)

        hint_lbl = QLabel("💡 Nhấn đúp để xem chi tiết")
        hint_lbl.setStyleSheet("color: #888; font-style: italic; font-size: 11px;")

        toolbar.addWidget(btn_import)
        toolbar.addSpacing(12)
        toolbar.addWidget(self.txt_receipt_search)
        toolbar.addStretch()
        toolbar.addWidget(hint_lbl)
        import_layout.addLayout(toolbar)

        self.tbl_receipts = QTableWidget()
        self.tbl_receipts.setColumnCount(5)
        self.tbl_receipts.setHorizontalHeaderLabels(
            ["Mã phiếu", "Nhà cung cấp", "Tổng tiền", "Ghi chú", "Ngày tạo"]
        )
        
        header = self.tbl_receipts.horizontalHeader()
        
        # ================== CĂN CHỈNH CỘT ==================
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)  # Mã phiếu
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)            # Nhà cung cấp - cố định
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)  # Tổng tiền
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)          # Ghi chú - giãn ra
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)  # Ngày tạo

        # Đặt chiều rộng cụ thể
        self.tbl_receipts.setColumnWidth(0, 125)   # Mã phiếu
        self.tbl_receipts.setColumnWidth(1, 245)   # ← Nhà cung cấp (đã thu nhỏ)
        self.tbl_receipts.setColumnWidth(2, 135)   # Tổng tiền
        self.tbl_receipts.setColumnWidth(4, 105)   # Ngày tạo

        self.tbl_receipts.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tbl_receipts.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tbl_receipts.setAlternatingRowColors(True)
        self.tbl_receipts.verticalHeader().setVisible(False)
        self.tbl_receipts.setToolTip("Nhấn đúp để xem chi tiết phiếu nhập")
       
        # ✅ Kết nối sự kiện nhấn đúp
        self.tbl_receipts.cellDoubleClicked.connect(self._on_receipt_double_click)

        import_layout.addWidget(self.tbl_receipts)
        tabs.addTab(tab_import, "📦 Phiếu Nhập Kho")

        # Tab 2: Lịch sử kho 
        tab_log    = QWidget()
        log_layout = QVBoxLayout(tab_log)

        log_toolbar = QHBoxLayout()

        self.txt_log_search = QLineEdit()
        self.txt_log_search.setPlaceholderText("🔍 Tìm tên sản phẩm...")
        self.txt_log_search.setMinimumWidth(200)
        self.txt_log_search.textChanged.connect(self._filter_logs)

        self.cmb_log_type = QComboBox()
        self.cmb_log_type.addItems(["Tất cả loại", "📦 Nhập kho", "📤 Xuất kho"])
        self.cmb_log_type.currentIndexChanged.connect(self._filter_logs)

        from PyQt6.QtWidgets import QDateEdit
        from PyQt6.QtCore import QDate
        self.date_from = QDateEdit()
        self.date_from.setCalendarPopup(True)
        self.date_from.setDate(QDate.currentDate().addMonths(-1))
        self.date_from.setDisplayFormat("dd/MM/yyyy")
        self.date_from.dateChanged.connect(self._filter_logs)

        self.date_to = QDateEdit()
        self.date_to.setCalendarPopup(True)
        self.date_to.setDate(QDate.currentDate())
        self.date_to.setDisplayFormat("dd/MM/yyyy")
        self.date_to.dateChanged.connect(self._filter_logs)

        log_hint = QLabel("💡 Nhấn đúp để xem chi tiết")
        log_hint.setStyleSheet("color: #888; font-style: italic; font-size: 11px;")

        log_toolbar.addWidget(self.txt_log_search)
        log_toolbar.addSpacing(8)
        log_toolbar.addWidget(self.cmb_log_type)
        log_toolbar.addSpacing(8)
        log_toolbar.addWidget(QLabel("Từ:"))
        log_toolbar.addWidget(self.date_from)
        log_toolbar.addWidget(QLabel("Đến:"))
        log_toolbar.addWidget(self.date_to)
        log_toolbar.addStretch()
        log_toolbar.addWidget(log_hint)
        log_layout.addLayout(log_toolbar)

        self.tbl_logs = QTableWidget()
        self.tbl_logs.setColumnCount(8)
        self.tbl_logs.setHorizontalHeaderLabels(
            ["Sản phẩm", "Loại", "Số lượng", "Trước", "Sau", "Người thực hiện", "Ghi chú", "Thời gian"]
        )
        self.tbl_logs.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tbl_logs.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tbl_logs.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tbl_logs.setAlternatingRowColors(True)
        self.tbl_logs.verticalHeader().setVisible(False)
        self.tbl_logs.setToolTip("Nhấn đúp để xem chi tiết giao dịch")
        # ✅ Kết nối sự kiện nhấn đúp
        self.tbl_logs.cellDoubleClicked.connect(self._on_log_double_click)

        log_layout.addWidget(self.tbl_logs)
        tabs.addTab(tab_log, "📋 Lịch Sử Kho")

        # Tab 3: Cảnh báo tồn kho 
        tab_alert    = QWidget()
        alert_layout = QVBoxLayout(tab_alert)

        self.tbl_alerts = QTableWidget()
        self.tbl_alerts.setColumnCount(4)
        self.tbl_alerts.setHorizontalHeaderLabels(
            ["Mã SP", "Tên sản phẩm", "Tồn kho", "Trạng thái"]
        )
        self.tbl_alerts.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.tbl_alerts.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tbl_alerts.setAlternatingRowColors(True)
        self.tbl_alerts.verticalHeader().setVisible(False)

        alert_layout.addWidget(self.tbl_alerts)
        tabs.addTab(tab_alert, "⚠️ Cảnh Báo Tồn Kho")

        layout.addWidget(tabs)

    # ── Nạp / làm mới dữ liệu (tự động sau mỗi thao tác) 
    def load_data(self):
        """Làm mới toàn bộ dữ liệu từ DB rồi áp lại filter hiện tại."""
        self._receipts = inventory_service.get_import_receipts()
        self._logs     = inventory_service.get_stock_logs()
        # Áp filter (giữ nguyên điều kiện người dùng đang chọn)
        self._filter_receipts()
        self._filter_logs()

        # Cảnh báo tồn kho
        low = product_service.get_low_stock()
        self.tbl_alerts.setRowCount(len(low))
        for i, p in enumerate(low):
            status = "⚠️ Sắp hết" if p.stock_qty > 0 else "❌ Hết hàng"
            for j, val in enumerate([p.code, p.name, str(p.stock_qty), status]):
                cell = QTableWidgetItem(val)
                cell.setBackground(
                    QColor("#FFECB3") if p.stock_qty > 0 else QColor("#FFCDD2")
                )
                self.tbl_alerts.setItem(i, j, cell)

    # ── Render bảng phiếu nhập 
    def _render_receipts(self, data: list):
        self.tbl_receipts.setRowCount(len(data))
        for i, r in enumerate(data):
            row_data = [
                r["receipt_code"],
                r.get("supplier_name") or "—",
                format_currency(r["total_amount"]),
                r.get("note") or "—",
                format_datetime(r["created_at"]),
            ]
            for j, val in enumerate(row_data):
                cell = QTableWidgetItem(str(val))
                if j == 2:
                    cell.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.tbl_receipts.setItem(i, j, cell)

    def _render_logs(self, data: list):
        self.tbl_logs.setRowCount(len(data))
        for i, log in enumerate(data):
            qty_str = f"+{log.qty_change}" if log.qty_change > 0 else str(log.qty_change)
            row_data = [
                log.product_name,
                log.change_label,
                qty_str,
                str(log.qty_before),
                str(log.qty_after),
                log.user_name or "—",
                log.note or "—",
                format_datetime(log.created_at),
            ]
            for j, val in enumerate(row_data):
                cell = QTableWidgetItem(str(val))
                if j == 2:  # Cột số lượng
                    cell.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                    if log.qty_change > 0:
                        cell.setForeground(QColor("#27AE60"))
                    elif log.qty_change < 0:
                        cell.setForeground(QColor("#E74C3C"))
                self.tbl_logs.setItem(i, j, cell)

    # ── Filter phiếu nhập (tìm kiếm theo mã / nhà cung cấp) 
    def _filter_receipts(self):
        kw = self.txt_receipt_search.text().strip().lower()
        if kw:
            self._filtered_receipts = [
                r for r in self._receipts
                if kw in r["receipt_code"].lower()
                or kw in (r.get("supplier_name") or "").lower()
            ]
        else:
            self._filtered_receipts = list(self._receipts)
        self._render_receipts(self._filtered_receipts)

    # ── Filter lịch sử kho (loại + ngày + tên SP) 
    def _filter_logs(self):
        from PyQt6.QtCore import QDate
        type_map = {1: "import", 2: "export"}
        type_idx = self.cmb_log_type.currentIndex()   # 0 = tất cả
        kw       = self.txt_log_search.text().strip().lower()
        d_from   = self.date_from.date().toPyDate()
        d_to     = self.date_to.date().toPyDate()

        result = []
        for log in self._logs:
            # Lọc loại
            if type_idx > 0 and log.change_type != type_map.get(type_idx):
                continue
            # Lọc tên sản phẩm
            if kw and kw not in log.product_name.lower():
                continue
            # Lọc ngày
            if log.created_at:
                try:
                    from datetime import datetime as _dt
                    log_date = _dt.fromisoformat(log.created_at[:10]).date()
                    if not (d_from <= log_date <= d_to):
                        continue
                except Exception:
                    pass
            result.append(log)

        self._filtered_logs = result
        self._render_logs(self._filtered_logs)

    # ── Xử lý nhấn đúp: Phiếu nhập
    def _on_receipt_double_click(self, row: int, _col: int):
        if row < 0 or row >= len(self._filtered_receipts):
            return
        dlg = ImportReceiptDetailDialog(self._filtered_receipts[row], parent=self)
        dlg.exec()

    # ── Xử lý nhấn đúp: Lịch sử kho 
    def _on_log_double_click(self, row: int, _col: int):
        if row < 0 or row >= len(self._filtered_logs):
            return
        dlg = StockLogDetailDialog(self._filtered_logs[row], parent=self)
        dlg.exec()

    # ── Tạo phiếu nhập → tự động làm mới sau khi lưu 
    def _create_receipt(self):
        dlg = ImportReceiptDialog(parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            try:
                user = auth.get_current_user()
                data = dlg.receipt_data
                inventory_service.import_stock(
                    supplier_id=data["supplier_id"],
                    items=data["items"],
                    note=data["note"],
                    user_id=user.id if user else 1,
                )
                # ✅ Tự động làm mới ngay sau khi lưu
                self.load_data()
                # Notify ProductsWidget cập nhật tồn kho
                if callable(self.on_data_changed):
                    self.on_data_changed()
                QMessageBox.information(
                    self, "Thành công",
                    "Đã lưu phiếu nhập kho và cập nhật tồn kho."
                )
            except Exception as e:
                QMessageBox.critical(self, "Lỗi", str(e))