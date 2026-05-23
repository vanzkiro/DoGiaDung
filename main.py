
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PyQt6.QtWidgets import (
    QApplication, QHeaderView, QMainWindow, QDialog, QTableWidget, QTableWidgetItem, QVBoxLayout, QHBoxLayout,
    QWidget, QPushButton, QLabel, QLineEdit,
    QStatusBar, QMessageBox, QFrame, QGridLayout, QScrollArea,
    QStackedWidget, QSizePolicy
)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QFont, QColor

from config import APP_NAME, APP_VERSION, ROLE_ADMIN
from modules.auth import auth


# ─────────────────────────────────────────────────────────────
#  SIDEBAR WIDGET — Menu dọc thu gọn
# ─────────────────────────────────────────────────────────────
class SidebarButton(QPushButton):
    """Nút menu sidebar với icon và nhãn, có thể thu/mở."""

    def __init__(self, icon: str, label: str, parent=None):
        super().__init__(parent)
        self._icon_text = icon
        self._label_text = label
        self._expanded = True
        self.setCheckable(True)
        self.setMinimumHeight(48)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._update_text()

    def _update_text(self):
        if self._expanded:
            self.setText(f"  {self._icon_text}  {self._label_text}")
        else:
            self.setText(self._icon_text)

    def set_expanded(self, expanded: bool):
        self._expanded = expanded
        self._update_text()


class SidebarWidget(QWidget):
    """Sidebar điều hướng dọc có thể thu gọn."""

    MENU_ITEMS = [
        ("🏠", "Trang Chủ"),
        ("🛒", "Bán Hàng"),
        ("📦", "Sản Phẩm"),
        ("🏪", "Kho Hàng"),
        ("🤝", "Đối Tác"),
        ("↩",  "Hoàn Hàng"),
        ("📊", "Báo Cáo"),
        ("👥", "Người Dùng"),
    ]

    EXPANDED_W  = 212
    COLLAPSED_W = 64

    def __init__(self, on_navigate=None, parent=None):
        super().__init__(parent)
        self.on_navigate = on_navigate
        self._expanded = True
        self._buttons = []
        self.setFixedWidth(self.EXPANDED_W)
        self.setStyleSheet(self._get_style())
        self._build_ui()

    @staticmethod
    def _get_style():
        return """
            SidebarWidget {
                background: #F0F4F8;
                border-right: 2px solid #D1D9E0;
            }
            SidebarButton {
                background: transparent;
                color: #2C3E50;
                border: none;
                border-radius: 8px;
                font-size: 13px;
                font-weight: 600;
                text-align: left;
                padding: 0 10px;
            }
            SidebarButton:hover {
                background: #D6E4F0;
                color: #1A252F;
            }
            SidebarButton:checked {
                background: #2980B9;
                color: white;
                font-weight: 700;
            }
            QPushButton#LogoutBtn {
                background: transparent;
                color: #C0392B;
                border: none;
                border-radius: 8px;
                font-size: 13px;
                font-weight: 600;
                text-align: left;
                padding: 0 10px;
                min-height: 48px;
            }
            QPushButton#LogoutBtn:hover {
                background: #FADBD8;
                color: #E74C3C;
            }
            QPushButton#AiBtn {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #1a6fa8, stop:1 #2980b9);
                color: white;
                border: none;
                border-radius: 8px;
                font-size: 13px;
                font-weight: 600;
                text-align: left;
                padding: 0 10px;
                min-height: 42px;
            }
            QPushButton#AiBtn:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #155d8f, stop:1 #2471a3);
            }
            QPushButton#ToggleBtn {
                background: #D1D9E0;
                color: #2C3E50;
                border: none;
                border-radius: 5px;
                font-size: 11px;
                padding: 0;
            }
            QPushButton#ToggleBtn:hover {
                background: #BDC3C7;
            }
        """

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Header
        header = QFrame()
        header.setFixedHeight(56)
        header.setStyleSheet("background: #D1D9E0; border: none;")
        hdr_lay = QHBoxLayout(header)
        hdr_lay.setContentsMargins(10, 0, 8, 0)

        self._lbl_brand = QLabel("🏠 DoGiaDung")
        self._lbl_brand.setStyleSheet("color: #2C3E50; font-weight: 700; font-size: 13px;")
        hdr_lay.addWidget(self._lbl_brand, 1)

        self._btn_toggle = QPushButton("◀")
        self._btn_toggle.setObjectName("ToggleBtn")
        self._btn_toggle.setFixedSize(28, 28)
        self._btn_toggle.clicked.connect(self.toggle)
        hdr_lay.addWidget(self._btn_toggle)
        layout.addWidget(header)

        # Divider
        div = QFrame()
        div.setFixedHeight(1)
        div.setStyleSheet("background: rgba(255,255,255,0.08);")
        layout.addWidget(div)

        # Menu buttons
        btn_area = QWidget()
        btn_lay = QVBoxLayout(btn_area)
        btn_lay.setContentsMargins(6, 8, 6, 8)
        btn_lay.setSpacing(2)

        for i, (icon, label) in enumerate(self.MENU_ITEMS):
            btn = SidebarButton(icon, label)
            btn.setToolTip(label)
            btn.clicked.connect(lambda checked, idx=i: self._on_click(idx))
            self._buttons.append(btn)
            btn_lay.addWidget(btn)

        btn_lay.addStretch()
        layout.addWidget(btn_area, 1)

        # Bottom divider
        bot_div = QFrame()
        bot_div.setFixedHeight(1)
        bot_div.setStyleSheet("background: rgba(255,255,255,0.08);")
        layout.addWidget(bot_div)

        # Logout button
        logout_area = QWidget()
        lc_lay = QVBoxLayout(logout_area)
        lc_lay.setContentsMargins(6, 6, 6, 6)
        lc_lay.setSpacing(4)

        # Nút Trợ Lý AI
        self._btn_ai = QPushButton("  🤖  Trợ Lý AI")
        self._btn_ai.setObjectName("AiBtn")
        self._btn_ai.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._btn_ai.setMinimumHeight(42)
        lc_lay.addWidget(self._btn_ai)

        self._btn_logout = QPushButton(f"  🚪  Đăng Xuất")
        self._btn_logout.setObjectName("LogoutBtn")
        self._btn_logout.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        lc_lay.addWidget(self._btn_logout)
        layout.addWidget(logout_area)

        self.set_page(0)

    def toggle(self):
        self._expanded = not self._expanded
        self._btn_toggle.setText("▶" if not self._expanded else "◀")
        self._lbl_brand.setVisible(self._expanded)

        for btn in self._buttons:
            btn.set_expanded(self._expanded)

        if self._expanded:
            self._btn_logout.setText("  🚪  Đăng Xuất")
            self._btn_ai.setText("  🤖  Trợ Lý AI")
        else:
            self._btn_logout.setText("🚪")
            self._btn_ai.setText("🤖")

        self.setFixedWidth(self.EXPANDED_W if self._expanded else self.COLLAPSED_W)

    def _on_click(self, idx: int):
        self.set_page(idx)
        if self.on_navigate:
            self.on_navigate(idx)

    def set_page(self, idx: int):
        for i, btn in enumerate(self._buttons):
            btn.setChecked(i == idx)

    def hide_item(self, idx: int):
        if 0 <= idx < len(self._buttons):
            self._buttons[idx].setVisible(False)

    def connect_logout(self, fn):
        self._btn_logout.clicked.connect(fn)

    def connect_ai(self, fn):
        self._btn_ai.clicked.connect(fn)


# ─────────────────────────────────────────────────────────────
#  HOME WIDGET — Trang chủ bố cục cải tiến
# ─────────────────────────────────────────────────────────────
from PyQt6.QtWidgets import (
    QWidget, QScrollArea, QVBoxLayout, QHBoxLayout, QGridLayout, 
    QLabel, QFrame, QPushButton, QSizePolicy
)
from PyQt6.QtCore import Qt
from datetime import date, timedelta


