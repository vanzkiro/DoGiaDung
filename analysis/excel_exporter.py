"""
analysis/excel_exporter.py
Xuất báo cáo ra file Excel (.xlsx) — 4 sheet:
  1. Tổng Quan   — KPI + biểu đồ doanh thu theo ngày (dạng bảng)
  2. Đơn Hàng    — chi tiết từng đơn trong kỳ
  3. Top Sản Phẩm— top 20 sản phẩm bán chạy
  4. Tồn Kho     — toàn bộ sản phẩm đang active

Fixes:
  - Tổng Quan: KPI card col_span mở rộng lên 8 để bao phủ đúng 4 card
  - Top SP chart: thêm numFmt cho trục X tránh số chi chít
  - Top SP chart: rút ngắn tên SP trên trục để không bị chồng chéo
"""

import os
from datetime import datetime
from openpyxl import Workbook
from openpyxl.styles import (
    Font, PatternFill, Alignment, Border, Side, numbers
)
from openpyxl.utils import get_column_letter
from openpyxl.chart import BarChart, Reference
from openpyxl.chart.series import DataPoint

from analysis.reports import reports
from database.db_manager import db
from utils.helpers import format_currency
from config import APP_NAME, LOW_STOCK_THRESHOLD


# ── Màu sắc ──────────────────────────────────────────────────────────────────
_C_HEADER_FILL  = "2980B9"
_C_TITLE_FILL   = "1A252F"
_C_KPI_FILL     = "EBF5FB"
_C_ALT_FILL     = "F4F8FD"
_C_GREEN_FILL   = "EAFAF1"
_C_RED_FILL     = "FDEDEC"
_C_WARN_FILL    = "FEF9E7"
_C_WHITE        = "FFFFFF"

_FONT_MAIN  = "Arial"
_FONT_SIZE  = 10


def _side(style="thin", color="CCCCCC"):
    return Side(style=style, color=color)


def _border(all_sides=True, color="CCCCCC"):
    s = _side(color=color)
    if all_sides:
        return Border(left=s, right=s, top=s, bottom=s)
    return Border(bottom=_side(color=color))


def _header_font(size=10, white=True):
    return Font(name=_FONT_MAIN, bold=True, size=size,
                color=_C_WHITE if white else "1A252F")


def _cell_font(bold=False, size=10, color="000000"):
    return Font(name=_FONT_MAIN, bold=bold, size=size, color=color)


def _fill(hex_color):
    return PatternFill("solid", start_color=hex_color, fgColor=hex_color)


def _set_col_widths(ws, widths: dict):
    for col_letter, width in widths.items():
        ws.column_dimensions[col_letter].width = width


def _write_sheet_title(ws, title: str, period: str, col_span: int):
    ws.merge_cells(start_row=1, start_column=1,
                   end_row=1, end_column=col_span)
    c = ws.cell(1, 1, title)
    c.font  = Font(name=_FONT_MAIN, bold=True, size=13, color=_C_WHITE)
    c.fill  = _fill(_C_TITLE_FILL)
    c.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 28

    ws.merge_cells(start_row=2, start_column=1,
                   end_row=2, end_column=col_span)
    c2 = ws.cell(2, 1, period)
    c2.font  = Font(name=_FONT_MAIN, size=9, color="666666")
    c2.fill  = _fill("F0F4F8")
    c2.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[2].height = 18


def _write_col_headers(ws, row: int, headers: list, fill_color=_C_HEADER_FILL):
    for col, h in enumerate(headers, 1):
        c = ws.cell(row, col, h)
        c.font      = _header_font()
        c.fill      = _fill(fill_color)
        c.alignment = Alignment(horizontal="center", vertical="center",
                                wrap_text=True)
        c.border    = _border(color="1A6FA0")
    ws.row_dimensions[row].height = 22


def _money_fmt():
    return '#,##0 "đ"'


