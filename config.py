"""
config.py
File cấu hình chung của toàn bộ ứng dụng
"""

import os

# ===== ĐƯỜNG DẪN HỆ THỐNG =====
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_PATH = os.path.join(BASE_DIR, "database", "doigiaDung.db")
SCHEMA_PATH = os.path.join(BASE_DIR, "database", "schema.sql")
UI_DIR = os.path.join(BASE_DIR, "ui", "forms")
ASSETS_DIR = os.path.join(BASE_DIR, "ui", "assets")

# ===== CẤU HÌNH ỨNG DỤNG =====
APP_NAME = "Đại Lý Kinh Doanh Đồ Gia Dụng"
APP_VERSION = "1.0.0"
APP_ICON = os.path.join(ASSETS_DIR, "icon.png")

# ===== PHÂN QUYỀN =====
ROLE_ADMIN = "admin"
ROLE_STAFF = "staff"

PERMISSIONS = {
    ROLE_ADMIN: [
        "view_reports", "manage_products", "manage_customers",
        "manage_suppliers", "manage_orders", "manage_inventory",
        "manage_users", "view_price_import"
    ],
    ROLE_STAFF: [
        "manage_customers", "manage_orders", "manage_inventory"
    ]
}

# ===== CẢNH BÁO TỒN KHO =====
LOW_STOCK_THRESHOLD = 10

# ===== TRẠNG THÁI ĐƠN HÀNG =====
ORDER_STATUS_CONFIRMED = "Confirmed"   # Chờ thanh toán
ORDER_STATUS_COMPLETED = "Completed"   # Đã thanh toán
ORDER_STATUS_CANCELLED = "Cancelled"   # Đã hủy

# Giữ lại để tương thích với order_service (xử lý đơn Pending cũ trong DB)
ORDER_STATUS_PENDING = "Pending"

# Map hiển thị trên giao diện
ORDER_STATUSES = {
    ORDER_STATUS_CONFIRMED: "Chờ thanh toán",
    ORDER_STATUS_COMPLETED: "Hoàn thành",
    ORDER_STATUS_CANCELLED: "Đã hủy",
    ORDER_STATUS_PENDING:   "Chưa xác nhận (cũ)",
}

# Màu sắc
ORDER_STATUS_COLORS = {
    ORDER_STATUS_CONFIRMED: "#3498DB",   # Xanh dương
    ORDER_STATUS_COMPLETED: "#27AE60",   # Xanh lá
    ORDER_STATUS_CANCELLED: "#E74C3C",   # Đỏ
    ORDER_STATUS_PENDING:   "#F39C12",   # Cam (dữ liệu cũ)
}

# ===== ĐỊNH DẠNG =====
DATE_FORMAT = "%d/%m/%Y"
DATETIME_FORMAT = "%d/%m/%Y %H:%M:%S"
CURRENCY = "VNĐ"

# ===== HIỆU NĂNG =====
MAX_SEARCH_RESULTS = 500
QUERY_TIMEOUT = 2