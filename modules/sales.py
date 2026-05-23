"""
modules/sales.py
Controller màn hình Bán Hàng (UC6 + UC7).
Thay đổi v7:
  - Sửa lại layout SalesWidget._build_ui() rõ ràng 2 hàng:
      Hàng 1: ô tìm kiếm + filter trạng thái (full width)
      Hàng 2: các nút action
  - Bỏ hoàn toàn _patch_sales_toolbar() trong main.py (không cần nữa)
  - Tìm khách theo SĐT realtime thay ComboBox
  - Nút "Tạo khách hàng mới" mở inline form; hủy/không tạo -> Khách lẻ
  - Gộp "Xác nhận & Thanh toán" thành 1 luồng
  - Thanh toán hỗ trợ Tiền mặt và QR/Chuyển khoản
"""
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QLabel, QDialog, QFormLayout, QSpinBox,
    QDoubleSpinBox, QMessageBox, QHeaderView, QLineEdit, QGroupBox,
    QSplitter, QTextBrowser, QFrame, QComboBox, QRadioButton,
    QSizePolicy, QButtonGroup
)
from PyQt6.QtCore import Qt, QTimer, QSize
from PyQt6.QtGui import QShortcut, QKeySequence
from PyQt6.QtGui import QColor, QFont, QImage, QPixmap, QIcon, QPainter, QPen
from PyQt6.QtPrintSupport import QPrinter, QPrintDialog
import qrcode

from models.order import Order, OrderItem
from services.order_service import order_service
from services.product_service import product_service
from modules.partners import customer_module
from modules.auth import auth
from models.order import Order
from models.customer import Customer
from utils.helpers import format_currency, format_datetime, status_label, status_color
from utils.validators import validate_phone