def _auto_filter(ws, header_row: int, col_count: int):
    col_end = get_column_letter(col_count)
    ws.auto_filter.ref = f"A{header_row}:{col_end}{header_row}"


# ─────────────────────────────────────────────────────────────────────────────
# SHEET 1 — Tổng Quan
# FIX: col_span nâng lên 8 để tiêu đề bao phủ đúng 4 KPI card (cột 1–8)
# ─────────────────────────────────────────────────────────────────────────────

def _build_overview(wb: Workbook, start_date: str, end_date: str, period_label: str):
    ws = wb.create_sheet("📊 Tổng Quan")
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = "A5"

    summary   = reports.revenue_by_period(start_date, end_date)
    daily     = reports.revenue_by_day(start_date, end_date)
    top_custs = reports.top_customers(5)

    # FIX: col_span = 8 (bao phủ 4 card × 2 cột mỗi card)
    _write_sheet_title(ws, f"{APP_NAME} — Báo Cáo Tổng Quan", period_label, 8)

    # ── 4 KPI card ───────────────────────────────────────────────────────────
    kpi_items = [
        ("Doanh Thu Thuần", summary["revenue"],      "2980B9", "EBF5FB"),
        ("Tiền Hoàn Trả",  summary["total_refund"],  "E74C3C", "FDEDEC"),
        ("Chi Phí",         summary["cost"],          "E67E22", "FEF9E7"),
        ("Lợi Nhuận",       summary["profit"],
            "27AE60" if summary["profit"] >= 0 else "E74C3C",
            "EAFAF1" if summary["profit"] >= 0 else "FDEDEC"),
    ]

    # 4 card, mỗi card chiếm 2 cột: (1,2), (3,4), (5,6), (7,8)
    kpi_cols = [(1, 2), (3, 4), (5, 6), (7, 8)]
    for (col_s, col_e), (label, value, fc, bc) in zip(kpi_cols, kpi_items):
        # label row
        ws.merge_cells(start_row=4, start_column=col_s,
                       end_row=4,   end_column=col_e)
        lc = ws.cell(4, col_s, label)
        lc.font      = Font(name=_FONT_MAIN, bold=True, size=9, color=fc)
        lc.fill      = _fill(bc)
        lc.alignment = Alignment(horizontal="center")
        lc.border    = _border(color=fc)

        # value rows (5–6 merged)
        ws.merge_cells(start_row=5, start_column=col_s,
                       end_row=6,   end_column=col_e)
        vc = ws.cell(5, col_s)
        if label == "Đơn HT":
            vc.value         = value
            vc.number_format = "#,##0"
        else:
            vc.value         = value
            vc.number_format = _money_fmt()
        vc.font      = Font(name=_FONT_MAIN, bold=True, size=14, color=fc)
        vc.fill      = _fill(bc)
        vc.alignment = Alignment(horizontal="center", vertical="center")
        vc.border    = _border(color=fc)

    ws.row_dimensions[4].height = 18
    ws.row_dimensions[5].height = 30
    ws.row_dimensions[6].height = 14

    # ── Doanh thu theo ngày ───────────────────────────────────────────────────
    START_ROW = 9
    title_cell = ws.cell(START_ROW - 1, 1, "Doanh Thu Theo Ngày")
    title_cell.font = Font(name=_FONT_MAIN, bold=True,
                           size=11, color=_C_TITLE_FILL)

    _write_col_headers(ws, START_ROW, ["Ngày", "Doanh Thu (đ)", "Số Đơn"])

    for i, row in enumerate(daily, 1):
        r = START_ROW + i
        fill = _fill(_C_ALT_FILL) if i % 2 == 0 else _fill(_C_WHITE)

        c0 = ws.cell(r, 1, row["day"])
        c0.font = _cell_font(); c0.fill = fill
        c0.alignment = Alignment(horizontal="center")
        c0.border = _border()

        c1 = ws.cell(r, 2, row["revenue"])
        c1.number_format = _money_fmt()
        c1.font = _cell_font(); c1.fill = fill
        c1.alignment = Alignment(horizontal="right")
        c1.border = _border()

        c2 = ws.cell(r, 3, row["orders"])
        c2.font = _cell_font(); c2.fill = fill
        c2.alignment = Alignment(horizontal="center")
        c2.border = _border()

    # Dòng tổng
    if daily:
        total_row = START_ROW + len(daily) + 1
        ws.merge_cells(start_row=total_row, start_column=1,
                       end_row=total_row, end_column=1)
        tc0 = ws.cell(total_row, 1, "Tổng")
        tc0.font      = _header_font(10, False)
        tc0.fill      = _fill(_C_KPI_FILL)
        tc0.alignment = Alignment(horizontal="center")

        tc1 = ws.cell(total_row, 2,
                      f"=SUM(B{START_ROW+1}:B{START_ROW+len(daily)})")
        tc1.number_format = _money_fmt()
        tc1.font      = _header_font(10, False)
        tc1.fill      = _fill(_C_KPI_FILL)
        tc1.alignment = Alignment(horizontal="right")
        tc1.border    = _border(color=_C_HEADER_FILL)

        tc2 = ws.cell(total_row, 3,
                      f"=SUM(C{START_ROW+1}:C{START_ROW+len(daily)})")
        tc2.font      = _header_font(10, False)
        tc2.fill      = _fill(_C_KPI_FILL)
        tc2.alignment = Alignment(horizontal="center")
        tc2.border    = _border(color=_C_HEADER_FILL)

    # Chart doanh thu theo ngày
    if len(daily) >= 2:
        chart = BarChart()
        chart.type        = "col"
        chart.title       = "Doanh Thu Theo Ngày"
        chart.y_axis.title = "VNĐ"
        chart.x_axis.title = "Ngày"
        chart.style       = 10
        chart.width       = 18
        chart.height      = 10
        # Format trục Y tránh số dài
        chart.y_axis.numFmt = '#,##0'
        chart.y_axis.majorGridlines = None

        data_ref = Reference(ws,
                             min_col=2, min_row=START_ROW,
                             max_col=2, max_row=START_ROW + len(daily))
        cats_ref = Reference(ws,
                             min_col=1, min_row=START_ROW + 1,
                             max_row=START_ROW + len(daily))
        chart.add_data(data_ref, titles_from_data=True)
        chart.set_categories(cats_ref)
        chart.series[0].graphicalProperties.solidFill = "2980B9"
        chart.series[0].graphicalProperties.line.solidFill = "1A6FA0"
        ws.add_chart(chart, "E9")

    # Top 5 khách hàng — đặt từ cột P (16) tránh đè lên biểu đồ
    top_c_row = START_ROW
    tc_col    = 16
    label_cell = ws.cell(top_c_row - 1, tc_col, "Top 5 Khách Hàng")
    label_cell.font = Font(name=_FONT_MAIN, bold=True, size=11,
                           color=_C_TITLE_FILL)

    for ci, h in enumerate(["Khách Hàng", "SĐT", "Số Đơn", "Tổng Chi"]):
        c = ws.cell(top_c_row, tc_col + ci, h)
        c.font      = _header_font()
        c.fill      = _fill("27AE60")
        c.alignment = Alignment(horizontal="center")
        c.border    = _border(color="1E8449")
    ws.row_dimensions[top_c_row].height = 22

    for i, cust in enumerate(top_custs, 1):
        r = top_c_row + i
        fill = _fill(_C_GREEN_FILL) if i % 2 == 0 else _fill(_C_WHITE)
        for ci, val in enumerate([cust["full_name"], cust["phone"] or "—",
                                   cust["order_count"], cust["total_spent"]]):
            c = ws.cell(r, tc_col + ci, val)
            c.font   = _cell_font()
            c.fill   = fill
            c.border = _border()
            if ci == 3:
                c.number_format = _money_fmt()
                c.alignment = Alignment(horizontal="right")
            elif ci in (1, 2):
                c.alignment = Alignment(horizontal="center")

    _set_col_widths(ws, {
        "A": 13, "B": 18, "C": 11,
        "D": 16, "E": 16, "F": 16, "G": 16, "H": 16,
        "P": 22, "Q": 13, "R": 9, "S": 18,
    })


