"""
analysis/charts.py
Trực quan hóa dữ liệu báo cáo bằng Matplotlib.
Tích hợp vào PyQt6 widget qua FigureCanvasQTAgg.
"""
try:
    import matplotlib
    matplotlib.use("QtAgg")
    import matplotlib.pyplot as plt
    import matplotlib.ticker as mticker
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
    MATPLOTLIB_AVAILABLE = True
except ImportError:
    MATPLOTLIB_AVAILABLE = False

from utils.helpers import format_currency


class ChartWidget:
    """Tạo matplotlib Figure để nhúng vào PyQt6 widget."""

    COLORS = ["#2980B9", "#27AE60", "#E74C3C", "#F39C12",
              "#8E44AD", "#16A085", "#D35400", "#2C3E50"]

    def _new_figure(self, figsize=(9, 4)):
        fig = Figure(figsize=figsize, tight_layout=True)
        fig.patch.set_facecolor("#F5F5F5")
        return fig

    # ------------------------------------------------------------------ #

    def revenue_line_chart(self, data: list[dict]) -> "FigureCanvas | None":
        """Biểu đồ đường doanh thu theo ngày."""
        if not MATPLOTLIB_AVAILABLE or not data:
            return None

        days = [r["day"] for r in data]
        revenues = [r["revenue"] for r in data]

        fig = self._new_figure()
        ax = fig.add_subplot(111)
        ax.plot(days, revenues, marker="o", color=self.COLORS[0], linewidth=2)
        ax.fill_between(range(len(days)), revenues, alpha=0.15, color=self.COLORS[0])
        ax.set_xticks(range(len(days)))
        ax.set_xticklabels(days, rotation=45, ha="right", fontsize=8)
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x/1e6:.1f}tr"))
        ax.set_title("Doanh Thu Theo Ngày", fontsize=13, fontweight="bold")
        ax.set_ylabel("Doanh thu (triệu đồng)")
        ax.grid(axis="y", linestyle="--", alpha=0.5)
        ax.set_facecolor("#FAFAFA")

        return FigureCanvas(fig) if MATPLOTLIB_AVAILABLE else None

    def top_products_bar_chart(self, data: list[dict]) -> "FigureCanvas | None":
        """Biểu đồ Top sản phẩm bán chạy (Dashboard Style)."""

        if not MATPLOTLIB_AVAILABLE or not data:
            return None

        # Chỉ lấy top 5 để gọn dashboard
        data = data[:5]

        names = [
            (r["name"][:22] + "...")
            if len(r["name"]) > 22
            else r["name"]
            for r in data
        ]

        qtys = [r["total_qty"] for r in data]

        fig = self._new_figure(figsize=(7.2, 3.8))

        ax = fig.add_subplot(111)

        # Background
        ax.set_facecolor("#FFFFFF")
        fig.patch.set_facecolor("#FFFFFF")

        # Bar chart
        bars = ax.barh(
            names,
            qtys,
            height=0.55,
            color="#3498DB",
            edgecolor="none"
        )

        # Hiển thị số lượng cuối thanh
        for bar, qty in zip(bars, qtys):
            ax.text(
                bar.get_width() + max(qtys) * 0.02,
                bar.get_y() + bar.get_height() / 2,
                str(qty),
                va="center",
                fontsize=9,
                fontweight="bold",
                color="#2D3748"
            )

        # Title
        ax.set_title(
            "Top Sản Phẩm Bán Chạy",
            fontsize=12,
            fontweight="bold",
            color="#2D3748",
            pad=12
        )

        # Style labels
        ax.tick_params(axis="y", labelsize=9, colors="#4A5568")
        ax.tick_params(axis="x", labelsize=8, colors="#718096")

        # Grid nhẹ
        ax.grid(
            axis="x",
            linestyle="--",
            alpha=0.18
        )

        # Bỏ border xấu
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_visible(False)
        ax.spines["bottom"].set_color("#E2E8F0")

        # Đảo thứ tự top cao nhất lên đầu
        ax.invert_yaxis()

        # Padding phải để số không bị cắt
        ax.set_xlim(0, max(qtys) * 1.18)

        return FigureCanvas(fig)

    def revenue_by_month_bar(self, data: list[dict]) -> "FigureCanvas | None":
        if not MATPLOTLIB_AVAILABLE or not data:
            return None

        months = [f"Tháng {r['month']}" for r in data]
        revenues = [r["revenue"] for r in data]

        fig = self._new_figure()
        ax = fig.add_subplot(111)
        ax.bar(months, revenues, color=self.COLORS[1])
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x/1e6:.1f}tr"))
        ax.set_title("Doanh Thu Theo Tháng", fontsize=13, fontweight="bold")
        ax.set_facecolor("#FAFAFA")

        return FigureCanvas(fig) if MATPLOTLIB_AVAILABLE else None

    def inventory_pie_chart(self, data: list[dict]) -> "FigureCanvas | None":
        """Biểu đồ tròn giá trị tồn kho theo danh mục."""
        if not MATPLOTLIB_AVAILABLE or not data:
            return None

        from collections import defaultdict
        category_value = defaultdict(float)
        for r in data:
            cat = r.get("category") or "Khác"
            category_value[cat] += r.get("stock_value") or 0

        labels = list(category_value.keys())
        values = list(category_value.values())

        fig = self._new_figure(figsize=(7, 5))
        ax = fig.add_subplot(111)
        ax.pie(values, labels=labels, colors=self.COLORS[:len(labels)],
               autopct="%1.1f%%", startangle=140)
        ax.set_title("Giá Trị Tồn Kho Theo Danh Mục", fontsize=13, fontweight="bold")

        return FigureCanvas(fig) if MATPLOTLIB_AVAILABLE else None

    def profit_summary_chart(self, revenue: float, cost: float) -> "FigureCanvas | None":
        if not MATPLOTLIB_AVAILABLE:
            return None
        profit = revenue - cost
        labels = ["Doanh thu", "Chi phí nhập", "Lợi nhuận"]
        values = [revenue, cost, profit]
        colors = [self.COLORS[1], self.COLORS[2], self.COLORS[0]]

        fig = self._new_figure(figsize=(6, 4))
        ax = fig.add_subplot(111)
        bars = ax.bar(labels, values, color=colors)
        ax.bar_label(bars, labels=[f"{v/1e6:.2f}tr" for v in values], padding=4)
        ax.set_title("Tổng Quan Tài Chính", fontsize=13, fontweight="bold")
        ax.set_facecolor("#FAFAFA")
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x/1e6:.1f}tr"))

        return FigureCanvas(fig) if MATPLOTLIB_AVAILABLE else None


charts = ChartWidget()
