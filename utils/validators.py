"""
utils/validators.py  — ĐÃ SỬA
====================================
Thay đổi:
  - validate_phone: đổi return type thành tuple[bool, str] NHẤT QUÁN
    (trước đây trả bool ở một số chỗ, tuple ở chỗ khác → gây lỗi check)
  - SĐT hợp lệ: đúng 10 chữ số, bắt đầu 0, đầu số hợp lệ (03x,05x,07x,08x,09x)
    HOẶC dạng +84 (11 ký tự)
  - Thêm thông báo lỗi rõ hơn: chỉ rõ "phải đúng 10 chữ số"
"""
import re


def validate_phone(phone: str) -> tuple[bool, str]:
    """
    Hợp lệ:
      - 10 chữ số, bắt đầu bằng 0, đầu số 03x/05x/07x/08x/09x
      - Hoặc dạng +84xxxxxxxxx (10 chữ số sau +84, không có 0 đầu)
    Trả về (True, "") nếu hợp lệ, (False, thông báo lỗi) nếu không.
    """
    phone = phone.strip()
    if not phone:
        return False, "Số điện thoại không được để trống."
    # Chỉ chứa chữ số và dấu +
    if not re.match(r'^[\d+]+$', phone):
        return False, "Số điện thoại chỉ được chứa chữ số."
    # Dạng 0xxxxxxxxx — đúng 10 chữ số
    if re.match(r'^0[3-9]\d{8}$', phone):
        return True, ""
    # Dạng +84xxxxxxxxx — đúng 11 ký tự
    if re.match(r'^\+84[3-9]\d{8}$', phone):
        return True, ""
    # Phân tích lỗi cụ thể để hiện thông báo rõ
    digits = re.sub(r'\D', '', phone)
    if len(digits) < 10:
        return False, f"Số điện thoại phải đủ 10 chữ số (hiện có {len(digits)} số)."
    if len(digits) > 10:
        return False, f"Số điện thoại chỉ được 10 chữ số (hiện có {len(digits)} số)."
    return False, "Số điện thoại không hợp lệ. VD đúng: 0901234567"


def validate_email(email: str) -> tuple[bool, str]:
    if not email:
        return True, ""   # Email không bắt buộc
    pattern = r"^[\w\.\-]+@[\w\.\-]+\.\w{2,}$"
    if not re.match(pattern, email):
        return False, "Email không hợp lệ. VD: example@gmail.com"
    return True, ""


def validate_price(price_str: str) -> tuple[bool, str]:
    try:
        price = float(price_str.replace(".", "").replace(",", "."))
        if price < 0:
            return False, "Giá không được âm."
        return True, ""
    except ValueError:
        return False, "Giá không hợp lệ (chỉ nhập số)."


def validate_quantity(qty_str: str) -> tuple[bool, str]:
    try:
        qty = int(qty_str)
        if qty <= 0:
            return False, "Số lượng phải lớn hơn 0."
        return True, ""
    except ValueError:
        return False, "Số lượng không hợp lệ (chỉ nhập số nguyên)."


def validate_required(value: str, field_name: str) -> tuple[bool, str]:
    if not value or not value.strip():
        return False, f"{field_name} không được để trống."
    return True, ""


def validate_product_code(code: str) -> tuple[bool, str]:
    code = code.strip()
    if not code:
        return False, "Mã sản phẩm không được để trống."
    if not re.match(r"^[A-Za-z0-9_\-]{2,20}$", code):
        return False, "Mã sản phẩm chỉ chứa chữ, số, _ hoặc - (2-20 ký tự)."
    return True, ""


def validate_username(username: str) -> tuple[bool, str]:
    if not username or len(username) < 3:
        return False, "Tên đăng nhập ít nhất 3 ký tự."
    if not re.match(r"^[a-zA-Z0-9_]+$", username):
        return False, "Tên đăng nhập chỉ chứa chữ, số và dấu gạch dưới."
    return True, ""


def validate_password(password: str) -> tuple[bool, str]:
    if not password or len(password) < 6:
        return False, "Mật khẩu ít nhất 6 ký tự."
    return True, ""