# ─────────────────────────────────────────────────────────────────────────────
# SHEET 2 — Chi Tiết Đơn Hàng
# ─────────────────────────────────────────────────────────────────────────────

def _build_orders(wb: Workbook, start_date: str, end_date: str, period_label: str):
    ws = wb.create_sheet("🧾 Đơn Hàng")
    ws.sheet_view.showGridLines = False

    rows = db.fetch_all(
        """SELECT o.order_code, c.full_name as customer_name, c.phone,
                  o.final_amount, o.status, o.note,
                  o.created_at,
                  SUM(oi.price_import * oi.quantity) as cost
           FROM orders o
           LEFT JOIN customers c ON o.customer_id = c.id
           LEFT JOIN order_items oi ON o.id = oi.order_id
           WHERE date(o.created_at) BETWEEN ? AND ?
           GROUP BY o.id
           ORDER BY o.created_at DESC""",
        (start_date, end_date)
    )

    HEADERS = ["Mã ĐH", "Khách Hàng", "SĐT", "Tổng Tiền (đ)",
               "Chi Phí (đ)", "Lợi Nhuận (đ)", "Trạng Thái", "Ghi Chú", "Ngày Tạo"]
    _write_sheet_title(ws, "Chi Tiết Đơn Hàng", period_label, len(HEADERS))
    _write_col_headers(ws, 3, HEADERS)
    _auto_filter(ws, 3, len(HEADERS))
    ws.freeze_panes = "A4"

    STATUS_VI = {
        "Completed": "Hoàn thành",
        "Cancelled": "Đã hủy",
        "Pending":   "Chưa TT",
        "Confirmed": "Chưa TT",
    }
    STATUS_COLOR = {
        "Completed": ("27AE60", _C_GREEN_FILL),
        "Cancelled": ("E74C3C", _C_RED_FILL),
        "Pending":   ("E67E22", _C_WARN_FILL),
        "Confirmed": ("E67E22", _C_WARN_FILL),
    }

    for i, row in enumerate(rows, 1):
        r = 3 + i
        alt = i % 2 == 0
        base_fill = _fill(_C_ALT_FILL if alt else _C_WHITE)

        profit = (row["final_amount"] or 0) - (row["cost"] or 0)
        status = row["status"] or ""
        fc, sf = STATUS_COLOR.get(status, ("555555", _C_WHITE))

        vals = [
            row["order_code"],
            row["customer_name"] or "Khách lẻ",
            row["phone"] or "—",
            row["final_amount"] or 0,
            row["cost"] or 0,
            profit,
            STATUS_VI.get(status, status),
            row["note"] or "",
            (row["created_at"] or "")[:16].replace("T", " "),
        ]
        fmts = [None, None, None,
                _money_fmt(), _money_fmt(), _money_fmt(),
                None, None, None]

        for ci, (val, fmt) in enumerate(zip(vals, fmts), 1):
            c = ws.cell(r, ci, val)
            c.font   = _cell_font(color="000000")
            c.border = _border()

            if ci == 6:
                c.font = _cell_font(bold=True,
                                    color="27AE60" if profit >= 0 else "E74C3C")
            if ci == 7:
                c.fill = _fill(sf)
                c.font = _cell_font(bold=True, color=fc)
                c.alignment = Alignment(horizontal="center")
            else:
                c.fill = base_fill

            if fmt:
                c.number_format = fmt
                c.alignment = Alignment(horizontal="right")
            elif ci in (1, 3, 7, 9):
                c.alignment = Alignment(horizontal="center")

        ws.row_dimensions[r].height = 18

    _set_col_widths(ws, {
        "A": 16, "B": 22, "C": 13, "D": 16,
        "E": 16, "F": 16, "G": 13, "H": 24, "I": 18,
    })