class HomeWidget(QWidget):
    """Trang chủ: thống kê nhanh, top sản phẩm bán chạy, phím tắt."""

    def __init__(self, navigate_to=None, parent=None):
        super().__init__(parent)
        self.navigate_to = navigate_to
        self._build_ui()

    def _stat_card(self, title: str, value: str, accent: str, bg: str, 
                   icon: str = "") -> QFrame:
        """Thẻ thống kê kiểu compact"""
        card = QFrame()
        card.setObjectName("StatCard")
        card.setStyleSheet(
            f"QFrame#StatCard {{ background:{bg}; border-left: 4px solid {accent}; "
            f"border: 1px solid #E2E8F0; border-radius: 10px; }}"
        )
        
        vl = QVBoxLayout(card)
        vl.setContentsMargins(16, 13, 16, 13)
        vl.setSpacing(5)

        top_row = QHBoxLayout()
        top_row.setSpacing(10)

        lbl_ic = QLabel(icon)
        lbl_ic.setStyleSheet(f"font-size: 25px; color: {accent};")
        lbl_ic.setFixedWidth(34)

        lbl_val = QLabel(value)
        lbl_val.setStyleSheet("""
            font-size: 21px; 
            font-weight: 800; 
            color: #1F2A44;
        """)

        top_row.addWidget(lbl_ic)
        top_row.addWidget(lbl_val)
        top_row.addStretch()

        vl.addLayout(top_row)

        lbl_title = QLabel(title)
        lbl_title.setStyleSheet("""
            font-size: 11px; 
            color: #64748B; 
            font-weight: 500;
        """)
        vl.addWidget(lbl_title)

        return card

    def _build_ui(self):
        from utils.helpers import format_currency
        from services.order_service import order_service
        from analysis.reports import reports

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: #F4F6FA; border: none; }")

        content = QWidget()
        content.setStyleSheet("background: #F4F6FA;")
        root = QVBoxLayout(content)
        root.setContentsMargins(24, 8, 24, 20)   # Giảm margin trên xuống 8
        root.setSpacing(0)

        # ── Header ─────────────────────────────────────────────
        user = auth.get_current_user()
        greeting_name = user.full_name if user else "bạn"

        header_frame = QFrame()
        header_frame.setStyleSheet(
            "QFrame { background: white; border-radius: 10px; border: 1px solid #E2E8F0; }"
        )
        header_lay = QHBoxLayout(header_frame)
        header_lay.setContentsMargins(18, 12, 18, 12)

        left_hdr = QVBoxLayout()
        left_hdr.setSpacing(2)
        lbl_greeting = QLabel(f"Xin chào, {greeting_name} 👋")
        lbl_greeting.setStyleSheet("font-size:18px; font-weight:700; color:#1A202C; border:none;")
        lbl_sub = QLabel(f"{APP_NAME}")
        lbl_sub.setStyleSheet("font-size:11.5px; color:#718096; border:none;")
        left_hdr.addWidget(lbl_greeting)
        left_hdr.addWidget(lbl_sub)

        right_hdr = QVBoxLayout()
        right_hdr.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        lbl_date = QLabel(date.today().strftime("%A"))
        lbl_date.setAlignment(Qt.AlignmentFlag.AlignRight)
        lbl_date.setStyleSheet("font-size:10px; color:#A0AEC0; border:none;")
        lbl_date2 = QLabel(date.today().strftime("%d/%m/%Y"))
        lbl_date2.setAlignment(Qt.AlignmentFlag.AlignRight)
        lbl_date2.setStyleSheet("font-size:15px; font-weight:700; color:#2D3748; border:none;")
        right_hdr.addWidget(lbl_date)
        right_hdr.addWidget(lbl_date2)

        header_lay.addLayout(left_hdr, 1)
        header_lay.addLayout(right_hdr)
        root.addWidget(header_frame)
        root.addSpacing(12)

        # ── Thống kê hôm nay ──────────────────────────────────────
        try:
            from database.db_manager import db as _db
            all_orders = order_service.get_all()
            today_str = date.today().isoformat()
            today_orders = [o for o in all_orders if o.created_at and o.created_at.startswith(today_str)]

            today_gross = sum(o.final_amount for o in today_orders if o.status == "Completed")
            # Trừ tiền hoàn phát sinh hôm nay
            _r = _db.fetch_one(
                """SELECT COALESCE(SUM(total_refund),0) as total_refund
                   FROM return_orders WHERE status='completed' AND date(created_at)=?""",
                (today_str,)
            )
            today_revenue = today_gross - (_r["total_refund"] if _r else 0)
            confirmed_count = sum(1 for o in all_orders if o.status == "Confirmed")
        except Exception:
            today_orders, today_revenue, confirmed_count = [], 0, 0

        lbl_stats = QLabel("📈  Thống kê hôm nay")
        lbl_stats.setStyleSheet(
            "font-size:13px; font-weight:700; color:#2D3748; border:none; background:transparent;"
        )
        root.addWidget(lbl_stats)
        root.addSpacing(8)

        cards_row = QHBoxLayout()
        cards_row.setSpacing(12)
        for title, value, accent, bg, icon in [
            ("Đơn hàng hôm nay", str(len(today_orders)), "#2980B9", "#F0F7FF", "📋"),
            ("Doanh thu hôm nay", format_currency(today_revenue), "#27AE60", "#F0FAF4", "💰"),
            ("Đơn chờ thanh toán", str(confirmed_count), "#2980B9", "#F0F7FF", "⏳"),   # ← Đổi sang xanh
        ]:
            cards_row.addWidget(self._stat_card(title, value, accent, bg, icon))

        root.addLayout(cards_row)
        root.addSpacing(22)

        # ── Thống kê tháng này ─────────────────────────────
        try:
            today = date.today()
            current_month = today.replace(day=1)
            prev_month = (current_month - timedelta(days=1)).replace(day=1)
            prev_month_end = (current_month - timedelta(days=1))

            this_month_orders = [o for o in all_orders
                               if o.created_at and o.created_at.startswith(current_month.strftime("%Y-%m"))]
            this_month_gross = sum(o.final_amount for o in this_month_orders if o.status == "Completed")

            prev_month_orders = [o for o in all_orders
                               if o.created_at and o.created_at.startswith(prev_month.strftime("%Y-%m"))]
            prev_month_gross = sum(o.final_amount for o in prev_month_orders if o.status == "Completed")

            # Trừ tiền hoàn theo tháng
            _r1 = _db.fetch_one(
                """SELECT COALESCE(SUM(total_refund),0) as total_refund
                   FROM return_orders WHERE status='completed'
                     AND date(created_at) BETWEEN ? AND ?""",
                (current_month.isoformat(), today.isoformat())
            )
            _r2 = _db.fetch_one(
                """SELECT COALESCE(SUM(total_refund),0) as total_refund
                   FROM return_orders WHERE status='completed'
                     AND date(created_at) BETWEEN ? AND ?""",
                (prev_month.isoformat(), prev_month_end.isoformat())
            )
            this_month_revenue = this_month_gross - (_r1["total_refund"] if _r1 else 0)
            prev_month_revenue = prev_month_gross - (_r2["total_refund"] if _r2 else 0)

            revenue_change = this_month_revenue - prev_month_revenue
            change_pct = (revenue_change / prev_month_revenue * 100) if prev_month_revenue > 0 else 0
        except Exception:
            this_month_revenue = prev_month_revenue = revenue_change = change_pct = 0

        lbl_month = QLabel("📊  Thống kê tháng này")
        lbl_month.setStyleSheet(
            "font-size:13px; font-weight:700; color:#2D3748; border:none; background:transparent;"
        )
        root.addWidget(lbl_month)
        root.addSpacing(8)

        month_row = QHBoxLayout()
        month_row.setSpacing(12)

        change_text = f"↑ {abs(change_pct):.1f}%" if revenue_change >= 0 else f"↓ {abs(change_pct):.1f}%"

        month_row.addWidget(self._stat_card("Doanh thu tháng này", format_currency(this_month_revenue), "#27AE60", "#F0FAF4", "💰"))
        month_row.addWidget(self._stat_card("So với tháng trước", change_text, "#27AE60", "#F0FAF4", "📈"))   # ← Đổi sang xanh
        month_row.addWidget(self._stat_card("Đơn hoàn thành", 
                                           str(sum(1 for o in this_month_orders if o.status == "Completed")), 
                                           "#2980B9", "#F0F7FF", "✅"))

        root.addLayout(month_row)
        root.addSpacing(24)

        # ── Top sản phẩm + Cảnh báo thông minh ───────────────────────
        row2 = QHBoxLayout()
        row2.setSpacing(16)
        row2.addWidget(self._build_top_products(reports, format_currency), 3)
        row2.addWidget(self._build_smart_alerts(), 2)
        root.addLayout(row2)

        root.addStretch()

        lbl_footer = QLabel(f"{APP_NAME} v{APP_VERSION}  •  Powered by PyQt6")
        lbl_footer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_footer.setStyleSheet("color:#CBD5E0; font-size:10px; border:none;")
        root.addSpacing(12)
        root.addWidget(lbl_footer)

        scroll.setWidget(content)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

    def _build_smart_alerts(self) -> QWidget:
        """Cảnh báo thông minh: sắp hết hàng + sản phẩm bán chậm."""
        from services.product_service import product_service
        from services.order_service import order_service
        from utils.helpers import format_currency
        from datetime import date, timedelta
        from database.db_manager import db
        from config import LOW_STOCK_THRESHOLD

        container = QFrame()
        container.setStyleSheet(
            "QFrame { background: white; border-radius: 12px; border: 1px solid #E2E8F0; }"
        )
        vl = QVBoxLayout(container)
        vl.setContentsMargins(16, 14, 16, 14)
        vl.setSpacing(8)

        # ── Tiêu đề ──────────────────────────────────────────────
        title_row = QHBoxLayout()
        lbl_title = QLabel("🔔  Cảnh báo thông minh")
        lbl_title.setStyleSheet(
            "font-size:13px; font-weight:700; color:#2D3748; border:none; background:transparent;"
        )
        title_row.addWidget(lbl_title)
        title_row.addStretch()
        vl.addLayout(title_row)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setFixedHeight(1)
        sep.setStyleSheet("background:#EDF2F7; border:none;")
        vl.addWidget(sep)

        has_alert = False

        # ── Cảnh báo 1: Sắp hết hàng ─────────────────────────────
        try:
            low_stock = product_service.get_low_stock()
            if low_stock:
                has_alert = True
                lbl_s1 = QLabel(f"⚠️  Sắp hết hàng  ({len(low_stock)} sản phẩm)")
                lbl_s1.setStyleSheet(
                    "font-size:12px; font-weight:700; color:#E67E22; border:none; background:transparent;"
                )
                vl.addWidget(lbl_s1)

                # Hiển thị tối đa 4 sản phẩm
                for p in low_stock[:8]:
                    item_frame = QFrame()
                    item_frame.setStyleSheet(
                        "QFrame { background:#FEF9E7; border-radius:6px;"
                        "border:1px solid #FAD7A0; }"
                    )
                    il = QHBoxLayout(item_frame)
                    il.setContentsMargins(8, 5, 8, 5)

                    lbl_name = QLabel(f"📦 {p.name}")
                    lbl_name.setStyleSheet(
                        "font-size:11px; color:#784212; border:none; background:transparent;"
                    )
                    lbl_name.setWordWrap(True)

                    lbl_qty = QLabel(f"{p.stock_qty} còn lại")
                    lbl_qty.setStyleSheet(
                        "font-size:11px; font-weight:700; color:#E74C3C;"
                        "border:none; background:transparent;"
                    )
                    lbl_qty.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

                    il.addWidget(lbl_name, 1)
                    il.addWidget(lbl_qty)
                    vl.addWidget(item_frame)

                if len(low_stock) > 8:
                    lbl_more = QLabel(f"  + {len(low_stock) - 8} sản phẩm khác...")
                    lbl_more.setStyleSheet(
                        "font-size:10px; color:#E67E22; border:none; background:transparent;"
                    )
                    vl.addWidget(lbl_more)

                vl.addSpacing(4)
        except Exception:
            pass

        # ── Cảnh báo 2: Sản phẩm bán chậm (không có đơn 30 ngày) ──
        try:
            cutoff = (date.today() - timedelta(days=30)).isoformat()
            rows = db.fetch_all(
                """SELECT p.id, p.name, p.stock_qty,
                          MAX(oi.created_at) as last_sold
                   FROM products p
                   LEFT JOIN order_items oi ON p.id = oi.product_id
                   LEFT JOIN orders o ON oi.order_id = o.id
                       AND o.status = 'Completed'
                       AND o.created_at >= ?
                   WHERE p.is_active = 1 AND p.stock_qty > 0
                   GROUP BY p.id
                   HAVING last_sold IS NULL
                   ORDER BY p.stock_qty DESC
                   LIMIT 5""",
                (cutoff,)
            )
            if rows:
                has_alert = True
                sep2 = QFrame()
                sep2.setFrameShape(QFrame.Shape.HLine)
                sep2.setFixedHeight(1)
                sep2.setStyleSheet("background:#EDF2F7; border:none;")
                vl.addWidget(sep2)

                lbl_s2 = QLabel(f"🐢  Bán chậm 30 ngày  ({len(rows)} sản phẩm)")
                lbl_s2.setStyleSheet(
                    "font-size:12px; font-weight:700; color:#8E44AD;"
                    "border:none; background:transparent;"
                )
                vl.addWidget(lbl_s2)

                for r in rows:
                    item_frame2 = QFrame()
                    item_frame2.setStyleSheet(
                        "QFrame { background:#F5EEF8; border-radius:6px;"
                        "border:1px solid #D7BDE2; }"
                    )
                    il2 = QHBoxLayout(item_frame2)
                    il2.setContentsMargins(8, 5, 8, 5)

                    lbl_name2 = QLabel(f"📦 {r['name']}")
                    lbl_name2.setStyleSheet(
                        "font-size:11px; color:#6C3483; border:none; background:transparent;"
                    )
                    lbl_name2.setWordWrap(True)

                    lbl_qty2 = QLabel(f"Tồn: {r['stock_qty']}")
                    lbl_qty2.setStyleSheet(
                        "font-size:11px; font-weight:700; color:#8E44AD;"
                        "border:none; background:transparent;"
                    )
                    lbl_qty2.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

                    il2.addWidget(lbl_name2, 1)
                    il2.addWidget(lbl_qty2)
                    vl.addWidget(item_frame2)
        except Exception:
            pass

        # ── Không có cảnh báo nào ─────────────────────────────────
        if not has_alert:
            lbl_ok = QLabel("✅  Không có cảnh báo nào\nTất cả sản phẩm đang hoạt động tốt!")
            lbl_ok.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl_ok.setStyleSheet(
                "color:#27AE60; font-size:12px; font-weight:600;"
                "padding:30px; border:none; background:transparent;"
            )
            vl.addWidget(lbl_ok)

        vl.addStretch()
        return container

    def _build_top_products(self, reports, format_currency) -> QWidget:
        from datetime import timedelta
        from PyQt6.QtWidgets import QSizePolicy

        container = QFrame()
        container.setStyleSheet(
            "QFrame { background: white; border-radius: 12px; border: 1px solid #E2E8F0; }"
        )
        vl = QVBoxLayout(container)
        vl.setContentsMargins(16, 14, 16, 14)
        vl.setSpacing(10)

        title_row = QHBoxLayout()
        lbl_title = QLabel("🏆  Top 5 Sản Phẩm Bán Chạy")
        lbl_title.setStyleSheet(
            "font-size:13px; font-weight:700; color:#2D3748; border:none; background:transparent;"
        )
        lbl_period = QLabel("30 ngày gần nhất")
        lbl_period.setStyleSheet(
            "font-size:10px; color:#718096; background:#F7FAFC;"
            "padding:3px 10px; border-radius:10px; border:1px solid #E2E8F0;"
        )
        title_row.addWidget(lbl_title)
        title_row.addStretch()
        title_row.addWidget(lbl_period)
        vl.addLayout(title_row)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setFixedHeight(1)
        sep.setStyleSheet("background: #EDF2F7; border:none;")
        vl.addWidget(sep)

        try:
            end   = date.today().isoformat()
            start = (date.today() - timedelta(days=30)).isoformat()
            top_data = reports.top_products(5, start, end)
        except Exception:
            top_data = []

        if not top_data:
            lbl_empty = QLabel("Chưa có dữ liệu bán hàng trong 30 ngày qua.")
            lbl_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl_empty.setStyleSheet("color:#A0AEC0; font-size:12px; padding:40px; border:none;")
            vl.addWidget(lbl_empty)
            return container

        max_qty = max(r["total_qty"] for r in top_data) if top_data else 1
        COLORS = ["#F39C12", "#2980B9", "#27AE60", "#8E44AD", "#E67E22"]
        RANKS  = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣"]

        for rank, row in enumerate(top_data):
            item_frame = QFrame()
            item_frame.setStyleSheet(
                "QFrame { background: #FAFBFC; border-radius: 8px; border: 1px solid #EDF2F7; }"
            )
            il = QVBoxLayout(item_frame)
            il.setContentsMargins(12, 8, 12, 8)
            il.setSpacing(6)

            top_row = QHBoxLayout()
            lbl_rank = QLabel(RANKS[rank] if rank < len(RANKS) else str(rank + 1))
            lbl_rank.setStyleSheet("font-size:16px;")
            lbl_rank.setFixedWidth(30)

            lbl_name = QLabel(row['name'])
            lbl_name.setStyleSheet("font-size:12.5px; font-weight:600; color:#2D3748;")
            lbl_name.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

            lbl_code = QLabel(f"[{row['code']}]")
            lbl_code.setStyleSheet("font-size:10px; color:#94A3B8;")

            lbl_qty = QLabel(f"{row['total_qty']} sp")
            lbl_qty.setStyleSheet("font-size:11px; color:#64748B;")

            lbl_rev = QLabel(format_currency(row["total_revenue"]))
            lbl_rev.setStyleSheet("font-size:12px; font-weight:700; color:#27AE60;")

            top_row.addWidget(lbl_rank)
            top_row.addWidget(lbl_name, 1)
            top_row.addWidget(lbl_code)
            top_row.addSpacing(10)
            top_row.addWidget(lbl_qty)
            top_row.addSpacing(12)
            top_row.addWidget(lbl_rev)

            il.addLayout(top_row)

            color = COLORS[rank] if rank < len(COLORS) else "#2980B9"
            pct = int(row["total_qty"] / max_qty * 100) if max_qty > 0 else 0

            prog_bg = QFrame()
            prog_bg.setFixedHeight(6)
            prog_bg.setStyleSheet("background: #E2E8F0; border-radius: 3px;")
            
            prog_fill = QFrame()
            prog_fill.setFixedHeight(6)
            prog_fill.setStyleSheet(f"background: {color}; border-radius: 3px;")
            prog_fill.setFixedWidth(int(280 * pct / 100))

            prog_layout = QHBoxLayout(prog_bg)
            prog_layout.setContentsMargins(0, 0, 0, 0)
            prog_layout.addWidget(prog_fill)
            prog_layout.addStretch()

            il.addWidget(prog_bg)
            vl.addWidget(item_frame)

        return container

    def refresh(self):
        if self.layout():
            QWidget().setLayout(self.layout())
        self._build_ui()