def _make_trash_icon(size=16) -> QIcon:
    """Tạo icon thùng rác bằng QPainter — không cần file ảnh."""
    from PyQt6.QtCore import QRect
    px = QPixmap(size, size)
    px.fill(Qt.GlobalColor.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor("#E74C3C"))
    pen.setWidth(2)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    m = size // 8
    w = size - m * 2
    # nắp thùng
    p.drawLine(m, m * 2, size - m, m * 2)
    p.drawLine(m + w // 3, m, m + w * 2 // 3, m)
    # thân thùng
    p.drawRoundedRect(m + 1, m * 2 + 1, w - 2, size - m * 3 - 1, 1, 1)
    # 2 đường dọc bên trong
    p.drawLine(size // 2 - 2, m * 3, size // 2 - 2, size - m * 2)
    p.drawLine(size // 2 + 2, m * 3, size // 2 + 2, size - m * 2)
    p.end()
    return QIcon(px)


class CustomerQuickForm(QDialog):
    """Form tạo nhanh khách hàng mới, prefill SĐT từ ô tìm kiếm."""

    def __init__(self, phone_prefill: str = "", parent=None):
        super().__init__(parent)
        self.setWindowTitle("Tạo khách hàng mới")
        self.setFixedWidth(400)
        self.created_customer: Customer | None = None
        self._build_ui(phone_prefill)

    def _build_ui(self, phone_prefill):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(20, 20, 20, 20)

        title = QLabel("Thông tin khách hàng mới")
        title.setStyleSheet("font-size: 14px; font-weight: bold; color: #2C3E50;")
        layout.addWidget(title)

        form = QFormLayout()
        form.setSpacing(8)
        self.txt_phone = QLineEdit(phone_prefill)
        self.txt_phone.setPlaceholderText("VD: 0912345678")
        self.txt_name = QLineEdit()
        self.txt_name.setPlaceholderText("Họ và tên")
        self.txt_address = QLineEdit()
        self.txt_address.setPlaceholderText("Địa chỉ (tùy chọn)")
        self.txt_email = QLineEdit()
        self.txt_email.setPlaceholderText("Email (tùy chọn)")
        form.addRow("SĐT *:", self.txt_phone)
        form.addRow("Họ tên *:", self.txt_name)
        form.addRow("Địa chỉ:", self.txt_address)
        form.addRow("Email:", self.txt_email)
        layout.addLayout(form)

        self.lbl_err = QLabel("")
        self.lbl_err.setStyleSheet("color: #E74C3C; font-size: 11px;")
        layout.addWidget(self.lbl_err)

        btns = QHBoxLayout()
        btn_save = QPushButton("Tạo khách hàng")
        btn_save.setStyleSheet(
            "background-color: #27AE60; color: white; font-weight: bold;"
            "padding: 8px 16px; border-radius: 4px;"
        )
        btn_cancel = QPushButton("Hủy — Dùng khách lẻ")
        btn_cancel.clicked.connect(self.reject)
        btn_save.clicked.connect(self._save)
        btns.addWidget(btn_save)
        btns.addWidget(btn_cancel)
        layout.addLayout(btns)

    def _save(self):
        from utils.validators import validate_email, validate_phone  # đảm bảo import đúng
 
        phone = self.txt_phone.text().strip()
        name  = self.txt_name.text().strip()
        email = self.txt_email.text().strip()
 
        # Kiểm tra bắt buộc
        if not phone or not name:
            self.lbl_err.setText("SĐT và Họ tên không được để trống.")
            return
 
        # ← SỬA: unpack tuple thay vì check bool trực tiếp
        ok, msg = validate_phone(phone)
        if not ok:
            self.lbl_err.setText(msg)
            self.txt_phone.setFocus()
            self.txt_phone.selectAll()
            return
 
        ok, msg = validate_email(email)
        if not ok:
            self.lbl_err.setText(msg)
            self.txt_email.setFocus()
            return
 
        try:
            c = Customer(
                phone=phone,
                full_name=name,
                address=self.txt_address.text().strip(),
                email=email,
            )
            cid = customer_module.add(c)
            c.id = cid
            self.created_customer = c
            self.accept()
        except Exception as e:
            self.lbl_err.setText(str(e))

class PaymentDialog(QDialog):
    """Dialog xác nhận & thanh toán — hỗ trợ Tiền mặt và QR Code thực tế."""

    def __init__(self, order: Order, parent=None):
        super().__init__(parent)
        self.order = order
        self.setWindowTitle(f"Xác nhận & Thanh Toán — {order.order_code}")
        self.setFixedSize(480, 520)
        self.paid_amount = order.final_amount
        self.payment_method = "Tiền mặt"
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(24, 20, 24, 20)

        # Số tiền cần thu
        amount_box = QHBoxLayout()
        amount_box.addWidget(QLabel("Số tiền cần thu:"))
        lbl_amount = QLabel(format_currency(self.order.final_amount))
        lbl_amount.setStyleSheet("font-size: 24px; font-weight: bold; color: #E74C3C;")
        amount_box.addStretch()
        amount_box.addWidget(lbl_amount)
        layout.addLayout(amount_box)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        layout.addWidget(sep)

        # Chọn phương thức
        method_grp = QGroupBox("Phương thức thanh toán")
        method_layout = QHBoxLayout(method_grp)
        self.rb_cash = QRadioButton("💵 Tiền mặt")
        self.rb_transfer = QRadioButton("📱 QR / Chuyển khoản")
        self.rb_cash.setChecked(True)
        self.rb_cash.toggled.connect(self._on_method_changed)
        method_layout.addWidget(self.rb_cash)
        method_layout.addWidget(self.rb_transfer)
        layout.addWidget(method_grp)

        # Phần Tiền mặt
        self.cash_section = QWidget()
        cash_layout = QFormLayout(self.cash_section)
        cash_layout.setContentsMargins(0, 0, 0, 0)
        self.spin_paid = QDoubleSpinBox()
        self.spin_paid.setRange(0, 999_000_000)
        self.spin_paid.setValue(self.order.final_amount)
        self.spin_paid.setSuffix(" đ")
        self.spin_paid.setDecimals(0)
        self.spin_paid.setSingleStep(10000)
        self.spin_paid.valueChanged.connect(self._update_change)
        cash_layout.addRow("Tiền khách đưa:", self.spin_paid)
        self.lbl_change = QLabel("0 đ")
        self.lbl_change.setStyleSheet("font-size: 18px; font-weight: bold; color: #27AE60;")
        cash_layout.addRow("Tiền thừa:", self.lbl_change)
        layout.addWidget(self.cash_section)

        # === PHẦN QR CODE ===
        self.qr_section = QWidget()
        qr_layout = QVBoxLayout(self.qr_section)
        qr_layout.setContentsMargins(0, 0, 0, 0)
        qr_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.lbl_qr = QLabel()
        self.lbl_qr.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_qr.setMinimumSize(240, 240)
        self.lbl_qr.setStyleSheet("background: white; border: 2px solid #E2E8F0; border-radius: 8px;")
        qr_layout.addWidget(self.lbl_qr)

        self.lbl_qr_info = QLabel()
        self.lbl_qr_info.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_qr_info.setStyleSheet("color: #2C3E50; font-size: 13px; padding: 8px;")
        qr_layout.addWidget(self.lbl_qr_info)

        layout.addWidget(self.qr_section)
        self.qr_section.setVisible(False)

        layout.addStretch()

        # Nút
        btns = QHBoxLayout()
        btn_confirm = QPushButton("✅ Xác nhận thanh toán")
        btn_confirm.setStyleSheet(
            "background-color: #2980B9; color: white; font-weight: bold;"
            "padding: 10px 24px; border-radius: 6px; font-size: 14px;"
        )
        btn_confirm.clicked.connect(self._confirm)
        btn_cancel = QPushButton("Hủy")
        btn_cancel.clicked.connect(self.reject)
        btns.addStretch()
        btns.addWidget(btn_confirm)
        btns.addWidget(btn_cancel)
        layout.addLayout(btns)

        # Tạo QR ngay khi mở dialog (nếu chọn QR)
        self._generate_qr()

    def _on_method_changed(self, is_cash: bool):
        self.cash_section.setVisible(is_cash)
        self.qr_section.setVisible(not is_cash)
        self.payment_method = "Tiền mặt" if is_cash else "QR/Chuyển khoản"

    def _update_change(self, value):
        change = value - self.order.final_amount
        self.lbl_change.setText(format_currency(change))

    def _generate_qr(self):
        """Tạo QR Code rõ nét, không bị lệch, không vạch trắng"""
        try:
            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_H,
                box_size=8,
                border=3,
            )

            qr_data = f"""
VIETQR
Số tiền: {int(self.order.final_amount)}
Nội dung CK: {self.order.order_code}
STK: 123456789012
Ngân hàng: Vietcombank
Tên: Dai Ly Doi Gia Dung
            """.strip()

            qr.add_data(qr_data)
            qr.make(fit=True)

            # Tạo ảnh PIL
            img = qr.make_image(fill_color="#1E3160", back_color="#FFFFFF")

            # === CÁCH CHUYỂN ĐỔI ĐÚNG ===
            img = img.convert('RGB')
            width, height = img.size
            
            # Tạo QImage đúng cách
            qt_image = QImage(img.tobytes(), width, height, width * 3, QImage.Format.Format_RGB888)
            
            # Chuyển sang Pixmap và scale mượt
            pixmap = QPixmap.fromImage(qt_image)
            pixmap = pixmap.scaled(240, 240, 
                                  Qt.AspectRatioMode.KeepAspectRatio, 
                                  Qt.TransformationMode.SmoothTransformation)

            self.lbl_qr.setPixmap(pixmap)
            self.lbl_qr_info.setText(
                f"<b>Mã đơn:</b> {self.order.order_code}<br>"
                f"<b>Số tiền:</b> {format_currency(self.order.final_amount)}"
            )

        except Exception as e:
            print("QR Error:", e)
            self.lbl_qr.setText("❌ Không tạo được QR")
            self.lbl_qr.setStyleSheet("color:#E74C3C; font-size:14px; padding:20px;")

    def _confirm(self):
        if self.rb_cash.isChecked():
            self.paid_amount = self.spin_paid.value()
            self.payment_method = "Tiền mặt"
            # Kiểm tra tiền khách đưa phải >= tổng đơn
            if self.paid_amount < self.order.final_amount:
                from PyQt6.QtWidgets import QMessageBox
                QMessageBox.warning(
                    self,
                    "Số tiền không đủ",
                    f"Tiền khách đưa ({format_currency(self.paid_amount)}) "
                    f"không đủ so với tổng đơn ({format_currency(self.order.final_amount)}).\n"
                    f"Vui lòng nhập lại!"
                )
                self.spin_paid.setFocus()
                return
        else:
            self.paid_amount = self.order.final_amount
            self.payment_method = "QR/Chuyển khoản"
        self.accept()
class OrderFormDialog(QDialog):
    """Dialog tạo / sửa đơn hàng với tìm khách theo SĐT realtime."""

    def __init__(self, order: Order = None, parent=None):
        super().__init__(parent)
        self.order = order
        self.setWindowTitle(
            "Tạo đơn hàng" if not order else f"Sửa đơn — {order.order_code}"
        )
        self.setMinimumSize(1100, 700)
        self._cart = []
        self._selected_customer: Customer | None = None
        self._search_timer = QTimer()
        self._search_timer.setSingleShot(True)
        self._search_timer.timeout.connect(self._do_search_customer)
        self._build_ui()
        self._load_products()
        if order:
            self._populate(order)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(12, 12, 12, 12)

        # ==================== KHÁCH HÀNG ====================
        customer_grp = QGroupBox("Khách hàng")
        cg_layout = QVBoxLayout(customer_grp)
        cg_layout.setSpacing(8)

        row1 = QHBoxLayout()
        row1.addWidget(QLabel("Tìm SĐT:"))

        self.txt_phone_search = QLineEdit()
        self.txt_phone_search.setPlaceholderText("Nhập số điện thoại để tìm...")
        self.txt_phone_search.setMinimumWidth(220)
        self.txt_phone_search.textChanged.connect(self._on_phone_typing)
        row1.addWidget(self.txt_phone_search)

        self.lbl_customer_info = QLabel("— Khách lẻ (chưa chọn) —")
        self.lbl_customer_info.setStyleSheet("""
            color: #7F8C8D; font-style: italic; 
            padding: 6px 10px; background: #F8F9FA; 
            border-radius: 5px; border: 1px solid #DEE2E6;
        """)
        self.lbl_customer_info.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        row1.addWidget(self.lbl_customer_info, 1)

        self.btn_new_customer = QPushButton("Tạo khách hàng mới")
        self.btn_new_customer.setStyleSheet("""
            QPushButton {
                background-color: #27AE60;
                color: white;
                font-weight: bold;
                padding: 6px 14px;
                border-radius: 5px;
                border: none;
            }
            QPushButton:hover { background-color: #2ECC71; }
            QPushButton:pressed { background-color: #219653; }
        """)
        self.btn_new_customer.clicked.connect(self._open_new_customer_form)
        row1.addWidget(self.btn_new_customer)

        self.btn_clear_customer = QPushButton("Xóa")
        self.btn_clear_customer.setMaximumWidth(70)
        self.btn_clear_customer.setStyleSheet("""
            QPushButton {
                background-color: #E74C3C;
                color: white;
                padding: 6px 12px;
                border-radius: 5px;
                border: none;
            }
            QPushButton:hover { background-color: #EC7063; }
        """)
        self.btn_clear_customer.clicked.connect(self._clear_customer)
        self.btn_clear_customer.setVisible(False)
        row1.addWidget(self.btn_clear_customer)

        cg_layout.addLayout(row1)

        # Ghi chú
        note_row = QHBoxLayout()
        note_row.addWidget(QLabel("Ghi chú:"))
        self.txt_note = QLineEdit()
        self.txt_note.setPlaceholderText("Ghi chú đơn hàng (tùy chọn)")
        note_row.addWidget(self.txt_note)
        cg_layout.addLayout(note_row)

        layout.addWidget(customer_grp)

        # ==================== SPLITTER ====================
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left - Sản phẩm
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.addWidget(QLabel("Danh sách sản phẩm:"))
        
        self.txt_search_product = QLineEdit()
        self.txt_search_product.setPlaceholderText("Tìm theo tên hoặc mã SP...")
        self.txt_search_product.textChanged.connect(self._filter_products)
        ll.addWidget(self.txt_search_product)

        self.lst_products = QTableWidget(0, 3)
        self.lst_products.setHorizontalHeaderLabels(["Mã", "Tên sản phẩm", "Giá bán"])
        self.lst_products.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.lst_products.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.lst_products.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        ll.addWidget(self.lst_products)

        qty_row = QHBoxLayout()
        qty_row.addWidget(QLabel("Số lượng:"))
        self.spin_qty = QSpinBox()
        self.spin_qty.setRange(1, 9999)
        self.spin_qty.setValue(1)

        btn_add = QPushButton("➕ Thêm vào đơn")
        btn_add.setStyleSheet("""
            QPushButton {
                background-color: #27AE60; 
                color: white; 
                font-weight: bold;
                padding: 8px 16px; 
                border-radius: 5px; 
                border: none;
            }
            QPushButton:hover { background-color: #2ECC71; }
        """)
        btn_add.clicked.connect(self._add_to_cart)
        qty_row.addWidget(self.spin_qty)
        qty_row.addStretch()
        qty_row.addWidget(btn_add)
        ll.addLayout(qty_row)

        splitter.addWidget(left)

        # Right - Giỏ hàng
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.addWidget(QLabel("Đơn hàng hiện tại:"))

        self.tbl_cart = QTableWidget(0, 5)
        self.tbl_cart.setHorizontalHeaderLabels(["Sản phẩm", "SL", "Đơn giá", "Thành tiền", ""])
        self.tbl_cart.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tbl_cart.setColumnWidth(4, 45)
        rl.addWidget(self.tbl_cart)

        # Giảm giá
        disc_row = QHBoxLayout()
        disc_row.addWidget(QLabel("Giảm giá (%):"))

        self.cmb_holiday = QComboBox()
        self.cmb_holiday.setMaximumWidth(210)
        self.cmb_holiday.setToolTip("Chọn nhanh % giảm giá theo ngày lễ")
        self.cmb_holiday.addItems([
            "— Ngày lễ —",
            "Tết Nguyên Đán (10%)",
            "30/4 – 1/5 Lao Động (8%)",
            "Quốc Khánh 2/9 (7%)",
            "Giáng Sinh 25/12 (5%)",
            "Năm Mới 1/1 (5%)",
            "Valentine 14/2 (5%)",
            "Ngày Phụ Nữ 8/3 (5%)",
            "Tết Trung Thu (6%)",
            "Khuyến Mãi Đặc Biệt (15%)",
        ])
        self._holiday_pct_map = {
            "Tết Nguyên Đán (10%)": 10.0,
            "30/4 – 1/5 Lao Động (8%)": 8.0,
            "Quốc Khánh 2/9 (7%)": 7.0,
            "Giáng Sinh 25/12 (5%)": 5.0,
            "Năm Mới 1/1 (5%)": 5.0,
            "Valentine 14/2 (5%)": 5.0,
            "Ngày Phụ Nữ 8/3 (5%)": 5.0,
            "Tết Trung Thu (6%)": 6.0,
            "Khuyến Mãi Đặc Biệt (15%)": 15.0,
        }
        self.cmb_holiday.currentTextChanged.connect(self._on_holiday_selected)
        disc_row.addWidget(self.cmb_holiday)
        disc_row.addSpacing(6)

        self.spin_discount = QDoubleSpinBox()
        self.spin_discount.setRange(0, 100)
        self.spin_discount.setSuffix(" %")
        self.spin_discount.setDecimals(1)
        self.spin_discount.setSingleStep(1.0)
        self.spin_discount.setMaximumWidth(85)
        self.spin_discount.setToolTip("Nhập % giảm giá (0 – 100%)")
        self.spin_discount.valueChanged.connect(self._update_total)
        disc_row.addStretch()
        disc_row.addWidget(self.spin_discount)
        rl.addLayout(disc_row)

        self.lbl_discount_info = QLabel("Tiết kiệm: 0 đ")
        self.lbl_discount_info.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.lbl_discount_info.setStyleSheet("color: #E74C3C; font-style: italic;")
        rl.addWidget(self.lbl_discount_info)

        self.lbl_total = QLabel("Tổng: 0 đ")
        self.lbl_total.setStyleSheet("""
            font-size: 15px; font-weight: bold; color: #E74C3C;
            padding: 8px; background: #FEF9E7; border-radius: 6px;
        """)
        self.lbl_total.setAlignment(Qt.AlignmentFlag.AlignRight)
        rl.addWidget(self.lbl_total)

        splitter.addWidget(right)
        splitter.setSizes([500, 560])
        layout.addWidget(splitter, 1)

        # Nút dưới
        btns = QHBoxLayout()

        if self.order:  # ← Đang SỬA đơn
            btn_confirm_pay = QPushButton("💾 Cập nhật đơn hàng")
            btn_confirm_pay.setStyleSheet("""
                QPushButton {
                    background-color: #2980B9;
                    color: white;
                    font-weight: bold;
                    padding: 10px 24px;
                    border-radius: 6px;
                    font-size: 14px;
                    border: none;
                }
                QPushButton:hover { background-color: #3498DB; }
                QPushButton:pressed { background-color: #1F618D; }
            """)
            btn_confirm_pay.clicked.connect(lambda: self._save(and_pay=False))  # ← and_pay=False
        else:           # ← Đang TẠO đơn mới
            btn_confirm_pay = QPushButton("✅ Xác nhận & Thanh toán")
            btn_confirm_pay.setStyleSheet("""
                QPushButton {
                    background-color: #E67E22;
                    color: white;
                    font-weight: bold;
                    padding: 10px 24px;
                    border-radius: 6px;
                    font-size: 14px;
                    border: none;
                }
                QPushButton:hover { background-color: #F39C12; }
                QPushButton:pressed { background-color: #D35400; }
            """)
            btn_confirm_pay.clicked.connect(lambda: self._save(and_pay=True))

        btn_cancel = QPushButton("Hủy")
        btn_cancel.setStyleSheet("""
            QPushButton {
                padding: 10px 20px;
                border: 1px solid #BDC3C7;
                border-radius: 6px;
            }
            QPushButton:hover { background-color: #ECF0F1; }
        """)
        btn_cancel.clicked.connect(self.reject)

        btns.addStretch()
        btns.addWidget(btn_confirm_pay)
        btns.addWidget(btn_cancel)
        layout.addLayout(btns)

    # ====================== CÁC HÀM KHÁC (GIỮ NGUYÊN) ======================
    def _on_phone_typing(self, text):
        self._search_timer.stop()
        if len(text.strip()) >= 3:
            self._search_timer.start(400)
        elif not text.strip():
            self._clear_customer()

    def _do_search_customer(self):
        phone = self.txt_phone_search.text().strip()
        if not phone:
            return
        c = customer_module.get_by_phone(phone)
        if c:
            self._set_customer(c)
        else:
            self.lbl_customer_info.setText(
                f"Không tìm thấy SĐT '{phone}' — Nhấn 'Tạo khách hàng mới' hoặc dùng khách lẻ"
            )
            self.lbl_customer_info.setStyleSheet(
                "color: #E67E22; font-style: italic; padding: 4px 8px;"
                "background: #FEF9E7; border-radius: 4px; border: 1px solid #F39C12;"
            )
            self._selected_customer = None
            self.btn_clear_customer.setVisible(False)

    def _set_customer(self, c: Customer):
        self._selected_customer = c
        info = f"{c.full_name}  |  {c.phone}"
        if c.address:
            info += f"  |  {c.address}"
        self.lbl_customer_info.setText(info)
        self.lbl_customer_info.setStyleSheet(
            "color: #1E8449; font-weight: bold; padding: 4px 8px;"
            "background: #EAFAF1; border-radius: 4px; border: 1px solid #27AE60;"
        )
        self.btn_clear_customer.setVisible(True)

    def _clear_customer(self):
        self._selected_customer = None
        self.txt_phone_search.clear()
        self.lbl_customer_info.setText("— Khách lẻ (chưa chọn) —")
        self.lbl_customer_info.setStyleSheet(
            "color: #7F8C8D; font-style: italic; padding: 4px 8px;"
            "background: #F8F9FA; border-radius: 4px; border: 1px solid #DEE2E6;"
        )
        self.btn_clear_customer.setVisible(False)

    def _open_new_customer_form(self):
        phone_hint = self.txt_phone_search.text().strip()
        dlg = CustomerQuickForm(phone_hint, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.created_customer:
            c = dlg.created_customer
            self.txt_phone_search.setText(c.phone)
            self._set_customer(c)
            QMessageBox.information(
                self, "Thành công",
                f"Đã tạo khách hàng '{c.full_name}' ({c.phone})."
            )

    def _load_products(self):
        self._all_products = product_service.get_all()
        self._visible_products = self._all_products
        self._render_products(self._all_products)

    def _render_products(self, products):
        self.lst_products.setRowCount(len(products))
        for i, p in enumerate(products):
            self.lst_products.setItem(i, 0, QTableWidgetItem(p.code))
            self.lst_products.setItem(i, 1, QTableWidgetItem(p.name))
            self.lst_products.setItem(i, 2, QTableWidgetItem(format_currency(p.price_sell)))
        self._visible_products = products

    def _filter_products(self, kw):
        kw = kw.lower()
        filtered = [p for p in self._all_products
                    if kw in p.name.lower() or kw in p.code.lower()]
        self._render_products(filtered)

    def _add_to_cart(self):
        row = self.lst_products.currentRow()
        if row < 0 or row >= len(self._visible_products):
            QMessageBox.warning(self, "Thông báo", "Vui lòng chọn sản phẩm.")
            return
        p = self._visible_products[row]
        qty = self.spin_qty.value()
        if qty > p.stock_qty:
            QMessageBox.warning(self, "Cảnh báo", f"'{p.name}' chỉ còn {p.stock_qty} trong kho.")
            return

        for item in self._cart:
            if item["product_id"] == p.id:
                new_qty = item["qty"] + qty
                if new_qty > p.stock_qty:
                    QMessageBox.warning(self, "Cảnh báo", f"Tổng số lượng vượt tồn kho ({p.stock_qty}).")
                    return
                item["qty"] = new_qty
                item["subtotal"] = item["qty"] * item["price"]
                self._render_cart()
                return

        self._cart.append({
            "product_id": p.id,
            "name": p.name,
            "qty": qty,
            "price": p.price_sell,
            "price_import": p.price_import,
            "warranty_months": p.warranty_months,
            "subtotal": qty * p.price_sell
        })
        self._render_cart()

    def _render_cart(self):
        self.tbl_cart.setRowCount(len(self._cart))
        for i, item in enumerate(self._cart):
            self.tbl_cart.setItem(i, 0, QTableWidgetItem(item["name"]))
            self.tbl_cart.setItem(i, 1, QTableWidgetItem(str(item["qty"])))
            self.tbl_cart.setItem(i, 2, QTableWidgetItem(format_currency(item["price"])))
            self.tbl_cart.setItem(i, 3, QTableWidgetItem(format_currency(item["subtotal"])))

            # Nút xóa - ĐÃ SỬA
            btn_del = QPushButton()
            btn_del.setIcon(_make_trash_icon(12))
            btn_del.setIconSize(QSize(12, 12))
            btn_del.setFixedSize(26, 22)
            btn_del.setToolTip("Xóa khỏi đơn")
            btn_del.setStyleSheet("""
                QPushButton {
                    background-color: #FADBD8;
                    border: 1px solid #F1948A;
                    border-radius: 4px;
                }
                QPushButton:hover {
                    background-color: #F1948A;
                }
            """)
            btn_del.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_del.clicked.connect(lambda checked=False, row=i: self._remove_from_cart(row))

            cell_w = QWidget()
            cell_lay = QHBoxLayout(cell_w)
            cell_lay.setContentsMargins(0, 0, 0, 0)
            cell_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
            cell_lay.addWidget(btn_del)
            self.tbl_cart.setCellWidget(i, 4, cell_w)

        self._update_total()

    def _remove_from_cart(self, row: int):
        if 0 <= row < len(self._cart):
            self._cart.pop(row)
            self._render_cart()

    def _on_holiday_selected(self, text: str):
        pct = self._holiday_pct_map.get(text)
        if pct is not None:
            self.spin_discount.setValue(pct)

    def _update_total(self):
        total = sum(i["subtotal"] for i in self._cart)
        pct = self.spin_discount.value()
        discount_amt = round(total * pct / 100)
        final = max(0, total - discount_amt)
        if hasattr(self, "lbl_discount_info"):
            self.lbl_discount_info.setText(
                f"Tiết kiệm: {format_currency(discount_amt)}" if discount_amt else "Tiết kiệm: 0 đ"
            )
        self.lbl_total.setText(
            f"Tổng hàng: {format_currency(total)}   "
            f"Giảm {pct:.1f}%: -{format_currency(discount_amt)}   |  "
            f"Thanh toán: {format_currency(final)}"
        )

    def _populate(self, order: Order):
        if order.customer_id:
            c = customer_module.get_by_id(order.customer_id)
            if c:
                self.txt_phone_search.setText(c.phone)
                self._set_customer(c)
        self.txt_note.setText(order.note or "")
        self.spin_discount.setValue(order.discount if order.discount <= 100 else 0)
        full_order = order_service.get_order_detail(order.id)
        if full_order:
            for item in full_order.items:
                self._cart.append({
                    "product_id": item.product_id,
                    "name": item.product_name,
                    "qty": item.quantity,
                    "price": item.price_sell,
                    "price_import": item.price_import,
                    "warranty_months": item.warranty_months,
                    "subtotal": item.subtotal
                })
            self._render_cart()

    def _save(self, and_pay: bool = False):
        if not self._cart:
            QMessageBox.warning(self, "Lỗi", "Chưa có sản phẩm nào trong đơn hàng.")
            return
        customer_id = self._selected_customer.id if self._selected_customer else None
        self.order_data = {
            "customer_id": customer_id,
            "items": [
                {
                    "product_id": i["product_id"],
                    "quantity": i["qty"],
                    "price_sell": i["price"],
                    "price_import": i["price_import"]
                }
                for i in self._cart
            ],
            "discount": round(sum(i["subtotal"] for i in self._cart) * self.spin_discount.value() / 100),
            "discount_pct": self.spin_discount.value(),
            "note": self.txt_note.text().strip(),
            "and_pay": and_pay,
        }
        self.accept()

"""
Thay thế class InvoiceDialog trong modules/sales.py
=======================================================
GIẢI PHÁP WINDOWS: Dùng reportlab thay weasyprint
  - weasyprint cần GTK/Pango — không cài được dễ trên Windows
  - reportlab: pip install reportlab — hoạt động ngay, không cần thư viện ngoài
  - Font: tự động tìm font hỗ trợ tiếng Việt (Windows + Linux)

CÀI ĐẶT:
    pip install reportlab

TÍCH HỢP:
    1. Xóa class InvoiceDialog cũ trong modules/sales.py
    2. Paste class này vào thay thế
"""

import os
import sys

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QPushButton,
    QTextBrowser, QFileDialog, QMessageBox
)
from PyQt6.QtPrintSupport import QPrinter, QPrintDialog
from utils.helpers import format_currency, format_datetime


# ---------------------------------------------------------------------------
# Tìm font hỗ trợ tiếng Việt — tự động theo OS
# ---------------------------------------------------------------------------
def _find_fonts() -> tuple[str, str]:
    """Trả về (regular_path, bold_path) của font hỗ trợ Unicode/tiếng Việt."""
    candidates = []

    if sys.platform.startswith("win"):
        win_root = os.environ.get("WINDIR", "C:\\Windows")
        font_dir = os.path.join(win_root, "Fonts")
        candidates = [
            # Arial — có sẵn mọi Windows, hỗ trợ đầy đủ tiếng Việt
            (os.path.join(font_dir, "arial.ttf"),    os.path.join(font_dir, "arialbd.ttf")),
            # Tahoma
            (os.path.join(font_dir, "tahoma.ttf"),   os.path.join(font_dir, "tahomabd.ttf")),
            # Calibri
            (os.path.join(font_dir, "calibri.ttf"),  os.path.join(font_dir, "calibrib.ttf")),
            # Times New Roman
            (os.path.join(font_dir, "times.ttf"),    os.path.join(font_dir, "timesbd.ttf")),
        ]
    else:
        candidates = [
            ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
             "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
            ("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
             "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
            ("/usr/share/fonts/truetype/freefont/FreeSans.ttf",
             "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf"),
        ]

    for reg, bold in candidates:
        if os.path.exists(reg) and os.path.exists(bold):
            return reg, bold

    raise FileNotFoundError(
        "Không tìm thấy font TTF hỗ trợ tiếng Việt.\n"
        "Windows: đảm bảo Arial có trong C:\\Windows\\Fonts\n"
        "Linux: sudo apt install fonts-dejavu"
    )


class InvoiceDialog(QDialog):
    """Dialog hiển thị và in hóa đơn sau thanh toán."""

    def __init__(self, invoice: dict, items: list, parent=None):
        super().__init__(parent)
        self.invoice = invoice
        self.items   = items
        self.setWindowTitle(f"Hóa Đơn — {invoice.get('invoice_code', '')}")
        self.setMinimumSize(600, 500)
        self.resize(820, 700)
        self._build_ui()

    # -----------------------------------------------------------------------
    # UI
    # -----------------------------------------------------------------------
    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(8)
        layout.setContentsMargins(12, 12, 12, 12)

        self.browser = QTextBrowser()
        self.browser.setHtml(self._build_preview_html())
        layout.addWidget(self.browser)

        btn_bar = QHBoxLayout()
        btn_bar.setSpacing(8)

        btn_export = QPushButton("📄  Xuất PDF")
        btn_export.setMinimumHeight(36)
        btn_export.setStyleSheet(
            "QPushButton{background:#2980B9;color:white;font-weight:bold;"
            "padding:0 18px;border-radius:5px;border:none;font-size:13px;}"
            "QPushButton:hover{background:#3498DB;}"
        )
        btn_export.clicked.connect(self._export_pdf)

        btn_print = QPushButton("🖨️  In máy in")
        btn_print.setMinimumHeight(36)
        btn_print.setStyleSheet(
            "QPushButton{background:#27AE60;color:white;font-weight:bold;"
            "padding:0 18px;border-radius:5px;border:none;font-size:13px;}"
            "QPushButton:hover{background:#2ECC71;}"
        )
        btn_print.clicked.connect(self._print)

        btn_close = QPushButton("Đóng")
        btn_close.setMinimumHeight(36)
        btn_close.setStyleSheet(
            "QPushButton{padding:0 18px;border:1px solid #BDC3C7;"
            "border-radius:5px;font-size:13px;}"
            "QPushButton:hover{background:#ECF0F1;}"
        )
        btn_close.clicked.connect(self.accept)

        btn_bar.addStretch()
        btn_bar.addWidget(btn_export)
        btn_bar.addWidget(btn_print)
        btn_bar.addWidget(btn_close)
        layout.addLayout(btn_bar)

    # -----------------------------------------------------------------------
    # Xuất PDF bằng reportlab — hoạt động trên Windows không cần GTK
    # -----------------------------------------------------------------------
    def _export_pdf(self):
        inv_code     = self.invoice.get("invoice_code", "export")
        default_name = f"HoaDon_{inv_code}.pdf"

        path, _ = QFileDialog.getSaveFileName(
            self, "Lưu hóa đơn PDF", default_name, "PDF Files (*.pdf)"
        )
        if not path:
            return
        if not path.lower().endswith(".pdf"):
            path += ".pdf"

        try:
            from reportlab.pdfbase import pdfmetrics
            from reportlab.pdfbase.ttfonts import TTFont
        except ImportError:
            QMessageBox.critical(
                self, "Thiếu thư viện",
                "Vui lòng cài đặt:\n  pip install reportlab"
            )
            return

        try:
            font_reg, font_bold = _find_fonts()
        except FileNotFoundError as e:
            QMessageBox.critical(self, "Thiếu font", str(e))
            return

        try:
            self._render_pdf_reportlab(path, font_reg, font_bold)
            print(f"[InvoiceDialog] PDF đã lưu: {path}")

            msg = QMessageBox(self)
            msg.setWindowTitle("Xuất PDF thành công")
            msg.setText(f"Đã lưu hóa đơn tại:\n{path}")
            msg.setIcon(QMessageBox.Icon.Information)
            btn_view  = msg.addButton("📂  Xem file", QMessageBox.ButtonRole.AcceptRole)
            btn_close = msg.addButton("Đóng",         QMessageBox.ButtonRole.RejectRole)
            msg.setDefaultButton(btn_view)
            msg.exec()

            if msg.clickedButton() == btn_view:
                self._open_file(path)

        except Exception as e:
            QMessageBox.critical(self, "Lỗi", f"Không xuất được PDF:\n{str(e)}")

    # -----------------------------------------------------------------------
    # Mở file bằng ứng dụng mặc định của hệ thống
    # -----------------------------------------------------------------------
    def _open_file(self, path: str):
        try:
            if sys.platform.startswith("win"):
                os.startfile(path)
            elif sys.platform == "darwin":
                import subprocess
                subprocess.Popen(["open", path])
            else:
                import subprocess
                subprocess.Popen(["xdg-open", path])
        except Exception as e:
            QMessageBox.warning(
                self, "Không mở được file",
                f"Hãy mở thủ công tại:\n{path}\n\nLỗi: {e}"
            )

    # -----------------------------------------------------------------------
    # Render PDF bằng reportlab Platypus
    # -----------------------------------------------------------------------
    def _render_pdf_reportlab(self, path: str, font_reg: str, font_bold: str):
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.platypus import (
            SimpleDocTemplate, Table, TableStyle,
            Paragraph, Spacer, HRFlowable
        )
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.lib import colors
        from reportlab.lib.units import mm
        from reportlab.lib.pagesizes import A4

        # Đăng ký font (tránh re-register nếu gọi nhiều lần)
        if "InvVF" not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont("InvVF",      font_reg))
            pdfmetrics.registerFont(TTFont("InvVF-Bold", font_bold))
            pdfmetrics.registerFontFamily("InvVF", normal="InvVF", bold="InvVF-Bold")

        inv    = self.invoice
        cname  = inv.get("customer_name")    or "Khách lẻ"
        cphone = inv.get("customer_phone")   or "--"
        caddr  = inv.get("customer_address") or "--"
        method = inv.get("payment_method",   "Tiền mặt")
        change = inv.get("paid_amount", 0) - inv.get("final_amount", 0)

        # --- Styles ---
        def st(name, font="InvVF", size=11, leading=16, align=0, color=colors.black, bold=False):
            fn = "InvVF-Bold" if bold else font
            return ParagraphStyle(name, fontName=fn, fontSize=size,
                                  leading=leading, alignment=align, textColor=color)

        s_normal = st("n")
        s_bold   = st("b", bold=True)
        s_title  = st("ti", size=16, leading=22, align=1,
                      color=colors.HexColor("#2980B9"), bold=True)
        s_h3     = st("h3", size=13, leading=20, align=1, bold=True)
        s_small  = st("sm", size=9,  leading=13, align=1,
                      color=colors.HexColor("#666666"))
        s_footer = st("ft", size=10, leading=14, align=1,
                      color=colors.HexColor("#888888"))
        s_red    = st("rd", size=13, leading=18, bold=True,
                      color=colors.HexColor("#E74C3C"))
        s_red_n  = st("rdn", size=11, leading=16,
                      color=colors.HexColor("#E74C3C"))
        s_green  = st("gn", size=11, leading=16, bold=True,
                      color=colors.HexColor("#27AE60"))

        GREY_BG  = colors.HexColor("#ECF0F1")
        GREY_LINE= colors.HexColor("#CCCCCC")
        W        = A4[0] - 28*mm   # usable width

        doc = SimpleDocTemplate(
            path, pagesize=A4,
            leftMargin=14*mm, rightMargin=14*mm,
            topMargin=18*mm,  bottomMargin=18*mm,
        )

        story = []

        # --- Header ---
        story.append(Paragraph("ĐẠI LÝ KINH DOANH ĐỒ GIA DỤNG", s_title))
        story.append(Spacer(1, 2*mm))
        story.append(Paragraph(
            "Địa chỉ: 123ABC, Thái Thụy, Thái Bình  |  ĐT: 0901 234 567", s_small))
        story.append(HRFlowable(width="100%", thickness=1,
                                color=GREY_LINE, spaceAfter=3*mm))
        story.append(Paragraph("HÓA ĐƠN BÁN HÀNG", s_h3))
        story.append(Spacer(1, 4*mm))

        # --- Thông tin đơn / khách ---
        info_data = [
            [Paragraph(f"<b>Mã HD:</b> {inv.get('invoice_code','')}", s_bold),
             Paragraph(f"<b>Ngày:</b> {format_datetime(inv.get('created_at',''))}", s_bold)],
            [Paragraph(f"<b>Khách hàng:</b> {cname}", s_bold),
             Paragraph(f"<b>SĐT:</b> {cphone}", s_bold)],
            [Paragraph(f"<b>Địa chỉ:</b> {caddr}", s_normal), ""],
        ]
        info_tbl = Table(info_data, colWidths=[W * 0.55, W * 0.45])
        info_tbl.setStyle(TableStyle([
            ("VALIGN",         (0, 0), (-1, -1), "TOP"),
            ("BOTTOMPADDING",  (0, 0), (-1, -1), 4),
            ("TOPPADDING",     (0, 0), (-1, -1), 2),
        ]))
        story.append(info_tbl)
        story.append(Spacer(1, 4*mm))

        # --- Bảng sản phẩm ---
        col_w = [W*0.06, W*0.38, W*0.06, W*0.175, W*0.175, W*0.14]
        hdr = [
            Paragraph("<b>STT</b>",          s_bold),
            Paragraph("<b>Tên sản phẩm</b>", s_bold),
            Paragraph("<b>SL</b>",            s_bold),
            Paragraph("<b>Đơn giá</b>",       s_bold),
            Paragraph("<b>Thành tiền</b>",    s_bold),
            Paragraph("<b>Bảo hành</b>",      s_bold),
        ]
        rows = [hdr]
        for i, item in enumerate(self.items, 1):
            wm = item.get("warranty_months") or 0
            warranty_str = f"{wm} tháng" if wm else "Không BH"
            rows.append([
                Paragraph(str(i), s_normal),
                Paragraph(
                    f"[{item.get('product_code','')}] {item.get('product_name','')}",
                    s_normal),
                Paragraph(str(item.get("quantity", "")), s_normal),
                Paragraph(format_currency(item.get("price_sell", 0)), s_normal),
                Paragraph(format_currency(item.get("subtotal",   0)), s_normal),
                Paragraph(warranty_str, s_normal),
            ])

        item_tbl = Table(rows, colWidths=col_w, repeatRows=1)
        item_tbl.setStyle(TableStyle([
            ("BACKGROUND",     (0, 0), (-1,  0), GREY_BG),
            ("GRID",           (0, 0), (-1, -1), 0.5, GREY_LINE),
            ("VALIGN",         (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN",          (0, 0), ( 0, -1), "CENTER"),   # STT
            ("ALIGN",          (2, 0), ( 2, -1), "CENTER"),   # SL
            ("ALIGN",          (3, 0), ( 4, -1), "RIGHT"),    # Giá
            ("ALIGN",          (5, 0), ( 5, -1), "CENTER"),   # Bảo hành
            ("TOPPADDING",     (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING",  (0, 0), (-1, -1), 5),
            ("LEFTPADDING",    (0, 0), (-1, -1), 5),
            ("RIGHTPADDING",   (0, 0), (-1, -1), 5),
        ]))
        story.append(item_tbl)
        story.append(Spacer(1, 5*mm))

        # --- Tổng kết ---
        pct = inv.get("discount_pct", 0)
        summary_rows = [
            [Paragraph("Tổng tiền hàng:",          s_bold),
             Paragraph(format_currency(inv.get("total_amount", 0)), s_normal)],
            [Paragraph(f"Giảm giá ({pct:.1f}%):",  s_bold),
             Paragraph(f"- {format_currency(inv.get('discount', 0))}", s_red_n)],
            [Paragraph("Thành tiền:",               s_red),
             Paragraph(format_currency(inv.get("final_amount", 0)), s_red)],
            [Paragraph("Phương thức:",              s_bold),
             Paragraph(method, s_normal)],
            [Paragraph("Tiền khách đưa:",           s_bold),
             Paragraph(format_currency(inv.get("paid_amount", 0)), s_normal)],
            [Paragraph("Tiền thừa:",                s_green),
             Paragraph(format_currency(change), s_green)],
        ]
        sum_tbl = Table(summary_rows, colWidths=[W * 0.45, W * 0.35])
        sum_tbl.setStyle(TableStyle([
            ("ALIGN",         (1, 0), (1, -1), "RIGHT"),
            ("TOPPADDING",    (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("LINEBELOW",     (0, 1), (-1, 1),  0.5, GREY_LINE),  # dưới dòng giảm giá
        ]))
        # Căn phải toàn bộ block tổng kết
        wrapper = Table(
            [[None, sum_tbl]],
            colWidths=[W * 0.20, W * 0.80]
        )
        wrapper.setStyle(TableStyle([("VALIGN", (0,0), (-1,-1), "TOP")]))
        story.append(wrapper)

        # --- Footer ---
        story.append(HRFlowable(width="100%", thickness=1,
                                color=GREY_LINE, spaceBefore=6*mm, spaceAfter=3*mm))
        story.append(Paragraph(
            "Cảm ơn quý khách! Hàng đã mua không đổi trả. "
            "Bảo hành theo phiếu kèm theo.", s_footer))

        doc.build(story)

    # -----------------------------------------------------------------------
    # In máy in (giữ nguyên)
    # -----------------------------------------------------------------------
    def _print(self):
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        dlg = QPrintDialog(printer, self)
        if dlg.exec() == QPrintDialog.DialogCode.Accepted:
            self.browser.print(printer)

    # -----------------------------------------------------------------------
    # HTML preview trong QTextBrowser (không dùng cho PDF)
    # -----------------------------------------------------------------------
    def _build_preview_html(self) -> str:
        inv    = self.invoice
        cname  = inv.get("customer_name")    or "Khách lẻ"
        cphone = inv.get("customer_phone")   or "--"
        caddr  = inv.get("customer_address") or "--"
        method = inv.get("payment_method",   "Tiền mặt")
        change = inv.get("paid_amount", 0) - inv.get("final_amount", 0)

        rows_html = ""
        for i, item in enumerate(self.items, 1):
            wm = item.get("warranty_months") or 0
            warranty_str = f"{wm} tháng" if wm else "Không BH"
            rows_html += (
                f"<tr>"
                f"<td style='text-align:center;padding:5px 4px;'>{i}</td>"
                f"<td style='padding:5px 4px;'>[{item.get('product_code','')}] "
                f"{item.get('product_name','')}</td>"
                f"<td style='text-align:center;padding:5px 4px;'>{item.get('quantity','')}</td>"
                f"<td style='text-align:right;padding:5px 6px;'>"
                f"{format_currency(item.get('price_sell', 0))}</td>"
                f"<td style='text-align:right;padding:5px 6px;'>"
                f"{format_currency(item.get('subtotal', 0))}</td>"
                f"<td style='text-align:center;padding:5px 6px;'>{warranty_str}</td>"
                f"</tr>"
            )
        pct = inv.get("discount_pct", 0)

        return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"/></head>
<body style="font-family:Arial,sans-serif;font-size:13px;padding:10px;">
  <h2 style="text-align:center;color:#2980B9;margin-bottom:4px;">ĐẠI LÝ KINH DOANH ĐỒ GIA DỤNG</h2>
  <p style="text-align:center;color:#666;font-size:12px;margin-top:0;">
    Địa chỉ: 123ABC, Thái Thụy, Thái Bình &nbsp;|&nbsp; ĐT: 0901 234 567</p>
  <hr style="border:1px solid #ccc;"/>
  <h3 style="text-align:center;margin:8px 0;">HÓA ĐƠN BÁN HÀNG</h3>
  <table width="100%" style="border:none;margin-bottom:6px;">
    <tr>
      <td style="border:none;"><b>Mã HD:</b> {inv.get('invoice_code','')}</td>
      <td style="text-align:right;border:none;"><b>Ngày:</b> {format_datetime(inv.get('created_at',''))}</td>
    </tr>
  </table>
  <table width="100%" style="border:none;margin-bottom:12px;">
    <tr>
      <td style="width:60%;border:none;"><b>Khách hàng:</b> {cname}</td>
      <td style="border:none;"><b>SĐT:</b> {cphone}</td>
    </tr>
    <tr><td colspan="2" style="border:none;"><b>Địa chỉ:</b> {caddr}</td></tr>
  </table>
  <table width="100%" border="1" cellspacing="0" cellpadding="0"
         style="border-collapse:collapse;margin-bottom:14px;">
    <thead>
      <tr style="background:#ECF0F1;">
        <th style="width:5%;padding:5px;text-align:center;">STT</th>
        <th style="padding:5px;">Tên sản phẩm</th>
        <th style="width:7%;padding:5px;text-align:center;">SL</th>
        <th style="width:16%;padding:5px;text-align:right;">Đơn giá</th>
        <th style="width:16%;padding:5px;text-align:right;">Thành tiền</th>
        <th style="width:12%;padding:5px;text-align:center;">Bảo hành</th>
      </tr>
    </thead>
    <tbody>{rows_html}</tbody>
  </table>
  <table width="54%" style="margin-left:auto;border:none;font-size:13px;">
    <tr><td style="border:none;"><b>Tổng tiền hàng:</b></td>
        <td style="text-align:right;border:none;">{format_currency(inv.get('total_amount',0))}</td></tr>
    <tr><td style="border:none;"><b>Giảm giá ({pct:.1f}%):</b></td>
        <td style="text-align:right;color:#E74C3C;border:none;">- {format_currency(inv.get('discount',0))}</td></tr>
    <tr style="font-size:15px;color:#E74C3C;">
        <td style="border:none;"><b>Thành tiền:</b></td>
        <td style="text-align:right;border:none;"><b>{format_currency(inv.get('final_amount',0))}</b></td></tr>
    <tr><td style="border:none;"><b>Phương thức:</b></td>
        <td style="text-align:right;border:none;">{method}</td></tr>
    <tr><td style="border:none;"><b>Tiền khách đưa:</b></td>
        <td style="text-align:right;border:none;">{format_currency(inv.get('paid_amount',0))}</td></tr>
    <tr style="color:#27AE60;">
        <td style="border:none;"><b>Tiền thừa:</b></td>
        <td style="text-align:right;border:none;"><b>{format_currency(change)}</b></td></tr>
  </table>
  <hr style="border:1px solid #ccc;margin-top:16px;"/>
  <p style="text-align:center;color:#888;font-size:11px;">
    Cảm ơn quý khách! Hàng đã mua không đổi trả. Bảo hành theo phiếu kèm theo.</p>
</body></html>"""
# ==================== IMPORT CONFIG ====================
from config import (
    ORDER_STATUS_CONFIRMED,
    ORDER_STATUS_COMPLETED,
    ORDER_STATUS_CANCELLED,
    ORDER_STATUSES,
    ORDER_STATUS_COLORS
)
from database.db_manager import DatabaseManager as _DBM

_db_direct = _DBM()


# ==================== TRA CỨU BẢO HÀNH ====================
class WarrantyLookupDialog(QDialog):
    """Dialog tra cứu bảo hành theo mã đơn hàng, SĐT khách hoặc tên sản phẩm."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("🛡️ Tra cứu bảo hành")
        self.setMinimumSize(860, 520)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(14, 14, 14, 14)

        # ---- Tiêu đề ----
        lbl_title = QLabel("🛡️  TRA CỨU BẢO HÀNH SẢN PHẨM")
        lbl_title.setStyleSheet(
            "font-size: 16px; font-weight: bold; color: #1A5276;"
            "padding: 8px 12px; background: #D6EAF8;"
            "border-radius: 6px; border-left: 4px solid #2E86C1;"
        )
        layout.addWidget(lbl_title)

        # ---- Ô tìm kiếm ----
        search_row = QHBoxLayout()
        self.txt_search = QLineEdit()
        self.txt_search.setPlaceholderText(
            "🔍  Nhập mã đơn hàng (HD...), số điện thoại KH, hoặc tên sản phẩm..."
        )
        self.txt_search.setMinimumHeight(38)
        self.txt_search.setStyleSheet("font-size: 13px; padding: 4px 8px; border-radius: 5px; border: 1px solid #AED6F1;")
        self.txt_search.returnPressed.connect(self._do_search)
        search_row.addWidget(self.txt_search, 1)

        btn_search = QPushButton("🔍  Tra cứu")
        btn_search.setMinimumHeight(38)
        btn_search.setStyleSheet(
            "QPushButton { background-color: #2E86C1; color: white; font-weight: bold;"
            "padding: 0 20px; border-radius: 5px; border: none; font-size: 13px; }"
            "QPushButton:hover { background-color: #3498DB; }"
        )
        btn_search.clicked.connect(self._do_search)
        search_row.addWidget(btn_search)

        btn_clear = QPushButton("Xóa")
        btn_clear.setMinimumHeight(38)
        btn_clear.setMaximumWidth(70)
        btn_clear.setStyleSheet(
            "QPushButton { background-color: #ECF0F1; color: #555; padding: 0 12px;"
            "border-radius: 5px; border: 1px solid #BDC3C7; }"
            "QPushButton:hover { background-color: #D5D8DC; }"
        )
        btn_clear.clicked.connect(self._clear)
        search_row.addWidget(btn_clear)

        layout.addLayout(search_row)

        # ---- Nhãn gợi ý ----
        self.lbl_hint = QLabel("💡  Ví dụ: nhập SĐT '0901234567' để xem tất cả sản phẩm khách đã mua và tình trạng bảo hành")
        self.lbl_hint.setStyleSheet("color: #7F8C8D; font-size: 11px; font-style: italic;")
        layout.addWidget(self.lbl_hint)

        # ---- Bảng kết quả ----
        self.result_table = QTableWidget()
        cols = ["Mã ĐH", "Ngày mua", "Khách hàng", "SĐT",
                "Sản phẩm", "SL", "Bảo hành (tháng)", "Hết hạn bảo hành", "Tình trạng"]
        self.result_table.setColumnCount(len(cols))
        self.result_table.setHorizontalHeaderLabels(cols)
        self.result_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.result_table.setColumnWidth(0, 110)
        self.result_table.setColumnWidth(1, 100)
        self.result_table.setColumnWidth(2, 130)
        self.result_table.setColumnWidth(3, 105)
        self.result_table.setColumnWidth(5, 40)
        self.result_table.setColumnWidth(6, 130)
        self.result_table.setColumnWidth(7, 130)
        self.result_table.setColumnWidth(8, 100)
        self.result_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.result_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.result_table.setAlternatingRowColors(True)
        self.result_table.verticalHeader().setVisible(False)
        layout.addWidget(self.result_table, 1)

        # ---- Tóm tắt + nút đóng ----
        bottom = QHBoxLayout()
        self.lbl_result_count = QLabel("")
        self.lbl_result_count.setStyleSheet("color: #2E86C1; font-weight: bold; font-size: 12px;")
        bottom.addWidget(self.lbl_result_count)
        bottom.addStretch()

        btn_close = QPushButton("Đóng")
        btn_close.setMinimumHeight(34)
        btn_close.setStyleSheet(
            "QPushButton { padding: 0 24px; border: 1px solid #BDC3C7; border-radius: 5px; }"
            "QPushButton:hover { background-color: #ECF0F1; }"
        )
        btn_close.clicked.connect(self.accept)
        bottom.addWidget(btn_close)

        layout.addLayout(bottom)

    def _do_search(self):
        kw = self.txt_search.text().strip()
        if not kw:
            self.lbl_hint.setText("⚠️  Vui lòng nhập mã đơn hàng, SĐT hoặc tên sản phẩm.")
            self.lbl_hint.setStyleSheet("color: #E67E22; font-size: 11px;")
            return

        # Query join đủ bảng: orders, order_items, products, customers, invoices
        rows = _db_direct.fetch_all(
            """
            SELECT
                o.order_code,
                o.created_at       AS order_date,
                c.full_name        AS customer_name,
                c.phone            AS customer_phone,
                p.name             AS product_name,
                oi.quantity,
                p.warranty_months,
                o.created_at       AS purchase_date,
                inv.created_at     AS invoice_date
            FROM orders o
            JOIN order_items oi ON oi.order_id = o.id
            JOIN products p     ON p.id = oi.product_id
            LEFT JOIN customers c   ON c.id = o.customer_id
            LEFT JOIN invoices inv  ON inv.order_id = o.id
            WHERE o.status = 'Completed'
              AND (
                o.order_code LIKE ?
                OR inv.invoice_code LIKE ?
                OR c.phone LIKE ?
                OR c.full_name LIKE ?
                OR p.name LIKE ?
              )
            ORDER BY o.created_at DESC
            LIMIT 200
            """,
            (f"%{kw}%", f"%{kw}%", f"%{kw}%", f"%{kw}%", f"%{kw}%")
        )

        self.result_table.setRowCount(len(rows))
        from datetime import datetime, timedelta

        for i, r in enumerate(rows):
            # Tính ngày hết hạn bảo hành
            purchase_str = r.get("invoice_date") or r.get("purchase_date") or ""
            warranty_months = r.get("warranty_months") or 0
            expiry_str = "—"
            status_text = "—"
            status_color_val = "#555555"

            if purchase_str:
                try:
                    purchase_dt = datetime.strptime(purchase_str[:19], "%Y-%m-%d %H:%M:%S")
                    # Cộng warranty_months tháng
                    month = purchase_dt.month - 1 + warranty_months
                    year = purchase_dt.year + month // 12
                    month = month % 12 + 1
                    try:
                        expiry_dt = purchase_dt.replace(year=year, month=month)
                    except ValueError:
                        import calendar
                        last_day = calendar.monthrange(year, month)[1]
                        expiry_dt = purchase_dt.replace(year=year, month=month, day=last_day)

                    expiry_str = expiry_dt.strftime("%d/%m/%Y")
                    days_left = (expiry_dt - datetime.now()).days

                    if warranty_months == 0:
                        status_text = "Không BH"
                        status_color_val = "#7F8C8D"
                    elif days_left < 0:
                        status_text = f"Hết hạn ({abs(days_left)}n)"
                        status_color_val = "#E74C3C"
                    elif days_left <= 30:
                        status_text = f"Sắp hết ({days_left}n)"
                        status_color_val = "#E67E22"
                    else:
                        status_text = f"Còn {days_left} ngày"
                        status_color_val = "#27AE60"
                except Exception:
                    expiry_str = "Lỗi ngày"

            # Định dạng ngày mua
            purchase_display = ""
            if purchase_str:
                try:
                    purchase_display = datetime.strptime(purchase_str[:19], "%Y-%m-%d %H:%M:%S").strftime("%d/%m/%Y")
                except Exception:
                    purchase_display = purchase_str[:10]

            row_data = [
                r.get("order_code", ""),
                purchase_display,
                r.get("customer_name") or "Khách lẻ",
                r.get("customer_phone") or "—",
                r.get("product_name", ""),
                str(r.get("quantity", 1)),
                f"{warranty_months} tháng" if warranty_months else "Không BH",
                expiry_str,
                status_text,
            ]

            for j, val in enumerate(row_data):
                cell = QTableWidgetItem(str(val))
                cell.setTextAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
                if j == 8:  # Cột tình trạng
                    cell.setForeground(QColor(status_color_val))
                    font = QFont()
                    font.setBold(True)
                    cell.setFont(font)
                self.result_table.setItem(i, j, cell)

        count = len(rows)
        if count == 0:
            self.lbl_result_count.setText("❌  Không tìm thấy kết quả phù hợp.")
            self.lbl_result_count.setStyleSheet("color: #E74C3C; font-weight: bold; font-size: 12px;")
        else:
            self.lbl_result_count.setText(f"✅  Tìm thấy {count} dòng sản phẩm.")
            self.lbl_result_count.setStyleSheet("color: #27AE60; font-weight: bold; font-size: 12px;")
        self.lbl_hint.setText("💡  Màu xanh = còn BH  |  Cam = sắp hết  |  Đỏ = hết hạn  |  Xám = không bảo hành")
        self.lbl_hint.setStyleSheet("color: #7F8C8D; font-size: 11px; font-style: italic;")

    def _clear(self):
        self.txt_search.clear()
        self.result_table.setRowCount(0)
        self.lbl_result_count.setText("")
        self.lbl_hint.setText("💡  Ví dụ: nhập SĐT '0901234567' để xem tất cả sản phẩm khách đã mua và tình trạng bảo hành")
        self.lbl_hint.setStyleSheet("color: #7F8C8D; font-size: 11px; font-style: italic;")


class SalesWidget(QWidget):

    COLS = ["Mã ĐH", "Khách hàng", "SĐT", "Tổng tiền", "Trạng thái", "Ngày tạo"]

    def __init__(self, parent=None):
        super().__init__(parent)
        self._orders = []
        self.on_data_changed = None
        self._build_ui()
        self.load_data()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(6)

        # Hàng 1: Tìm kiếm + Lọc
        search_row = QHBoxLayout()
        search_row.setSpacing(8)

        self.txt_search = QLineEdit()
        self.txt_search.setPlaceholderText("🔍 Tìm mã đơn, tên KH, SĐT...")
        self.txt_search.setMinimumHeight(36)
        self.txt_search.textChanged.connect(self.load_data)
        search_row.addWidget(self.txt_search, 1)

        lbl_filter = QLabel("Lọc:")
        lbl_filter.setStyleSheet("color: #4A5568; font-size: 12px;")
        search_row.addWidget(lbl_filter)

        self.cmb_filter = QComboBox()
        self.cmb_filter.addItems(["Tất cả", "Chờ thanh toán", "Hoàn thành", "Đã hủy"])
        self.cmb_filter.setMinimumHeight(36)
        self.cmb_filter.setMinimumWidth(160)
        self.cmb_filter.currentIndexChanged.connect(self.load_data)
        search_row.addWidget(self.cmb_filter)

        layout.addLayout(search_row)

        # Hàng 2: Nút hành động
        action_row = QHBoxLayout()
        action_row.setSpacing(6)

        btn_new = QPushButton("➕  Tạo đơn hàng")
        btn_new.setMinimumHeight(34)
        btn_new.setStyleSheet("background-color: #27AE60; color: white; font-weight: bold; padding: 0 16px; border-radius: 5px; border: none; font-size: 12px;")
        btn_new.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_new.clicked.connect(self._create_order)
        action_row.addWidget(btn_new)

        self.btn_confirm_pay = QPushButton("✅  Xác nhận & Thanh toán")
        self.btn_confirm_pay.setMinimumHeight(34)
        self.btn_confirm_pay.setStyleSheet("background-color: #E67E22; color: white; font-weight: bold; padding: 0 16px; border-radius: 5px; border: none; font-size: 12px;")
        self.btn_confirm_pay.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_confirm_pay.clicked.connect(self._confirm_and_pay)
        action_row.addWidget(self.btn_confirm_pay)

        self.btn_edit = QPushButton("✏️  Sửa đơn")
        self.btn_edit.setMinimumHeight(34)
        self.btn_edit.setStyleSheet("background-color: #2980B9; color: white; font-weight: bold; padding: 0 16px; border-radius: 5px; border: none; font-size: 12px;")
        self.btn_edit.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_edit.clicked.connect(self._edit_order)
        action_row.addWidget(self.btn_edit)

        self.btn_cancel = QPushButton("🚫  Hủy đơn")
        self.btn_cancel.setMinimumHeight(34)
        self.btn_cancel.setStyleSheet("background-color: #E74C3C; color: white; font-weight: bold; padding: 0 16px; border-radius: 5px; border: none; font-size: 12px;")
        self.btn_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_cancel.clicked.connect(self._cancel_order)
        action_row.addWidget(self.btn_cancel)

        # Đường kẻ phân cách
        sep_v = QFrame()
        sep_v.setFrameShape(QFrame.Shape.VLine)
        sep_v.setStyleSheet("color: #BDC3C7; margin: 4px 2px;")
        action_row.addWidget(sep_v)

        self.btn_warranty = QPushButton("🛡️  Tra cứu bảo hành")
        self.btn_warranty.setMinimumHeight(34)
        self.btn_warranty.setStyleSheet(
            "QPushButton { background-color: #1A5276; color: white; font-weight: bold;"
            "padding: 0 16px; border-radius: 5px; border: none; font-size: 12px; }"
            "QPushButton:hover { background-color: #2E86C1; }"
            "QPushButton:pressed { background-color: #154360; }"
        )
        self.btn_warranty.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_warranty.setToolTip("Tra cứu tình trạng bảo hành theo mã đơn, SĐT hoặc tên SP (F6)")
        self.btn_warranty.clicked.connect(self._open_warranty_lookup)
        action_row.addWidget(self.btn_warranty)

        action_row.addStretch()

        # Phím tắt
        QShortcut(QKeySequence("F2"), self).activated.connect(self._create_order)
        QShortcut(QKeySequence("F9"), self).activated.connect(self._confirm_and_pay)
        QShortcut(QKeySequence("F4"), self).activated.connect(self._edit_order)
        QShortcut(QKeySequence("F6"), self).activated.connect(self._open_warranty_lookup)

        self.lbl_summary = QLabel()
        self.lbl_summary.setStyleSheet("font-weight: bold; color: #27AE60; font-size: 12px;")
        action_row.addWidget(self.lbl_summary)

        layout.addLayout(action_row)

        # Đường kẻ + Bảng
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("color: #E2E8F0;")
        layout.addWidget(sep)

        self.table = QTableWidget()
        self.table.setColumnCount(len(self.COLS))
        self.table.setHorizontalHeaderLabels(self.COLS)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(1, 160)
        self.table.setColumnWidth(2, 110)
        self.table.setColumnWidth(3, 110)
        self.table.setColumnWidth(4, 100)
        self.table.setColumnWidth(5, 110)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.setToolTip("Nhấn đúp:\n• Đơn Chờ thanh toán → Sửa đơn\n• Đơn Hoàn thành → Xem hóa đơn")
        self.table.cellDoubleClicked.connect(self._on_table_double_click)
        layout.addWidget(self.table, 1)

    # ====================== NHẤN ĐÚP ======================
    def _on_table_double_click(self, row: int, _col: int):
        if row < 0 or row >= len(self._orders):
            return
        o = self._orders[row]

        if o.status == ORDER_STATUS_COMPLETED:
            self._show_invoice(o.id)
        elif o.status == ORDER_STATUS_CONFIRMED:
            self._edit_order_by_id(o.id)
        else:
            QMessageBox.information(self, "Thông báo", 
                                  f"Không thể sửa đơn hàng ở trạng thái: {ORDER_STATUSES.get(o.status, o.status)}")

    # ====================== SỬA ĐƠN (ĐÃ SỬA) ======================
    def _edit_order_by_id(self, order_id: int):
        try:
            full_order = order_service.get_order_detail(order_id)
            if not full_order:
                QMessageBox.warning(self, "Lỗi", "Không tìm thấy chi tiết đơn hàng.")
                return

            # === KIỂM TRA CHÍNH XÁC ===
            if full_order.status != ORDER_STATUS_CONFIRMED:
                QMessageBox.warning(self, "Không cho phép", 
                                  f"Chỉ có thể sửa đơn hàng ở trạng thái 'Chờ thanh toán'.\n"
                                  f"Hiện tại: {ORDER_STATUSES.get(full_order.status, full_order.status)}")
                return

            dlg = OrderFormDialog(full_order, parent=self)
            if dlg.exec() == QDialog.DialogCode.Accepted:
                data = dlg.order_data
                order_service.update_order(
                    order_id,
                    data["customer_id"],
                    data["items"],
                    data["discount"],
                    data["note"]
                )
                self.load_data()
                QMessageBox.information(self, "Thành công", "Đã cập nhật đơn hàng thành công.")
                if callable(self.on_data_changed):
                    self.on_data_changed()
        except Exception as e:
            QMessageBox.critical(self, "Lỗi", f"Không thể sửa đơn hàng:\n{str(e)}")

    def _edit_order(self):
        o = self._selected_order()
        if not o:
            QMessageBox.warning(self, "Thông báo", "Vui lòng chọn đơn hàng cần sửa.")
            return
        if o.status == ORDER_STATUS_COMPLETED:
            QMessageBox.warning(self, "Không cho phép", "Không thể sửa đơn hàng đã hoàn thành.")
            return
        self._edit_order_by_id(o.id)

    # ====================== LOAD DATA ======================
    def load_data(self):
        kw = self.txt_search.text().strip()
        filter_status = self.cmb_filter.currentText()

        _status_map = {
            "Chờ thanh toán": [ORDER_STATUS_CONFIRMED],
            "Hoàn thành":     [ORDER_STATUS_COMPLETED],
            "Đã hủy":         [ORDER_STATUS_CANCELLED],
        }

        if kw:
            orders = order_service.search(kw)
            if filter_status != "Tất cả" and filter_status in _status_map:
                allowed = _status_map[filter_status]
                orders = [o for o in orders if o.status in allowed]
        elif filter_status != "Tất cả" and filter_status in _status_map:
            allowed = _status_map[filter_status]
            all_orders = []
            for s in allowed:
                all_orders.extend(order_service.get_all(status=s))
            orders = sorted(all_orders, key=lambda o: o.created_at or "", reverse=True)
        else:
            orders = order_service.get_all()

        self.table.setRowCount(len(orders))
        for i, o in enumerate(orders):
            row_data = [
                o.order_code, 
                o.customer_name or "Khách lẻ",
                o.customer_phone or "--",
                format_currency(o.final_amount),
                ORDER_STATUSES.get(o.status, o.status),
                format_datetime(o.created_at)
            ]
            for j, val in enumerate(row_data):
                cell = QTableWidgetItem(str(val))
                if j == 4:  # Cột trạng thái
                    cell.setForeground(QColor(ORDER_STATUS_COLORS.get(o.status, "#000000")))
                self.table.setItem(i, j, cell)

        self._orders = orders
        total = sum(o.final_amount for o in orders if o.status == ORDER_STATUS_COMPLETED)
        suffix = " (đã lọc)" if kw or filter_status != "Tất cả" else ""
        self.lbl_summary.setText(f"Doanh thu{suffix}: {format_currency(total)}")

    def _selected_order(self) -> Order | None:
        row = self.table.currentRow()
        if row < 0 or row >= len(self._orders):
            return None
        return self._orders[row]

    def _create_order(self):
        dlg = OrderFormDialog(parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            user = auth.get_current_user()
            data = dlg.order_data
            
            order_id = order_service.create_order(
            customer_id=data["customer_id"],
            items=data["items"],
            discount=data["discount"],
            note=data["note"],
            user_id=user.id if user else 1,
            )
            
            self.load_data()
            if data.get("and_pay"):
                self._confirm_and_pay_by_id(order_id)
            else:
                QMessageBox.information(self, "Thành công", "Đã tạo đơn hàng thành công.")
                
            if callable(self.on_data_changed):
                self.on_data_changed()
        except Exception as e:
            QMessageBox.critical(self, "Lỗi", str(e))

    def _confirm_and_pay(self):
        o = self._selected_order()
        if not o:
            QMessageBox.warning(self, "Thông báo", "Vui lòng chọn đơn hàng.")
            return
        self._confirm_and_pay_by_id(o.id)

    def _confirm_and_pay_by_id(self, order_id: int):
        try:
            order = order_service.get_order_detail(order_id)
            if not order:
                QMessageBox.warning(self, "Lỗi", "Không tìm thấy đơn hàng.")
                return

            user = auth.get_current_user()

            # ========== LOGIC MỚI: Chỉ chấp nhận Confirmed ==========
            if order.status == ORDER_STATUS_COMPLETED:
                QMessageBox.warning(self, "Thông báo", 
                                  "Đơn hàng này đã hoàn thành thanh toán.")
                return

            if order.status != ORDER_STATUS_CONFIRMED:
                QMessageBox.warning(self, "Không thể thanh toán",
                f"Đơn hàng ở trạng thái '{ORDER_STATUSES.get(order.status, order.status)}', "
                f"không thể thanh toán.")
                return

            # Mở dialog thanh toán
            dlg = PaymentDialog(order, parent=self)
            if dlg.exec() != QDialog.DialogCode.Accepted:
                self.load_data()
                return

            # Thực hiện thanh toán
            change, invoice_code = order_service.complete_payment(
                order_id, 
                dlg.paid_amount,
                dlg.payment_method  # ← THÊM DÒNG NÀY
            )
            
            self.load_data()
            if callable(self.on_data_changed):
                self.on_data_changed()

            # Hỏi in hóa đơn
            reply = QMessageBox.question(
                self, "Thanh toán thành công",
                f"Tiền thừa trả khách: {format_currency(change)}\n"
                f"Mã hóa đơn: {invoice_code}\n\nXem và in hóa đơn?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.Yes:
                self._show_invoice(order_id)

        except Exception as e:
            QMessageBox.critical(self, "Lỗi", f"Không thể thanh toán đơn hàng:\n{str(e)}")

    def _cancel_order(self):
        o = self._selected_order()
        if not o:
            return
        reply = QMessageBox.question(
            self, "Xác nhận hủy", f"Hủy đơn hàng '{o.order_code}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            try:
                user = auth.get_current_user()
                order_service.cancel_order(o.id, user.id if user else 1)
                self.load_data()
                if callable(self.on_data_changed):
                    self.on_data_changed()
            except Exception as e:
                QMessageBox.critical(self, "Lỗi", str(e))

    def _show_invoice(self, order_id: int | None):
        if not order_id:
            QMessageBox.warning(self, "Thông báo", "Vui lòng chọn đơn hàng.")
            return
        invoice = order_service.get_invoice_by_order(order_id)
        if not invoice:
            QMessageBox.warning(
                self, "Thông báo",
                "Đơn hàng này chưa có hóa đơn.\n(Hóa đơn chỉ được tạo sau khi thanh toán hoàn tất)"
            )
            return
        full_order = order_service.get_order_detail(order_id)
        items = []
        if full_order:
            items = [
                {
                    "product_code": i.product_code,
                    "product_name": i.product_name,
                    "quantity": i.quantity,
                    "price_sell": i.price_sell,
                    "subtotal": i.subtotal,
                    "warranty_months": i.warranty_months,
                }
                for i in full_order.items
            ]
        dlg = InvoiceDialog(invoice, items, parent=self)
        dlg.exec()
    def _open_warranty_lookup(self):
        """Mở dialog tra cứu bảo hành."""
        dlg = WarrantyLookupDialog(parent=self)
        dlg.exec()