def _build_top_products(wb: Workbook, start_date: str, end_date: str, period_label: str):
    ws = wb.create_sheet("🏆 Top Sản Phẩm")
    ws.sheet_view.showGridLines = False
    rows = reports.top_products(10, start_date, end_date)

    HEADERS = ["#", "Mã SP", "Tên Sản Phẩm", "SL Bán", "Doanh Thu (đ)", "% Tổng DT"]
    _write_sheet_title(ws, "Top 10 Sản Phẩm Bán Chạy", period_label, len(HEADERS))
    _write_col_headers(ws, 3, HEADERS, fill_color="E67E22")
    ws.freeze_panes = "A4"

    total_rev = sum(r["total_revenue"] for r in rows) or 1

    # Cột Z: nhãn Mã SP cho biểu đồ — đặt xa để không hiện trong vùng nhìn thấy
    ws.cell(3, 26, "Mã SP")
    ws.column_dimensions["Z"].width = 14

    for i, row in enumerate(rows, 1):
        r = 3 + i
        alt = i % 2 == 0
        base_fill = _fill(_C_ALT_FILL if alt else _C_WHITE)
        pct = row["total_revenue"] / total_rev

        for ci, (val, fmt, align) in enumerate([
            (i,                    None,         "center"),
            (row["code"],          None,         "center"),
            (row["name"],          None,         "left"),
            (row["total_qty"],     "#,##0",      "center"),
            (row["total_revenue"], _money_fmt(), "right"),
            (pct,                  "0.0%",       "center"),
        ], 1):
            c = ws.cell(r, ci, val)
            c.font = _cell_font(bold=(ci == 1))
            c.fill = base_fill
            c.border = _border()
            c.alignment = Alignment(horizontal=align)
            if fmt:
                c.number_format = fmt

        # Cột Z: Mã SP làm nhãn trục biểu đồ
        ws.cell(r, 26, row["code"])
        ws.row_dimensions[r].height = 20

    # ── Biểu đồ ──────────────────────────────────────────────────────────────
    if rows:
        n = len(rows)
        chart = BarChart()
        chart.type = "bar"   # ngang
        chart.title = "Top 10 Sản Phẩm — Doanh Thu"
        chart.x_axis.title = "Mã Sản Phẩm"
        chart.y_axis.title = "Doanh Thu"
        chart.style = 10
        chart.width = 22
        chart.height = max(13, n * 1.2)
        chart.legend = None

        # Dữ liệu: chỉ các hàng data, không gồm header
        data_ref = Reference(ws, min_col=5, min_row=4, max_row=3 + n)

        # Nhãn trục Y: Mã SP từ cột Z
        cats_ref = Reference(ws, min_col=26, min_row=4, max_row=3 + n)

        chart.add_data(data_ref, titles_from_data=False)
        chart.set_categories(cats_ref)

        chart.series[0].graphicalProperties.solidFill = "E67E22"
        chart.series[0].graphicalProperties.line.solidFill = "D35400"

        chart.x_axis.numFmt = '#,##0,,"M"'
        chart.x_axis.majorGridlines = None
        chart.y_axis.tickLblPos = "low"

        ws.add_chart(chart, "I4")

    _set_col_widths(ws, {
        "A": 5, "B": 13, "C": 35, "D": 10,
        "E": 18, "F": 13,
        "I": 2,
    })



