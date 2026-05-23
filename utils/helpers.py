"""
utils/helpers.py
Tiện ích định dạng tiền tệ, ngày tháng, và các hàm hỗ trợ chung.
"""
from datetime import datetime
from config import DATE_FORMAT, DATETIME_FORMAT


def format_currency(amount: float) -> str:
    """Định dạng tiền tệ VNĐ: 1.200.000 đ"""
    return f"{amount:,.0f} đ".replace(",", ".")


def format_number(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def format_date(dt_str: str) -> str:
    """Chuyển chuỗi datetime ISO sang định dạng dd/mm/yyyy."""
    if not dt_str:
        return ""
    try:
        dt = datetime.fromisoformat(dt_str)
        return dt.strftime(DATE_FORMAT)
    except Exception:
        return dt_str


def format_datetime(dt_str: str) -> str:
    if not dt_str:
        return ""
    try:
        dt = datetime.fromisoformat(dt_str)
        return dt.strftime(DATETIME_FORMAT)
    except Exception:
        return dt_str


def today_str() -> str:
    return datetime.now().strftime(DATE_FORMAT)


def now_str() -> str:
    return datetime.now().strftime(DATETIME_FORMAT)


def parse_amount(text: str) -> float:
    """Chuyển chuỗi '1.200.000' hoặc '1200000' thành float."""
    try:
        cleaned = text.replace(".", "").replace(",", ".").replace("đ", "").strip()
        return float(cleaned)
    except Exception:
        return 0.0


def status_label(status: str) -> str:
    labels = {
        "Pending": "Chưa thanh toán",
        "Confirmed": "Chưa thanh toán",
        "Completed": "Hoàn thành",
        "Cancelled": "Đã hủy",
    }
    # Fallback rõ ràng: không để lộ tên tiếng Anh ra giao diện
    return labels.get(status, f"[{status}]" if status else "Không rõ")


def status_color(status: str) -> str:
    colors = {
        "Pending": "#F39C12",
        "Confirmed": "#F39C12",
        "Completed": "#27AE60",
        "Cancelled": "#E74C3C",
    }
    return colors.get(status, "#7F8C8D")