# ─────────────────────────────────────────────────────────────
#  LOGIN DIALOG
# ─────────────────────────────────────────────────────────────
class LoginDialog(QDialog):
    """Màn hình đăng nhập."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"Đăng Nhập — {APP_NAME}")
        self.setFixedSize(420, 380)                    # Tăng chiều cao một chút cho đẹp
        self.setWindowFlags(
            Qt.WindowType.Window |
            Qt.WindowType.WindowTitleHint |
            Qt.WindowType.WindowCloseButtonHint |      # ← Quan trọng: nút X
            Qt.WindowType.WindowMinimizeButtonHint     # Tùy chọn
        )
        self.setModal(True)                            # Làm dialog modal
        self._build_ui()

    def _build_ui(self):
        self.setStyleSheet("""
            QDialog { 
                background: #F8FAFC; 
                border-radius: 12px;
            }
            QLineEdit {
                padding: 12px 14px; 
                border: 1.8px solid #CBD5E0;
                border-radius: 8px; 
                background: white;
                font-size: 14px; 
                color: #2D3748;
            }
            QLineEdit:focus { 
                border-color: #3B82F6; 
                background: #F0F9FF; 
            }
            QPushButton#LoginBtn {
                background: #2563EB; 
                color: white;
                border-radius: 8px; 
                font-size: 15px;
                font-weight: 700; 
                border: none; 
                padding: 13px;
            }
            QPushButton#LoginBtn:hover  { background: #1D4ED8; }
            QPushButton#LoginBtn:pressed { background: #1E40AF; }
            
            QLabel#error { color: #EF4444; font-size: 13px; }
        """)

        layout = QVBoxLayout(self)
        layout.setSpacing(16)           # Khoảng cách chung giữa các widget
        layout.setContentsMargins(50, 40, 50, 40)

        # Logo
        lbl_logo = QLabel("🏠")
        lbl_logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_logo.setFont(QFont("Arial", 52))
        layout.addWidget(lbl_logo)

        # Tiêu đề
        lbl_title = QLabel(APP_NAME)
        lbl_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_title.setStyleSheet("font-size: 20px; font-weight: 700; color: #1E2937;")
        layout.addWidget(lbl_title)

        lbl_version = QLabel(f"Phiên bản {APP_VERSION}")
        lbl_version.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_version.setStyleSheet("color: #64748B; font-size: 12px;")
        layout.addWidget(lbl_version)

        layout.addSpacing(20)

        # ── Ô nhập liệu ──
        self.txt_username = QLineEdit()
        self.txt_username.setPlaceholderText("👤 Tên đăng nhập")
        self.txt_username.setFixedHeight(48)
        layout.addWidget(self.txt_username)

        layout.addSpacing(12)          # ← Khoảng cách giữa 2 ô nhập (tăng ở đây)

        self.txt_password = QLineEdit()
        self.txt_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.txt_password.setPlaceholderText("🔒 Mật khẩu")
        self.txt_password.setFixedHeight(48)
        self.txt_password.returnPressed.connect(self._login)
        layout.addWidget(self.txt_password)

        # Error label
        layout.addSpacing(12) 
        self.lbl_error = QLabel("")
        self.lbl_error.setObjectName("error")
        self.lbl_error.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.lbl_error)

        layout.addSpacing(12)

        # Nút đăng nhập
        btn_login = QPushButton("Đăng Nhập")
        btn_login.setObjectName("LoginBtn")
        btn_login.setFixedHeight(50)
        btn_login.clicked.connect(self._login)
        layout.addWidget(btn_login)

        self.txt_username.setFocus()

    def _login(self):
        username = self.txt_username.text().strip()
        password = self.txt_password.text().strip()
        
        if not username or not password:
            self.lbl_error.setText("❌ Tên đăng nhập hoặc mật khẩu không đúng.")
            return

        user = auth.login(username, password)
        if user:
            self.accept()          # Đóng dialog thành công
        else:
            self.lbl_error.setText("❌ Vui lòng nhập tên đăng nhập hoặc mật khẩu.")
            self.txt_password.clear()
            self.txt_password.setFocus()
# ─────────────────────────────────────────────────────────────
#  MAIN WINDOW
# ─────────────────────────────────────────────────────────────
class MainWindow(QMainWindow):
    """Cửa sổ chính — điều hướng qua sidebar dọc thu gọn."""

    PAGE_HOME      = 0
    PAGE_SALES     = 1
    PAGE_PRODUCTS  = 2
    PAGE_INVENTORY = 3
    PAGE_PARTNERS  = 4
    PAGE_RETURNS   = 5
    PAGE_REPORTS   = 6
    PAGE_USERS     = 7

    def __init__(self):
        super().__init__()
        user = auth.get_current_user()
        self.setWindowTitle(f"{APP_NAME}  —  {user.full_name} ({user.role.upper()})")
        self.setMinimumSize(1160, 700)
        self._build_ui()
        self._apply_style()

    def _build_ui(self):
        user = auth.get_current_user()

        from modules.products import ProductsWidget
        from modules.inventory import InventoryWidget
        from modules.sales import SalesWidget
        from modules.returns import ReturnsWidget

        self._home_widget      = HomeWidget(navigate_to=self._navigate_to)
        self._sales_widget     = SalesWidget()
        self._products_widget  = ProductsWidget() if user.has_permission("manage_products") else QWidget()
        self._inventory_widget = InventoryWidget() if user.has_permission("manage_inventory") else QWidget()
        self._partners_widget  = self._build_partner_tab()
        self._returns_widget   = ReturnsWidget()
        self._report_widget    = self._build_report_tab() if user.has_permission("view_reports") else QWidget()
        self._user_widget      = self._build_user_tab() if user.is_admin() else QWidget()


        # Cross-refresh
        self._sales_widget.on_data_changed = lambda: self._refresh_related("products", "inventory", "partners")
        if user.has_permission("manage_products"):
            self._products_widget.on_data_changed = lambda: self._refresh_related("sales", "inventory")
        if user.has_permission("manage_inventory"):
            self._inventory_widget.on_data_changed = lambda: self._refresh_related("products")
        self._returns_widget.on_data_changed = lambda: self._refresh_related("products", "inventory")

        # Stack
        self._stack = QStackedWidget()
        for w in [self._home_widget, self._sales_widget, self._products_widget,
                  self._inventory_widget, self._partners_widget,
                  self._returns_widget,
                  self._report_widget, self._user_widget]:
            self._stack.addWidget(w)

        # Sidebar
        self._sidebar = SidebarWidget(on_navigate=self._navigate_to)
        self._sidebar.connect_logout(self._logout)
        self._sidebar.connect_ai(self._open_ai_assistant)

        if not user.has_permission("manage_products"):
            self._sidebar.hide_item(self.PAGE_PRODUCTS)
        if not user.has_permission("manage_inventory"):
            self._sidebar.hide_item(self.PAGE_INVENTORY)
        if not user.has_permission("view_reports"):
            self._sidebar.hide_item(self.PAGE_REPORTS)
        if not user.is_admin():
            self._sidebar.hide_item(self.PAGE_USERS)
            self._partners_widget.setTabVisible(1, False)

        # Layout chính
        central = QWidget()
        main_lay = QHBoxLayout(central)
        main_lay.setContentsMargins(0, 0, 0, 0)
        main_lay.setSpacing(0)
        main_lay.addWidget(self._sidebar)
        main_lay.addWidget(self._stack, 1)
        self.setCentralWidget(central)

        self.statusBar().showMessage(
            f"✅ Đã đăng nhập: {user.full_name}  |  {APP_NAME} v{APP_VERSION}"
        )

    def _navigate_to(self, idx: int):
        self._stack.setCurrentIndex(idx)
        self._sidebar.set_page(idx)
        if idx == self.PAGE_HOME:
            self._home_widget.refresh()

    def _open_ai_assistant(self):
        """Mở hộp thoại Trợ Lý AI."""
        from modules.ai_assistant import AiAssistantDialog
        # Giữ một instance duy nhất
        if not hasattr(self, "_ai_dialog") or self._ai_dialog is None:
            self._ai_dialog = AiAssistantDialog(parent=self)
        self._ai_dialog.show()
        self._ai_dialog.raise_()
        self._ai_dialog.activateWindow()

    # ── Đối Tác ──────────────────────────────────────────────
    def _build_partner_tab(self) -> QWidget:
        from PyQt6.QtWidgets import (QTabWidget, QVBoxLayout, QHBoxLayout,
                                      QTableWidget, QTableWidgetItem, QLineEdit,
                                      QPushButton, QDialog, QFormLayout, QLabel,
                                      QHeaderView, QMessageBox)
        tabs = QTabWidget()

        from modules.partners import customer_module, supplier_module
        from models.customer import Customer
        from models.supplier import Supplier
        from utils.helpers import format_currency, format_datetime
        from utils.validators import validate_phone

        # ── Khách Hàng ──
        cust_widget = QWidget()
        cust_layout = QVBoxLayout(cust_widget)

        # Hàng 1: Tìm kiếm
        search_row = QHBoxLayout()
        txt_search_c = QLineEdit()
        txt_search_c.setPlaceholderText("🔍 Tìm tên, SĐT khách hàng...")
        txt_search_c.setMinimumHeight(36)
        search_row.addWidget(txt_search_c)
        cust_layout.addLayout(search_row)

        # Hàng 2: Nút action
        cust_btn_row = QHBoxLayout()
        btn_add_c  = QPushButton("➕ Thêm KH")
        btn_add_c.setStyleSheet("background-color:#27AE60;color:white;font-weight:bold;padding:6px 14px;border-radius:5px;border:none;")
        btn_edit_c = QPushButton("✏️ Sửa")
        btn_edit_c.setStyleSheet("background-color:#2980B9;color:white;font-weight:bold;padding:6px 14px;border-radius:5px;border:none;")
        btn_del_c  = QPushButton("🗑️ Ẩn KH")
        btn_del_c.setStyleSheet("background-color:#7F8C8D;color:white;font-weight:bold;padding:6px 14px;border-radius:5px;border:none;")
        btn_hist_c = QPushButton("📋 Lịch sử mua")
        btn_hist_c.setStyleSheet("background-color:#2980B9;color:white;font-weight:bold;padding:6px 14px;border-radius:5px;border:none;")
        btn_hidden_c = QPushButton("🔄 Đã ẩn")
        btn_hidden_c.setStyleSheet("background-color:#8E44AD;color:white;font-weight:bold;padding:6px 14px;border-radius:5px;border:none;")
        for b in [btn_add_c, btn_edit_c, btn_del_c, btn_hist_c, btn_hidden_c]:
            b.setMinimumHeight(34)
            cust_btn_row.addWidget(b)
        cust_btn_row.addStretch()
        cust_layout.addLayout(cust_btn_row)

        tbl_c = QTableWidget(0, 7)
        tbl_c.setHorizontalHeaderLabels(["SĐT", "Họ tên", "Địa chỉ", "Email", "Ngày thêm", "Tổng chi tiêu", "Hạng"])
        tbl_c.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        tbl_c.setColumnWidth(0, 110)
        tbl_c.setColumnWidth(1, 150)
        tbl_c.setColumnWidth(3, 140)
        tbl_c.setColumnWidth(4, 90)
        tbl_c.setColumnWidth(5, 110)
        tbl_c.setColumnWidth(6, 90)
        tbl_c.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        tbl_c.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        cust_layout.addWidget(tbl_c)

        # Chú thích hạng khách hàng
        legend_row = QHBoxLayout()
        legend_row.setSpacing(12)
        for threshold, label, color, bg in [
            (10_000_000, "🥇 Vàng ≥ 10 triệu",  "#D4AC0D", "#FEF9E7"),
            (5_000_000,  "🥈 Bạc ≥ 5 triệu",    "#7F8C8D", "#F2F3F4"),
            (1_000_000,  "🥉 Đồng ≥ 1 triệu",   "#A04000", "#FDFEFE"),
            (0,          "👤 Thường",             "#2980B9", "#EBF5FB"),
        ]:
            badge = QLabel(label)
            badge.setStyleSheet(
                f"color:{color}; background:{bg}; border:1px solid {color};"
                f"border-radius:4px; padding:2px 8px; font-size:11px; font-weight:600;"
            )
            legend_row.addWidget(badge)
        legend_row.addStretch()
        cust_layout.addLayout(legend_row)

        _customers = []
        _customers_raw = []  # lưu dict kèm total_spent

        def load_customers():
            nonlocal _customers, _customers_raw
            from modules.partners import get_customer_tier
            kw = txt_search_c.text().strip()
            _customers_raw = customer_module.search_with_spent(kw) if kw else customer_module.get_all_with_spent()
            _customers = [Customer.from_dict(r) for r in _customers_raw]
            tbl_c.setRowCount(len(_customers_raw))
            for i, row in enumerate(_customers_raw):
                total_spent = row.get("total_spent", 0) or 0
                tier_label, tier_color, tier_bg = get_customer_tier(total_spent)

                vals = [
                    row.get("phone", ""),
                    row.get("full_name", ""),
                    row.get("address") or "—",
                    row.get("email") or "—",
                    format_datetime(row.get("created_at", "")),
                    format_currency(total_spent),
                    tier_label,
                ]
                for j, v in enumerate(vals):
                    cell = QTableWidgetItem(str(v))
                    # Tô màu cột Hạng
                    if j == 6:
                        from PyQt6.QtGui import QColor
                        cell.setForeground(QColor(tier_color))
                        cell.setBackground(QColor(tier_bg))
                        cell.setTextAlignment(Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter)
                    tbl_c.setItem(i, j, cell)

        load_customers()
        tabs._reload_customers = load_customers  # ← THÊM DÒNG NÀY
        tabs.addTab(cust_widget, "👤 Khách Hàng")
        def _sel_c():
            row = tbl_c.currentRow()
            if row < 0 or row >= len(_customers):
                QMessageBox.warning(None, "Thông báo", "Vui lòng chọn khách hàng.")
                return None
            return _customers[row]

        def _dlg_customer(title, cust=None):
            """Hộp thoại thêm/sửa khách hàng - SĐT ít nhất 10 số + Email"""
            dlg = QDialog()
            dlg.setWindowTitle(title)
            dlg.setMinimumWidth(440)
            
            fl = QFormLayout(dlg)
            fl.setSpacing(12)

            txt_ph = QLineEdit(cust.phone if cust else "")
            txt_nm = QLineEdit(cust.full_name if cust else "")
            txt_ad = QLineEdit(cust.address or "" if cust else "")
            txt_em = QLineEdit(cust.email or "" if cust else "")
            txt_nt = QLineEdit(cust.note or "" if cust else "")

            # # Khóa SĐT khi sửa
            # if cust is not None:
            #     txt_ph.setReadOnly(True)
            #     txt_ph.setStyleSheet("background: #F1F1F1; color: #666666;")

            for lbl, w in [
                ("SĐT *", txt_ph),
                ("Họ tên *", txt_nm),
                ("Địa chỉ", txt_ad),
                ("Email", txt_em),
                ("Ghi chú", txt_nt)
            ]:
                fl.addRow(lbl, w)

            lbl_err = QLabel("")
            lbl_err.setStyleSheet("color:#E74C3C; font-size:12px; font-weight:500;")
            fl.addRow(lbl_err)

            btns = QHBoxLayout()
            b_s = QPushButton("💾 Lưu")
            b_c = QPushButton("Hủy")
            b_s.setStyleSheet("background-color:#27AE60;color:white;font-weight:bold;padding:8px 20px;border-radius:6px;border:none;")
            b_c.setStyleSheet("background-color:#7F8C8D;color:white;font-weight:500;padding:8px 16px;border-radius:6px;border:none;")
            
            b_c.clicked.connect(dlg.reject)
            btns.addWidget(b_s)
            btns.addWidget(b_c)
            fl.addRow(btns)

            def is_valid_email(email: str) -> bool:
                if not email or not email.strip():
                    return True
                email = email.strip()
                return "@" in email and "." in email.split("@")[-1] and " " not in email

            def save():
                phone = txt_ph.text().strip()
                name = txt_nm.text().strip()
                email = txt_em.text().strip()

                lbl_err.clear()

                if not phone or not name:
                    lbl_err.setText("❌ SĐT và Họ tên là bắt buộc.")
                    return

                # Kiểm tra số điện thoại ít nhất 10 số
                if not phone.isdigit() or len(phone) < 10:
                    lbl_err.setText("❌ Số điện thoại phải là số và ít nhất 10 chữ số.")
                    return

                # Kiểm tra email
                if email and not is_valid_email(email):
                    lbl_err.setText("❌ Email không đúng định dạng (phải có @ và domain)")
                    return

                try:
                    c = Customer(
                        id=cust.id if cust else None,
                        phone=phone,
                        full_name=name,
                        address=txt_ad.text().strip(),
                        email=email,
                        note=txt_nt.text().strip()
                    )

                    if cust:
                        customer_module.update(c)
                        QMessageBox.information(dlg, "Thành công", "Đã cập nhật khách hàng.")
                    else:
                        customer_module.add(c)
                        QMessageBox.information(dlg, "Thành công", "Đã thêm khách hàng mới.")

                    load_customers()
                    dlg.accept()

                except ValueError as ve:
                    lbl_err.setText(str(ve))
                except Exception as e:
                    lbl_err.setText(f"Lỗi: {str(e)}")

            b_s.clicked.connect(save)
            dlg.exec()

        def show_history():
            c = _sel_c()
            if not c: return
            orders = customer_module.get_purchase_history(c.id)
            total  = customer_module.get_total_spent(c.id)
            dlg = QDialog(); dlg.setWindowTitle(f"Lịch sử — {c.full_name}"); dlg.setMinimumSize(500, 380)
            vl = QVBoxLayout(dlg)
            vl.addWidget(QLabel(f"<b>Khách:</b> {c.full_name} | <b>SĐT:</b> {c.phone}"))
            vl.addWidget(QLabel(f"<b>Tổng đã chi:</b> {format_currency(total)}"))
            tbl_h = QTableWidget(len(orders), 4)
            tbl_h.setHorizontalHeaderLabels(["Mã ĐH", "Thành tiền", "Trạng thái", "Ngày tạo"])
            tbl_h.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
            tbl_h.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            for i, o in enumerate(orders):
                tbl_h.setItem(i, 0, QTableWidgetItem(o["order_code"]))
                tbl_h.setItem(i, 1, QTableWidgetItem(format_currency(o["final_amount"])))
                tbl_h.setItem(i, 2, QTableWidgetItem(o["status"]))
                tbl_h.setItem(i, 3, QTableWidgetItem(format_datetime(o["created_at"])))
            vl.addWidget(tbl_h)
            b = QPushButton("Đóng"); b.clicked.connect(dlg.accept); vl.addWidget(b)
            dlg.exec()

        txt_search_c.textChanged.connect(load_customers)
        btn_add_c.clicked.connect(lambda: _dlg_customer("Thêm khách hàng"))
        btn_edit_c.clicked.connect(lambda: (lambda c: _dlg_customer("Sửa khách hàng", customer_module.get_by_id(c.id) or c) if c else None)(_sel_c()))
        btn_del_c.clicked.connect(lambda: (lambda c: (
            customer_module.soft_delete(c.id) or load_customers()
            if QMessageBox.question(None, "Xác nhận", f"Ẩn khách hàng '{c.full_name}'?",
                                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                                    ) == QMessageBox.StandardButton.Yes else None
        ) if c else None)(_sel_c()))
        btn_hist_c.clicked.connect(show_history)
        tbl_c.doubleClicked.connect(lambda: (lambda c: _dlg_customer("Sửa khách hàng", customer_module.get_by_id(c.id) or c) if c else None)(_sel_c()))

        def show_hidden_customers():
            from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout,
                                          QTableWidget, QTableWidgetItem,
                                          QHeaderView, QPushButton, QMessageBox, QLabel)
            dlg = QDialog()
            dlg.setWindowTitle("Khách hàng đã ẩn")
            dlg.setMinimumSize(620, 380)
            vl = QVBoxLayout(dlg)

            tbl_h = QTableWidget(0, 4)
            tbl_h.setHorizontalHeaderLabels(["SĐT", "Họ tên", "Địa chỉ", "Email"])
            tbl_h.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
            tbl_h.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            tbl_h.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
            tbl_h.setAlternatingRowColors(True)
            vl.addWidget(tbl_h)

            hidden = customer_module.get_inactive()

            def load_h():
                tbl_h.setRowCount(len(hidden))
                for i, c in enumerate(hidden):
                    tbl_h.setItem(i, 0, QTableWidgetItem(c.phone))
                    tbl_h.setItem(i, 1, QTableWidgetItem(c.full_name))
                    tbl_h.setItem(i, 2, QTableWidgetItem(c.address or "—"))
                    tbl_h.setItem(i, 3, QTableWidgetItem(c.email or "—"))
            load_h()

            lbl_count = QLabel(f"Có {len(hidden)} khách hàng đã ẩn")
            lbl_count.setStyleSheet("color:#7F8C8D; font-size:11px;")
            vl.addWidget(lbl_count)

            btn_row = QHBoxLayout()
            btn_restore_c = QPushButton("✅ Khôi phục")
            btn_restore_c.setStyleSheet(
                "background-color:#27AE60;color:white;font-weight:bold;"
                "padding:6px 14px;border-radius:5px;border:none;"
            )
            btn_close_c = QPushButton("Đóng")

            def do_restore_c():
                row = tbl_h.currentRow()
                if row < 0 or row >= len(hidden):
                    QMessageBox.warning(dlg, "Thông báo", "Vui lòng chọn khách hàng.")
                    return
                c = hidden[row]
                reply = QMessageBox.question(
                    dlg, "Xác nhận",
                    f"Khôi phục khách hàng '{c.full_name}'?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                )
                if reply == QMessageBox.StandardButton.Yes:
                    customer_module.restore(c.id)
                    hidden.pop(row)
                    load_h()
                    lbl_count.setText(f"Có {len(hidden)} khách hàng đã ẩn")
                    load_customers()
                    QMessageBox.information(dlg, "Thành công", f"Đã khôi phục '{c.full_name}'.")

            btn_restore_c.clicked.connect(do_restore_c)
            btn_close_c.clicked.connect(dlg.accept)
            btn_row.addStretch()
            btn_row.addWidget(btn_restore_c)
            btn_row.addWidget(btn_close_c)
            vl.addLayout(btn_row)
            dlg.exec()

        btn_hidden_c.clicked.connect(show_hidden_customers)
        load_customers()
        tabs._reload_customers = load_customers
        tabs.addTab(cust_widget, "👤 Khách Hàng")

        # ── Nhà Cung Cấp ──
        sup_widget = QWidget()
        sup_layout = QVBoxLayout(sup_widget)

        # Hàng 1: Tìm kiếm
        sup_search_row = QHBoxLayout()
        txt_search_s = QLineEdit()
        txt_search_s.setPlaceholderText("🔍 Tìm nhà cung cấp...")
        txt_search_s.setMinimumHeight(36)
        sup_search_row.addWidget(txt_search_s)
        sup_layout.addLayout(sup_search_row)

        # Hàng 2: Nút action
        sup_btn_row = QHBoxLayout()
        btn_add_s  = QPushButton("➕ Thêm NCC")
        btn_add_s.setStyleSheet("background-color:#27AE60;color:white;font-weight:bold;padding:6px 14px;border-radius:5px;border:none;")
        btn_edit_s = QPushButton("✏️ Sửa")
        btn_edit_s.setStyleSheet("background-color:#2980B9;color:white;font-weight:bold;padding:6px 14px;border-radius:5px;border:none;")
        btn_del_s  = QPushButton("🗑️ Ẩn NCC")
        btn_del_s.setStyleSheet("background-color:#7F8C8D;color:white;font-weight:bold;padding:6px 14px;border-radius:5px;border:none;")
        btn_hidden_s = QPushButton("🔄 Đã ẩn")
        btn_hidden_s.setStyleSheet("background-color:#8E44AD;color:white;font-weight:bold;padding:6px 14px;border-radius:5px;border:none;")
        for b in [btn_add_s, btn_edit_s, btn_del_s, btn_hidden_s]:
            b.setMinimumHeight(34)
            sup_btn_row.addWidget(b)
        sup_btn_row.addStretch()
        sup_layout.addLayout(sup_btn_row)

        tbl_s = QTableWidget(0, 5)
        tbl_s.setHorizontalHeaderLabels(["Mã", "Tên NCC", "SĐT", "Email", "Địa chỉ"])
        tbl_s.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        tbl_s.setColumnWidth(0, 90)
        tbl_s.setColumnWidth(1, 180)
        tbl_s.setColumnWidth(2, 110)
        tbl_s.setColumnWidth(3, 160)
        tbl_s.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        tbl_s.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        sup_layout.addWidget(tbl_s)
        sup_layout.addWidget(QLabel("💡 Nhà cung cấp bị ẩn vẫn giữ nguyên lịch sử phiếu nhập kho."))

        _suppliers = []

        def load_suppliers():
            nonlocal _suppliers
            kw = txt_search_s.text().strip()
            _suppliers = supplier_module.search(kw) if kw else supplier_module.get_all()
            tbl_s.setRowCount(len(_suppliers))
            for i, s in enumerate(_suppliers):
                for j, v in enumerate([s.code, s.name, s.phone or "—", s.email or "—", s.address or "—"]):
                    tbl_s.setItem(i, j, QTableWidgetItem(str(v)))

        def _sel_s():
            row = tbl_s.currentRow()
            if row < 0 or row >= len(_suppliers):
                QMessageBox.warning(None, "Thông báo", "Vui lòng chọn nhà cung cấp.")
                return None
            return _suppliers[row]

                # ── Hàm Dialog Nhà Cung Cấp (ĐÃ CẬP NHẬT) ─────────────────────────────
        def _dlg_supplier(title, sup=None):
            """Hộp thoại thêm/sửa nhà cung cấp - Kiểm tra SĐT >= 10 số + Email có @"""
            dlg = QDialog()
            dlg.setWindowTitle(title)
            dlg.setMinimumWidth(440)
            
            fl = QFormLayout(dlg)
            fl.setSpacing(12)

            txt_co = QLineEdit(sup.code if sup else "")
            txt_nm = QLineEdit(sup.name if sup else "")
            txt_ph = QLineEdit(sup.phone or "" if sup else "")
            txt_em = QLineEdit(sup.email or "" if sup else "")
            txt_ad = QLineEdit(sup.address or "" if sup else "")
            txt_nt = QLineEdit(sup.note or "" if sup else "")

            # Khóa mã NCC khi sửa
            if sup is not None:
                txt_co.setReadOnly(True)
                txt_co.setStyleSheet("background: #F1F1F1; color: #666666;")

            for lbl, w in [
                ("Mã NCC *", txt_co),
                ("Tên NCC *", txt_nm),
                ("SĐT", txt_ph),
                ("Email", txt_em),
                ("Địa chỉ", txt_ad),
                ("Ghi chú", txt_nt)
            ]:
                fl.addRow(lbl, w)

            lbl_err = QLabel("")
            lbl_err.setStyleSheet("color:#E74C3C; font-size:12px; font-weight:500;")
            fl.addRow(lbl_err)

            btns = QHBoxLayout()
            b_s = QPushButton("💾 Lưu")
            b_c = QPushButton("Hủy")
            b_s.setStyleSheet("background-color:#27AE60;color:white;font-weight:bold;padding:8px 20px;border-radius:6px;border:none;")
            b_c.setStyleSheet("background-color:#7F8C8D;color:white;font-weight:500;padding:8px 16px;border-radius:6px;border:none;")
            
            b_c.clicked.connect(dlg.reject)
            btns.addWidget(b_s)
            btns.addWidget(b_c)
            fl.addRow(btns)

            def is_valid_email(email: str) -> bool:
                if not email or not email.strip():
                    return True
                email = email.strip()
                return "@" in email and "." in email.split("@")[-1] and " " not in email

            def save():
                code = txt_co.text().strip()
                name = txt_nm.text().strip()
                phone = txt_ph.text().strip()
                email = txt_em.text().strip()

                lbl_err.clear()

                if not code or not name:
                    lbl_err.setText("❌ Mã NCC và Tên NCC không được để trống.")
                    return

                # Kiểm tra SĐT ít nhất 10 số
                if phone:
                    if not phone.isdigit() or len(phone) < 10:
                        lbl_err.setText("❌ Số điện thoại phải là số và ít nhất 10 chữ số.")
                        return

                # Kiểm tra Email
                if email and not is_valid_email(email):
                    lbl_err.setText("❌ Email không đúng định dạng (phải có @ và domain)")
                    return

                try:
                    s = Supplier(
                        id=sup.id if sup else None,
                        code=code,
                        name=name,
                        phone=phone,
                        email=email,
                        address=txt_ad.text().strip(),
                        note=txt_nt.text().strip()
                    )

                    if sup:
                        supplier_module.update(s)
                        QMessageBox.information(dlg, "Thành công", "Đã cập nhật NCC.")
                    else:
                        supplier_module.add(s)
                        QMessageBox.information(dlg, "Thành công", "Đã thêm NCC mới.")

                    load_suppliers()
                    dlg.accept()

                except ValueError as ve:
                    lbl_err.setText(str(ve))
                except Exception as e:
                    lbl_err.setText(f"Lỗi: {str(e)}")

            b_s.clicked.connect(save)
            dlg.exec()

        # ── Kết nối các nút (Giữ nguyên chức năng cũ) ─────────────────────
        txt_search_s.textChanged.connect(load_suppliers)
        btn_add_s.clicked.connect(lambda: _dlg_supplier("Thêm nhà cung cấp"))
        btn_edit_s.clicked.connect(lambda: (lambda s: _dlg_supplier("Sửa nhà cung cấp", supplier_module.get_by_id(s.id) or s) if s else None)(_sel_s()))
        btn_del_s.clicked.connect(lambda: (lambda s: (
            supplier_module.soft_delete(s.id) or load_suppliers()
            if QMessageBox.question(None, "Xác nhận", f"Ẩn NCC '{s.name}'?",
                                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                                    ) == QMessageBox.StandardButton.Yes else None
        ) if s else None)(_sel_s()))
        tbl_s.doubleClicked.connect(lambda: (lambda s: _dlg_supplier("Sửa nhà cung cấp", supplier_module.get_by_id(s.id) or s) if s else None)(_sel_s()))
        def show_hidden_suppliers():
            from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout,
                                          QTableWidget, QTableWidgetItem,
                                          QHeaderView, QPushButton, QMessageBox, QLabel)
            dlg = QDialog()
            dlg.setWindowTitle("Nhà cung cấp đã ẩn")
            dlg.setMinimumSize(620, 380)
            vl = QVBoxLayout(dlg)

            tbl_hs = QTableWidget(0, 4)
            tbl_hs.setHorizontalHeaderLabels(["Mã", "Tên NCC", "SĐT", "Địa chỉ"])
            tbl_hs.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
            tbl_hs.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            tbl_hs.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
            tbl_hs.setAlternatingRowColors(True)
            vl.addWidget(tbl_hs)

            hidden_s = supplier_module.get_inactive()

            def load_hs():
                tbl_hs.setRowCount(len(hidden_s))
                for i, s in enumerate(hidden_s):
                    tbl_hs.setItem(i, 0, QTableWidgetItem(s.code))
                    tbl_hs.setItem(i, 1, QTableWidgetItem(s.name))
                    tbl_hs.setItem(i, 2, QTableWidgetItem(s.phone or "—"))
                    tbl_hs.setItem(i, 3, QTableWidgetItem(s.address or "—"))
            load_hs()

            lbl_count_s = QLabel(f"Có {len(hidden_s)} nhà cung cấp đã ẩn")
            lbl_count_s.setStyleSheet("color:#7F8C8D; font-size:11px;")
            vl.addWidget(lbl_count_s)

            btn_row_s = QHBoxLayout()
            btn_restore_s = QPushButton("✅ Khôi phục")
            btn_restore_s.setStyleSheet(
                "background-color:#27AE60;color:white;font-weight:bold;"
                "padding:6px 14px;border-radius:5px;border:none;"
            )
            btn_close_s = QPushButton("Đóng")

            def do_restore_s():
                row = tbl_hs.currentRow()
                if row < 0 or row >= len(hidden_s):
                    QMessageBox.warning(dlg, "Thông báo", "Vui lòng chọn nhà cung cấp.")
                    return
                s = hidden_s[row]
                reply = QMessageBox.question(
                    dlg, "Xác nhận",
                    f"Khôi phục nhà cung cấp '{s.name}'?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                )
                if reply == QMessageBox.StandardButton.Yes:
                    supplier_module.restore(s.id)
                    hidden_s.pop(row)
                    load_hs()
                    lbl_count_s.setText(f"Có {len(hidden_s)} nhà cung cấp đã ẩn")
                    load_suppliers()
                    QMessageBox.information(dlg, "Thành công", f"Đã khôi phục '{s.name}'.")

            btn_restore_s.clicked.connect(do_restore_s)
            btn_close_s.clicked.connect(dlg.accept)
            btn_row_s.addStretch()
            btn_row_s.addWidget(btn_restore_s)
            btn_row_s.addWidget(btn_close_s)
            vl.addLayout(btn_row_s)
            dlg.exec()

        btn_hidden_s.clicked.connect(show_hidden_suppliers)
        load_suppliers()
        tabs.addTab(sup_widget, "🏭 Nhà Cung Cấp")

        return tabs

    # ── Báo Cáo — Dashboard cải tiến ─────────────────────────
    def _build_report_tab(self) -> QWidget:
        from PyQt6.QtWidgets import (QVBoxLayout, QHBoxLayout, QDateEdit,
                                    QPushButton, QScrollArea, QTableWidget,
                                    QTableWidgetItem, QLabel, QHeaderView,
                                    QSplitter)
        from PyQt6.QtCore import QDate, QTimer
        from analysis.reports import reports
        from analysis.charts import charts, MATPLOTLIB_AVAILABLE
        from utils.helpers import format_currency

        outer = QWidget()
        outer_lay = QVBoxLayout(outer)
        outer_lay.setContentsMargins(0, 0, 0, 0)
        outer_lay.setSpacing(0)

        # ── Thanh header lọc ngày ──────────────────────────────
        hdr = QFrame()
        hdr.setFixedHeight(56)
        hdr.setStyleSheet("background: #F0F4F8; border-bottom: 1px solid #D1D9E0; border-top: none; border-left: none; border-right: none;")
        hdr_lay = QHBoxLayout(hdr)
        hdr_lay.setContentsMargins(20, 0, 20, 0)
        hdr_lay.setSpacing(10)

        lbl_hdr = QLabel("📊  Báo Cáo & Phân Tích")
        lbl_hdr.setStyleSheet("color: #2C3E50; font-size: 15px; font-weight: 700;")
        hdr_lay.addWidget(lbl_hdr, 1)

        dt_style = (
            "QDateEdit { background: white; color: #2C3E50; border: 1px solid #BDC3C7;"
            "border-radius: 6px; padding: 4px 8px; font-size: 12px; }"
            "QDateEdit::drop-down { border: none; }"
        )

        lbl_from = QLabel("Từ ngày:")
        lbl_from.setStyleSheet("color: #4A5568; font-size: 12px;")
        hdr_lay.addWidget(lbl_from)

        date_from = QDateEdit()
        date_from.setDate(QDate.currentDate().addMonths(-1))
        date_from.setCalendarPopup(True)
        date_from.setFixedHeight(32)
        date_from.setStyleSheet(dt_style)
        hdr_lay.addWidget(date_from)

        lbl_to = QLabel("Đến ngày:")
        lbl_to.setStyleSheet("color: #4A5568; font-size: 12px;")
        hdr_lay.addWidget(lbl_to)

        date_to = QDateEdit()
        date_to.setDate(QDate.currentDate())
        date_to.setCalendarPopup(True)
        date_to.setFixedHeight(32)
        date_to.setStyleSheet(dt_style)
        hdr_lay.addWidget(date_to)



        btn_excel = QPushButton("📥  Xuất Excel")
        btn_excel.setFixedHeight(32)
        btn_excel.setToolTip("Xuất báo cáo 4 sheet ra file .xlsx")
        btn_excel.setStyleSheet(
            "QPushButton { background:#27AE60; color:white; font-weight:700;"
            "border:none; border-radius:6px; padding:0 18px; font-size:12px; }"
            "QPushButton:hover { background:#2ECC71; }"
        )
        hdr_lay.addWidget(btn_excel)
        outer_lay.addWidget(hdr)

        # ── Vùng cuộn chính ────────────────────────────────────
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background:#F4F6FA; border:none; }")

        content = QWidget()
        content.setStyleSheet("background:#F4F6FA;")
        main_lay = QVBoxLayout(content)
        main_lay.setContentsMargins(20, 16, 20, 16)
        main_lay.setSpacing(14)

        # ── 4 thẻ KPI ──────────────────────────────────────────
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(12)
        kpi_refs = {}

        def make_kpi(key, title, icon, color, bg):
            card = QFrame()
            card.setStyleSheet(
                f"QFrame {{ background:{bg}; border-left:4px solid {color};"
                f"border-top:1px solid #E2E8F0; border-right:1px solid #E2E8F0;"
                f"border-bottom:1px solid #E2E8F0; border-radius:10px; }}"
            )
            vl = QVBoxLayout(card)
            vl.setContentsMargins(16, 12, 16, 12)
            vl.setSpacing(4)

            top = QHBoxLayout()
            ic = QLabel(icon)
            ic.setStyleSheet("font-size:20px; border:none; background:transparent;")
            top.addStretch()
            top.addWidget(ic)
            vl.addLayout(top)

            lbl_v = QLabel("—")
            lbl_v.setStyleSheet(
                f"font-size:20px; font-weight:800; color:{color};"
                f"background:transparent; border:none;"
            )
            lbl_t = QLabel(title)
            lbl_t.setStyleSheet(
                "font-size:11px; color:#718096; background:transparent;"
                "border:none; font-weight:500;"
            )
            vl.addWidget(lbl_v)
            vl.addWidget(lbl_t)
            kpi_refs[key] = (lbl_v, color)
            return card

        kpi_row.addWidget(make_kpi("revenue", "Doanh thu thuần",   "💰", "#2980B9", "#EBF5FB"))
        kpi_row.addWidget(make_kpi("refund",  "Tiền hoàn trả",    "↩️", "#E74C3C", "#FDEDEC"))
        kpi_row.addWidget(make_kpi("cost",    "Chi phí nhập",     "🏷️", "#E67E22", "#FEF9E7"))
        kpi_row.addWidget(make_kpi("profit",  "Lợi nhuận",        "📈", "#27AE60", "#EAFAF1"))
        main_lay.addLayout(kpi_row)

        # ── Biểu đồ doanh thu (full width) ────────────────────
        self._rpt_chart_panel = QFrame()
        self._rpt_chart_panel.setMinimumHeight(220)
        self._rpt_chart_panel.setStyleSheet(
            "QFrame { background:white; border-radius:12px; border:1px solid #E2E8F0; }"
        )
        self._rpt_chart_vl = QVBoxLayout(self._rpt_chart_panel)
        self._rpt_chart_vl.setContentsMargins(16, 12, 16, 12)
        self._rpt_chart_vl.setSpacing(8)
        lbl_line_t = QLabel("📉  Doanh thu theo ngày")
        lbl_line_t.setStyleSheet(
            "font-size:13px; font-weight:700; color:#2D3748; border:none; background:transparent;"
        )
        self._rpt_chart_vl.addWidget(lbl_line_t)
        self._lbl_chart_t = lbl_line_t
        main_lay.addWidget(self._rpt_chart_panel)

        # ── Hàng 3: Top sản phẩm + Biểu đồ bar ───────────────
        row3 = QHBoxLayout()
        row3.setSpacing(14)

        top_panel = QFrame()
        top_panel.setStyleSheet(
            "QFrame { background:white; border-radius:12px; border:1px solid #E2E8F0; }"
        )
        top_vl = QVBoxLayout(top_panel)
        top_vl.setContentsMargins(16, 12, 16, 12)
        top_vl.setSpacing(8)

        top_title_row = QHBoxLayout()
        lbl_top_t = QLabel("🏆  Top 10 Sản Phẩm Bán Chạy")
        lbl_top_t.setStyleSheet(
            "font-size:13px; font-weight:700; color:#2D3748; border:none; background:transparent;"
        )
        top_title_row.addWidget(lbl_top_t)
        top_title_row.addStretch()
        top_vl.addLayout(top_title_row)

        top_sep = QFrame()
        top_sep.setFrameShape(QFrame.Shape.HLine)
        top_sep.setFixedHeight(1)
        top_sep.setStyleSheet("background:#EDF2F7; border:none;")
        top_vl.addWidget(top_sep)

        tbl_top = QTableWidget(0, 4)
        tbl_top.setHorizontalHeaderLabels(["Mã SP", "Tên sản phẩm", "SL bán", "Doanh thu"])
        tbl_top.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        tbl_top.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        tbl_top.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        tbl_top.setAlternatingRowColors(True)
        tbl_top.verticalHeader().setVisible(False)
        tbl_top.setStyleSheet(
            "QTableWidget { border:none; border-radius:0; background:transparent; }"
        )
        top_vl.addWidget(tbl_top)
        row3.addWidget(top_panel, 5)

        self._rpt_bar_panel = QFrame()
        self._rpt_bar_panel.setStyleSheet(
            "QFrame { background:white; border-radius:12px; border:1px solid #E2E8F0; }"
        )
        self._rpt_bar_vl = QVBoxLayout(self._rpt_bar_panel)
        self._rpt_bar_vl.setContentsMargins(16, 12, 16, 12)
        self._rpt_bar_vl.setSpacing(8)
        self._lbl_bar_t = QLabel("📊  Biểu đồ top sản phẩm")
        self._lbl_bar_t.setStyleSheet(
            "font-size:13px; font-weight:700; color:#2D3748; border:none; background:transparent;"
        )
        self._rpt_bar_vl.addWidget(self._lbl_bar_t)

        bar_sep = QFrame()
        bar_sep.setFrameShape(QFrame.Shape.HLine)
        bar_sep.setFixedHeight(1)
        bar_sep.setStyleSheet("background:#EDF2F7; border:none;")
        self._rpt_bar_vl.addWidget(bar_sep)

        row3.addWidget(self._rpt_bar_panel, 5)
        main_lay.addLayout(row3)

        scroll.setWidget(content)
        outer_lay.addWidget(scroll, 1)

        # ── Hàm load dữ liệu ───────────────────────────────────
        def load_report():
            start = date_from.date().toString("yyyy-MM-dd")
            end   = date_to.date().toString("yyyy-MM-dd")

            summary = reports.revenue_by_period(start, end)
            kpi_refs["revenue"][0].setText(format_currency(summary["revenue"]))
            kpi_refs["refund"][0].setText(format_currency(summary["total_refund"]))
            kpi_refs["cost"][0].setText(format_currency(summary["cost"]))

            lbl_p, _ = kpi_refs["profit"]
            lbl_p.setText(format_currency(summary["profit"]))
            profit_color = "#27AE60" if summary["profit"] >= 0 else "#E74C3C"
            lbl_p.setStyleSheet(
                f"font-size:20px; font-weight:800; background:transparent;"
                f"border:none; color:{profit_color};"
            )

            top_data = reports.top_products(10, start, end)
            tbl_top.setRowCount(len(top_data))
            for i, r in enumerate(top_data):
                tbl_top.setItem(i, 0, QTableWidgetItem(r["code"]))
                tbl_top.setItem(i, 1, QTableWidgetItem(r["name"]))
                tbl_top.setItem(i, 2, QTableWidgetItem(str(r["total_qty"])))
                tbl_top.setItem(i, 3, QTableWidgetItem(format_currency(r["total_revenue"])))

            if MATPLOTLIB_AVAILABLE:
                for i in reversed(range(self._rpt_chart_vl.count())):
                    item = self._rpt_chart_vl.itemAt(i)
                    if item and item.widget() and item.widget() is not self._lbl_chart_t:
                        item.widget().setParent(None)

                day_data = reports.revenue_by_day(start, end)
                if day_data:
                    canvas = charts.revenue_line_chart(day_data)
                    if canvas:
                        self._rpt_chart_vl.addWidget(canvas)

                for i in reversed(range(self._rpt_bar_vl.count())):
                    item = self._rpt_bar_vl.itemAt(i)
                    if item and item.widget() and item.widget() is not self._lbl_bar_t:
                        item.widget().setParent(None)

                if top_data:
                    canvas2 = charts.top_products_bar_chart(top_data)
                    if canvas2:
                        self._rpt_bar_vl.addWidget(canvas2)
                    self._rpt_bar_panel.setVisible(True)
                else:
                    self._rpt_bar_panel.setVisible(False)
            else:
                self._rpt_chart_panel.setVisible(False)
                self._rpt_bar_panel.setVisible(False)

        # ── Auto-refresh 5 giây + đếm ngược ───────────────────
        self._report_countdown = 5

        def _tick():
            self._report_countdown -= 1
            
            if self._report_countdown <= 0:
                self._report_countdown = 5
                load_report()

        self._report_timer = QTimer(outer)
        self._report_timer.setInterval(1_000)   # tick mỗi 1 giây
        self._report_timer.timeout.connect(_tick)
        self._report_timer.start()
        outer.destroyed.connect(self._report_timer.stop)

        load_report()

        # ── Xuất Excel ─────────────────────────────────────────
        def _export_excel():
            from PyQt6.QtWidgets import QFileDialog, QMessageBox
            import os
            from analysis.excel_exporter import export_excel

            start = date_from.date().toString("yyyy-MM-dd")
            end   = date_to.date().toString("yyyy-MM-dd")

            default_name = f"BaoCao_{start}_{end}.xlsx"
            save_path, _ = QFileDialog.getSaveFileName(
                outer, "Lưu file Excel", default_name,
                "Excel Files (*.xlsx)"
            )
            if not save_path:
                return

            try:
                btn_excel.setEnabled(False)
                btn_excel.setText("⏳  Đang xuất...")
                path = export_excel(start, end, save_path)
                btn_excel.setEnabled(True)
                btn_excel.setText("📥  Xuất Excel")

                reply = QMessageBox.information(
                    outer, "Xuất thành công",
                    f"Đã lưu file:\n{path}\n\nMở file ngay?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                )
                if reply == QMessageBox.StandardButton.Yes:
                    import subprocess, sys
                    if sys.platform == "win32":
                        os.startfile(path)
                    elif sys.platform == "darwin":
                        subprocess.call(["open", path])
                    else:
                        subprocess.call(["xdg-open", path])
            except Exception as e:
                btn_excel.setEnabled(True)
                btn_excel.setText("📥  Xuất Excel")
                QMessageBox.critical(outer, "Lỗi xuất Excel",
                                    f"Không thể xuất file:\n{str(e)}")

        btn_excel.clicked.connect(_export_excel)
        return outer

    # ── Người Dùng ───────────────────────────────────────────
    def _build_user_tab(self) -> QWidget:
        from PyQt6.QtWidgets import (QVBoxLayout, QHBoxLayout, QTableWidget,
                                      QTableWidgetItem, QPushButton, QLabel,
                                      QDialog, QFormLayout, QLineEdit, QComboBox,
                                      QMessageBox, QHeaderView)
        from PyQt6.QtGui import QColor
        from modules.auth import auth

        widget = QWidget()
        layout = QVBoxLayout(widget)

        toolbar = QHBoxLayout()
        btn_add    = QPushButton("➕ Thêm người dùng")
        btn_add.setStyleSheet("background-color:#27AE60;color:white;font-weight:bold;padding:6px 14px;border-radius:5px;border:none;")
        btn_edit   = QPushButton("✏️ Sửa thông tin")
        btn_edit.setStyleSheet("background-color:#2980B9;color:white;font-weight:bold;padding:6px 14px;border-radius:5px;border:none;")
        btn_pwd    = QPushButton("🔑 Đổi mật khẩu")
        btn_pwd.setStyleSheet("background-color:#2980B9;color:white;font-weight:bold;padding:6px 14px;border-radius:5px;border:none;")
        btn_role   = QPushButton("🛡️ Phân quyền")
        btn_role.setStyleSheet("background-color:#2980B9;color:white;font-weight:bold;padding:6px 14px;border-radius:5px;border:none;")
        btn_toggle = QPushButton("🔒 Khóa / Mở khóa")
        btn_toggle.setStyleSheet("background-color:#E74C3C;color:white;font-weight:bold;padding:6px 14px;border-radius:5px;border:none;")
        for b in [btn_add, btn_edit, btn_pwd, btn_role, btn_toggle]:
            toolbar.addWidget(b)
        toolbar.addStretch()
        layout.addLayout(toolbar)

        tbl = QTableWidget(0, 5)
        tbl.setHorizontalHeaderLabels(["Tên đăng nhập", "Họ tên", "Vai trò", "Trạng thái", "Ngày tạo"])
        tbl.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        tbl.setColumnWidth(1, 200)
        tbl.setColumnWidth(2, 100)
        tbl.setColumnWidth(3, 150)
        tbl.setColumnWidth(4, 150)
        tbl.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        tbl.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        layout.addWidget(tbl)
        layout.addWidget(QLabel("💡 Tài khoản bị khóa không thể đăng nhập nhưng dữ liệu vẫn được giữ nguyên."))

        _users = []

        def load_users():
            nonlocal _users
            _users = auth.get_all_users()
            tbl.setRowCount(len(_users))
            for i, u in enumerate(_users):
                vals = [u.username, u.full_name, u.role,
                        "✅ Hoạt động" if u.is_active else "🔒 Đã khóa", u.created_at]
                for j, v in enumerate(vals):
                    cell = QTableWidgetItem(str(v))
                    if not u.is_active:
                        cell.setForeground(QColor("#999999"))
                    tbl.setItem(i, j, cell)

        def _sel():
            row = tbl.currentRow()
            if row < 0 or row >= len(_users):
                QMessageBox.warning(widget, "Thông báo", "Vui lòng chọn người dùng.")
                return None
            return _users[row]

        def add_user():
            dlg = QDialog(widget); dlg.setWindowTitle("Thêm người dùng"); dlg.setMinimumWidth(360)
            fl = QFormLayout(dlg); fl.setSpacing(10)
            txt_u = QLineEdit(); txt_n = QLineEdit()
            txt_p = QLineEdit(); txt_p.setEchoMode(QLineEdit.EchoMode.Password)
            txt_p2 = QLineEdit(); txt_p2.setEchoMode(QLineEdit.EchoMode.Password)
            txt_p.setPlaceholderText("Ít nhất 6 ký tự"); txt_p2.setPlaceholderText("Nhập lại mật khẩu")
            cmb = QComboBox(); cmb.addItems(["staff", "admin"])
            for lbl, w in [("Tên đăng nhập *", txt_u), ("Họ tên *", txt_n),
                            ("Mật khẩu *", txt_p), ("Nhập lại MK *", txt_p2), ("Vai trò", cmb)]:
                fl.addRow(lbl, w)
            lbl_err = QLabel(""); lbl_err.setStyleSheet("color:red;font-size:11px;")
            fl.addRow(lbl_err)
            btns = QHBoxLayout()
            b_s = QPushButton("💾 Lưu"); b_c = QPushButton("Hủy")
            b_s.setStyleSheet("background-color:#27AE60;color:white;font-weight:bold;padding:7px 18px;border-radius:5px;border:none;")
            b_c.setStyleSheet("background-color:#7F8C8D;color:white;font-weight:500;padding:7px 14px;border-radius:5px;border:none;")
            b_c.clicked.connect(dlg.reject); btns.addWidget(b_s); btns.addWidget(b_c)
            fl.addRow(btns)
            def save():
                if not txt_u.text().strip() or not txt_n.text().strip():
                    lbl_err.setText("Tên đăng nhập và họ tên không được để trống."); return
                if len(txt_p.text()) < 6: lbl_err.setText("Mật khẩu ít nhất 6 ký tự."); return
                if txt_p.text() != txt_p2.text(): lbl_err.setText("Mật khẩu nhập lại không khớp."); return
                try:
                    auth.add_user(txt_u.text().strip(), txt_p.text(), txt_n.text().strip(), cmb.currentText())
                    load_users(); dlg.accept()
                    QMessageBox.information(widget, "Thành công", "Đã thêm người dùng mới.")
                except Exception as e: lbl_err.setText(str(e))
            b_s.clicked.connect(save); dlg.exec()

        def edit_user():
            u = _sel()
            if not u: return
            dlg = QDialog(widget); dlg.setWindowTitle(f"Sửa — {u.username}"); dlg.setMinimumWidth(360)
            fl = QFormLayout(dlg); fl.setSpacing(10)
            lbl_u = QLabel(u.username); lbl_u.setStyleSheet("font-weight:bold;")
            txt_n = QLineEdit(u.full_name)
            fl.addRow("Tên đăng nhập:", lbl_u); fl.addRow("Họ tên *", txt_n)
            lbl_err = QLabel(""); lbl_err.setStyleSheet("color:red;font-size:11px;")
            fl.addRow(lbl_err)
            btns = QHBoxLayout()
            b_s = QPushButton("💾 Lưu"); b_c = QPushButton("Hủy")
            b_s.setStyleSheet("background-color:#27AE60;color:white;font-weight:bold;padding:7px 18px;border-radius:5px;border:none;")
            b_c.setStyleSheet("background-color:#7F8C8D;color:white;font-weight:500;padding:7px 14px;border-radius:5px;border:none;")
            b_c.clicked.connect(dlg.reject); btns.addWidget(b_s); btns.addWidget(b_c)
            fl.addRow(btns)
            def save():
                if not txt_n.text().strip(): lbl_err.setText("Họ tên không được để trống."); return
                from database.db_manager import db
                db.execute("UPDATE users SET full_name=? WHERE id=?", (txt_n.text().strip(), u.id))
                load_users(); dlg.accept()
                QMessageBox.information(widget, "Thành công", "Đã cập nhật thông tin.")
            b_s.clicked.connect(save); dlg.exec()

        def change_password():
            u = _sel()
            if not u: return
            cur = auth.get_current_user()
            dlg = QDialog(widget); dlg.setWindowTitle(f"Đổi mật khẩu — {u.username}"); dlg.setMinimumWidth(360)
            fl = QFormLayout(dlg); fl.setSpacing(10)
            txt_old = None
            if cur and cur.id == u.id:
                txt_old = QLineEdit(); txt_old.setEchoMode(QLineEdit.EchoMode.Password)
                fl.addRow("Mật khẩu cũ *", txt_old)
            txt_new = QLineEdit(); txt_new.setEchoMode(QLineEdit.EchoMode.Password)
            txt_new2 = QLineEdit(); txt_new2.setEchoMode(QLineEdit.EchoMode.Password)
            txt_new.setPlaceholderText("Ít nhất 6 ký tự"); txt_new2.setPlaceholderText("Nhập lại mật khẩu mới")
            fl.addRow("Mật khẩu mới *", txt_new); fl.addRow("Nhập lại MK *", txt_new2)
            lbl_err = QLabel(""); lbl_err.setStyleSheet("color:red;font-size:11px;")
            fl.addRow(lbl_err)
            btns = QHBoxLayout()
            b_s = QPushButton("💾 Đổi mật khẩu"); b_c = QPushButton("Hủy")
            b_c.clicked.connect(dlg.reject); btns.addWidget(b_s); btns.addWidget(b_c)
            fl.addRow(btns)
            def save():
                if len(txt_new.text()) < 6: lbl_err.setText("Mật khẩu mới ít nhất 6 ký tự."); return
                if txt_new.text() != txt_new2.text(): lbl_err.setText("Mật khẩu nhập lại không khớp."); return
                try:
                    if txt_old: auth.change_password(u.id, txt_old.text(), txt_new.text())
                    else:       auth.admin_reset_password(u.id, txt_new.text())
                    dlg.accept()
                    QMessageBox.information(widget, "Thành công", "Đã đổi mật khẩu thành công.")
                except Exception as e: lbl_err.setText(str(e))
            b_s.clicked.connect(save); dlg.exec()

        def change_role():
            u = _sel()
            if not u: return
            cur = auth.get_current_user()
            if cur and cur.id == u.id:
                QMessageBox.warning(widget, "Không cho phép", "Không thể tự thay đổi quyền của chính mình.")
                return
            dlg = QDialog(widget); dlg.setWindowTitle(f"Phân quyền — {u.username}"); dlg.setMinimumWidth(300)
            fl = QFormLayout(dlg); fl.setSpacing(10)
            cmb = QComboBox(); cmb.addItems(["staff", "admin"]); cmb.setCurrentText(u.role)
            fl.addRow("Tên đăng nhập:", QLabel(u.username))
            fl.addRow("Họ tên:", QLabel(u.full_name))
            fl.addRow("Vai trò mới:", cmb)
            lbl_desc = QLabel(""); lbl_desc.setStyleSheet("color:gray;font-size:11px;"); lbl_desc.setWordWrap(True)
            fl.addRow(lbl_desc)
            def on_role(t):
                lbl_desc.setText("Admin: xem báo cáo, quản lý sản phẩm, giá nhập, người dùng." if t == "admin"
                                  else "Staff: tạo đơn hàng, quản lý kho, khách hàng.")
            cmb.currentTextChanged.connect(on_role); on_role(cmb.currentText())
            btns = QHBoxLayout()
            b_s = QPushButton("💾 Lưu"); b_c = QPushButton("Hủy")
            b_s.setStyleSheet("background-color:#27AE60;color:white;font-weight:bold;padding:7px 18px;border-radius:5px;border:none;")
            b_c.setStyleSheet("background-color:#7F8C8D;color:white;font-weight:500;padding:7px 14px;border-radius:5px;border:none;")
            b_c.clicked.connect(dlg.reject); btns.addWidget(b_s); btns.addWidget(b_c)
            fl.addRow(btns)
            def save():
                auth.update_role(u.id, cmb.currentText()); load_users(); dlg.accept()
                QMessageBox.information(widget, "Thành công", f"Đã cập nhật vai trò '{cmb.currentText()}' cho {u.username}.")
            b_s.clicked.connect(save); dlg.exec()

        def toggle_status():
            u = _sel()
            if not u: return
            cur = auth.get_current_user()
            if cur and cur.id == u.id:
                QMessageBox.warning(widget, "Không cho phép", "Không thể tự khóa tài khoản của chính mình.")
                return
            action = "Mở khóa" if not u.is_active else "Khóa"
            if QMessageBox.question(widget, f"Xác nhận {action}", f"{action} tài khoản '{u.username}'?",
                                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                                    ) == QMessageBox.StandardButton.Yes:
                auth.toggle_user_status(u.id); load_users()

        btn_add.clicked.connect(add_user)
        btn_edit.clicked.connect(edit_user)
        btn_pwd.clicked.connect(change_password)
        btn_role.clicked.connect(change_role)
        btn_toggle.clicked.connect(toggle_status)
        tbl.doubleClicked.connect(edit_user)
        load_users()
        return widget

    def _refresh_related(self, *widget_names):
        mapping = {
            "sales":     getattr(self, "_sales_widget", None),
            "products":  getattr(self, "_products_widget", None),
            "inventory": getattr(self, "_inventory_widget", None),
            "returns":   getattr(self, "_returns_widget", None),
        }
        for name in widget_names:
            w = mapping.get(name)
            if w is not None and hasattr(w, "load_data"):
                w.load_data()

        # ← THÊM: reload khách hàng khi có "partners"
        if "partners" in widget_names:
            partners = getattr(self, "_partners_widget", None)
            if partners and hasattr(partners, "_reload_customers"):
                partners._reload_customers()

    def _logout(self):
        reply = QMessageBox.question(
            self, "Đăng xuất", "Bạn có chắc muốn đăng xuất?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            auth.logout()
            self.close()
            _start_app()

    def _apply_style(self):
        self.setStyleSheet("""
            QMainWindow, QWidget {
                background-color: #F4F6FA;
                font-family: "Segoe UI", Arial, sans-serif;
            }
            QTableWidget {
                background: white;
                gridline-color: #EDF2F7;
                border: 1px solid #E2E8F0;
                border-radius: 8px;
                selection-background-color: #C8EFE6;
                selection-color: #1A202C;
                alternate-background-color: #F8FAFB;
            }
            QTableWidget::item { padding: 4px 8px; }
            QHeaderView::section {
                background: #2C3E50;
                color: #ECF0F1;
                font-weight: 600;
                font-size: 12px;
                padding: 8px 10px;
                border: none;
                border-right: 1px solid #1A252F;
            }
            QHeaderView::section:last { border-right: none; }
            QPushButton {
                padding: 7px 16px;
                border-radius: 6px;
                background: #ECF0F1;
                border: 1px solid #BDC3C7;
                color: #2C3E50;
                font-size: 12px;
            }
            QPushButton:hover  { background: #D5DBDB; border-color: #95A5A6; }
            QPushButton:pressed { background: #BDC3C7; }
            QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit {
                padding: 6px 10px;
                border: 1.5px solid #BDC3C7;
                border-radius: 6px;
                background: white;
                font-size: 12px;
                color: #2C3E50;
            }
            QLineEdit:focus, QComboBox:focus, QSpinBox:focus,
            QDoubleSpinBox:focus, QDateEdit:focus {
                border-color: #2980B9;
                background: #EBF5FB;
            }
            QGroupBox {
                font-weight: 600;
                border: 1.5px solid #E2E8F0;
                border-radius: 8px;
                margin-top: 10px;
                padding-top: 12px;
                background: white;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 6px;
                color: #2980B9;
                font-size: 12px;
            }
            QTabWidget::pane {
                border: 1px solid #E2E8F0;
                background: white;
                border-radius: 0 8px 8px 8px;
            }
            QTabBar::tab {
                padding: 8px 16px;
                font-size: 12px;
                color: #4A5568;
                background: #EDF2F7;
                border: 1px solid #CBD5E0;
                border-bottom: none;
                border-radius: 6px 6px 0 0;
                margin-right: 2px;
            }
            QTabBar::tab:selected { background: white; color: #2C3E50; font-weight: 700; }
            QTabBar::tab:hover:!selected { background: #E2ECF5; }
            QStatusBar {
                background: #2C3E50;
                color: #95A5A6;
                font-size: 11px;
                padding: 2px 8px;
            }
            QScrollBar:vertical { width: 8px; background: transparent; }
            QScrollBar::handle:vertical { background: #BDC3C7; border-radius: 4px; min-height: 30px; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
        """)


# ─────────────────────────────────────────────────────────────
#  APPLICATION ENTRY POINT
# ─────────────────────────────────────────────────────────────
_app = None


def _start_app():
    global _app
    login = LoginDialog()
    if login.exec() == QDialog.DialogCode.Accepted:
        main_win = MainWindow()
        main_win.show()
        _app._main_win = main_win
    else:
        if _app:
            _app.quit()


def main():
    global _app
    _app = QApplication(sys.argv)
    _app.setApplicationName(APP_NAME)
    _app.setApplicationVersion(APP_VERSION)
    _app.setFont(QFont("Segoe UI", 10))
    _start_app()
    sys.exit(_app.exec())


if __name__ == "__main__":
    main()