# ─────────────────────────────────────────────────────────────────────────────
# SHEET 4 — Tồn Kho
# ─────────────────────────────────────────────────────────────────────────────

def _build_inventory(wb: Workbook, period_label: str):
    ws = wb.create_sheet("📦 Tồn Kho")
    ws.sheet_view.showGridLines = False

    inv  = reports.inventory_summary()
    rows = inv["products"]

    HEADERS = ["Mã SP", "Tên Sản Phẩm", "Danh Mục", "Tồn Kho",
               "Giá Nhập (đ)", "Giá Bán (đ)", "Giá Trị Tồn (đ)", "Cảnh Báo"]
    _write_sheet_title(ws, "Báo Cáo Tồn Kho",
                       f"Cập nhật: {period_label}", len(HEADERS))
    _write_col_headers(ws, 3, HEADERS, fill_color="8E44AD")
    _auto_filter(ws, 3, len(HEADERS))
    ws.freeze_panes = "A4"

    for i, row in enumerate(rows, 1):
        r   = 3 + i
        low = (row["stock_qty"] or 0) <= LOW_STOCK_THRESHOLD
        alt = i % 2 == 0

        base_fill = _fill(_C_WARN_FILL if low else (_C_ALT_FILL if alt else _C_WHITE))
        warn_txt  = f"⚠ Tồn thấp (≤{LOW_STOCK_THRESHOLD})" if low else ""

        for ci, (val, fmt, align) in enumerate([
            (row["code"],         None,          "center"),
            (row["name"],         None,          "left"),
            (row["category"] or "—", None,       "center"),
            (row["stock_qty"],    "#,##0",       "center"),
            (row["price_import"], _money_fmt(),  "right"),
            (row["price_sell"],   _money_fmt(),  "right"),
            (row["stock_value"],  _money_fmt(),  "right"),
            (warn_txt,            None,          "center"),
        ], 1):
            c = ws.cell(r, ci, val)
            c.font = _cell_font(
                bold=(ci == 8 and low),
                color="E67E22" if (ci == 8 and low) else "000000"
            )
            c.fill      = base_fill
            c.border    = _border()
            c.alignment = Alignment(horizontal=align)
            if fmt:
                c.number_format = fmt

        ws.row_dimensions[r].height = 18

    # Dòng tổng
    if rows:
        tr = 3 + len(rows) + 1
        ws.merge_cells(start_row=tr, start_column=1, end_row=tr, end_column=3)
        tc0 = ws.cell(tr, 1, "TỔNG GIÁ TRỊ TỒN KHO")
        tc0.font      = _header_font(10, False)
        tc0.fill      = _fill(_C_KPI_FILL)
        tc0.alignment = Alignment(horizontal="center")
        for col in range(1, 4):
            ws.cell(tr, col).border = _border(color=_C_HEADER_FILL)

        tc = ws.cell(tr, 7, f"=SUM(G4:G{3 + len(rows)})")
        tc.number_format = _money_fmt()
        tc.font      = Font(name=_FONT_MAIN, bold=True, size=11, color="2980B9")
        tc.fill      = _fill(_C_KPI_FILL)
        tc.alignment = Alignment(horizontal="right")
        tc.border    = _border(color=_C_HEADER_FILL)

    _set_col_widths(ws, {
        "A": 13, "B": 30, "C": 16, "D": 10,
        "E": 16, "F": 16, "G": 18, "H": 22,
    })


# ─────────────────────────────────────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────────────────────────────────────

def export_excel(start_date: str, end_date: str,
                 save_path: str = None) -> str:
    """
    Xuất báo cáo Excel.
    start_date / end_date: 'YYYY-MM-DD'
    save_path: đường dẫn file đầu ra (nếu None -> tự tạo trong thư mục gốc)
    Trả về đường dẫn file đã lưu.
    """
    from config import BASE_DIR

    period_label = (
        f"Từ {start_date.replace('-', '/')} đến {end_date.replace('-', '/')}"
    )

    if save_path is None:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        save_path = os.path.join(
            BASE_DIR, f"BaoCao_{start_date}_{end_date}_{ts}.xlsx"
        )

    wb = Workbook()
    wb.remove(wb.active)

    _build_overview(wb, start_date, end_date, period_label)
    _build_orders(wb, start_date, end_date, period_label)
    _build_top_products(wb, start_date, end_date, period_label)
    _build_inventory(wb, period_label)

    wb.save(save_path)
    return save_path