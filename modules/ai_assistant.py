
import sqlite3
import json
import traceback

from openai import OpenAI

from PyQt6.QtWidgets import (
    QDialog, QWidget, QLabel, QPushButton, QLineEdit,
    QVBoxLayout, QHBoxLayout, QScrollArea, QFrame
)
from PyQt6.QtCore import Qt, QObject, pyqtSignal, QThread, QTimer

# ─────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")  # Đọc API key từ biến môi trường
AI_MODEL = "deepseek/deepseek-chat"

client = OpenAI(api_key=OPENROUTER_API_KEY, base_url="https://openrouter.ai/api/v1")

try:
    from config import DATABASE_PATH, LOW_STOCK_THRESHOLD # type: ignore
except ImportError:
    import os
    DATABASE_PATH = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "database", "doigiaDung.db"
    )
    LOW_STOCK_THRESHOLD = 10

# ─────────────────────────────────────────────
# SCHEMA READER — đọc schema một lần, cache lại
# ─────────────────────────────────────────────
_schema_cache: str | None = None

def get_db_schema() -> str:
    """
    Đọc toàn bộ schema từ sqlite_master:
    - CREATE TABLE statements
    - Tên cột, kiểu dữ liệu
    - Sample data (3 dòng đầu mỗi bảng) để AI hiểu ngữ nghĩa
    """
    global _schema_cache
    if _schema_cache:
        return _schema_cache

    try:
        conn = sqlite3.connect(DATABASE_PATH)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()

        # Lấy tất cả bảng (bỏ bảng hệ thống)
        cur.execute("""
            SELECT name, sql FROM sqlite_master
            WHERE type='table' AND name NOT LIKE 'sqlite_%'
            ORDER BY name
        """)
        tables = cur.fetchall()

        schema_parts = [
            f"DATABASE: {DATABASE_PATH}",
            f"LOW_STOCK_THRESHOLD = {LOW_STOCK_THRESHOLD}",
            "",
            "=== SCHEMA ===",
        ]

        for table in tables:
            tname = table["name"]
            tcreate = table["sql"] or ""

            # Đếm số dòng
            cur.execute(f"SELECT COUNT(*) FROM [{tname}]")
            row_count = cur.fetchone()[0]

            # Lấy tên cột
            cur.execute(f"PRAGMA table_info([{tname}])")
            columns = [r["name"] for r in cur.fetchall()]

            # Lấy 2 dòng sample
            cur.execute(f"SELECT * FROM [{tname}] LIMIT 2")
            samples = cur.fetchall()
            sample_lines = []
            for s in samples:
                sample_lines.append("  " + " | ".join(
                    f"{col}={repr(s[col])}" for col in columns
                ))

            schema_parts.append(f"\n--- Table: {tname} ({row_count} rows) ---")
            schema_parts.append(tcreate + ";")
            if sample_lines:
                schema_parts.append("Sample rows:")
                schema_parts.extend(sample_lines)

        conn.close()
        _schema_cache = "\n".join(schema_parts)
        return _schema_cache

    except Exception as e:
        return f"Lỗi đọc schema: {e}"


# ─────────────────────────────────────────────
# SQL EXECUTOR
# ─────────────────────────────────────────────
MAX_ROWS = 200  # Giới hạn kết quả trả về cho AI

def run_sql(sql: str) -> dict:
    """
    Chạy SQL query an toàn (chỉ cho phép SELECT).
    Trả về dict: { "columns": [...], "rows": [...], "row_count": int, "error": str|None }
    """
    sql_stripped = sql.strip().lstrip(";").strip()

    # Bảo mật: chỉ cho phép SELECT
    first_word = sql_stripped.split()[0].upper() if sql_stripped else ""
    if first_word not in ("SELECT", "WITH", "EXPLAIN"):
        return {
            "columns": [],
            "rows": [],
            "row_count": 0,
            "error": f"Chỉ cho phép SELECT query. Nhận được: {first_word}"
        }

    try:
        conn = sqlite3.connect(DATABASE_PATH)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute(sql_stripped)
        raw_rows = cur.fetchall()
        conn.close()

        if not raw_rows:
            return {"columns": [], "rows": [], "row_count": 0, "error": None}

        columns = list(raw_rows[0].keys())
        rows = [list(r) for r in raw_rows[:MAX_ROWS]]
        total = len(raw_rows)

        return {
            "columns": columns,
            "rows": rows,
            "row_count": total,
            "truncated": total > MAX_ROWS,
            "error": None
        }

    except Exception as e:
        return {
            "columns": [],
            "rows": [],
            "row_count": 0,
            "error": str(e)
        }


def format_query_result(result: dict) -> str:
    """Format kết quả SQL thành văn bản dễ đọc cho AI."""
    if result.get("error"):
        return f"[SQL ERROR] {result['error']}"

    cols = result["columns"]
    rows = result["rows"]
    count = result["row_count"]

    if not rows:
        return "[Không có dữ liệu phù hợp]"

    lines = [f"[{count} dòng kết quả" + (" (hiển thị 200 đầu)" if result.get("truncated") else "") + "]"]
    lines.append("  " + " | ".join(cols))
    lines.append("  " + "-" * min(80, len(" | ".join(cols)) + 4))

    for row in rows:
        formatted = []
        for v in row:
            if isinstance(v, float):
                formatted.append(f"{v:,.0f}")
            else:
                formatted.append(str(v) if v is not None else "NULL")
        lines.append("  " + " | ".join(formatted))

    return "\n".join(lines)


# ─────────────────────────────────────────────
# SYSTEM PROMPTS
# ─────────────────────────────────────────────

SQL_GENERATOR_PROMPT = """Bạn là chuyên gia SQLite cho hệ thống quản lý đại lý đồ gia dụng DoiGiaDung.

Nhiệm vụ: Dựa vào câu hỏi của người dùng và schema database, hãy sinh ra SQL query phù hợp.

Quy tắc:
1. CHỈ sinh SQL SELECT (không INSERT/UPDATE/DELETE)
2. Sinh SQL chính xác, tối ưu cho SQLite
3. Dùng LOWER() khi tìm kiếm text để không phân biệt hoa/thường
4. Dùng LIKE '%keyword%' cho tìm kiếm mờ
5. Luôn LIMIT kết quả hợp lý (tối đa 200 dòng) trừ khi cần đếm tổng
6. Khi tính lợi nhuận: doanh_thu - gia_von (price_sell - price_import) * quantity
7. Khi hỏi về tồn kho thấp: dùng ngưỡng LOW_STOCK_THRESHOLD đã cho trong schema

Trả về JSON theo format:
{
  "sql": "SELECT ...",
  "explanation": "Giải thích ngắn SQL này làm gì"
}

CHỈ trả về JSON, không thêm markdown hay text khác.
"""

ANSWER_PROMPT = """Bạn là AI Assistant của hệ thống quản lý đại lý đồ gia dụng DoiGiaDung.

Nhiệm vụ: Phân tích kết quả SQL và trả lời câu hỏi của người dùng.

Quy tắc:
- Trả lời tiếng Việt, ngắn gọn, chuyên nghiệp
- Dùng ĐÚNG con số từ kết quả SQL — KHÔNG tự tính toán lại
- Format số tiền: thêm "VNĐ" và dấu phân cách ngàn
- Khi liệt kê dài, tóm tắt và nêu tổng số
- Nếu SQL không có dữ liệu, thông báo rõ ràng
- Nếu có lỗi SQL, giải thích và gợi ý cách hỏi lại
"""


# ─────────────────────────────────────────────
# CORE: AI PIPELINE
# ─────────────────────────────────────────────

def ai_generate_sql(question: str, schema: str, conversation_context: str = "") -> dict:
    """
    Bước 1: Gọi AI để sinh SQL từ câu hỏi tự nhiên.
    Trả về { "sql": str, "explanation": str } hoặc { "error": str }
    """
    context_block = ""
    if conversation_context:
        context_block = f"\n\nNGỮ CẢNH HỘI THOẠI TRƯỚC:\n{conversation_context}\n"

    messages = [
        {"role": "system", "content": SQL_GENERATOR_PROMPT},
        {"role": "user", "content": (
            f"SCHEMA DATABASE:\n{schema}"
            f"{context_block}\n\n"
            f"CÂU HỎI: {question}"
        )}
    ]

    try:
        resp = client.chat.completions.create(
            model=AI_MODEL,
            messages=messages,
            temperature=0.1,  # Thấp để SQL ổn định
            max_tokens=800
        )
        raw = resp.choices[0].message.content or ""

        # Strip markdown nếu có
        raw = raw.strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        raw = raw.strip().rstrip("```").strip()

        parsed = json.loads(raw)
        return parsed

    except json.JSONDecodeError as e:
        return {"error": f"AI trả về JSON không hợp lệ: {e}\nRaw: {raw[:300]}"}
    except Exception as e:
        return {"error": str(e)}


def ai_answer_from_result(question: str, sql_info: dict, query_result: dict,
                           conversation_history: list) -> str:
    """
    Bước 2: Gọi AI để phân tích kết quả SQL và sinh câu trả lời tự nhiên.
    """
    result_text = format_query_result(query_result)
    sql_used = sql_info.get("sql", "N/A")
    explanation = sql_info.get("explanation", "")

    messages = [
        {"role": "system", "content": ANSWER_PROMPT}
    ]

    # Thêm lịch sử hội thoại (tối đa 6 turn gần nhất)
    for msg in conversation_history[-12:]:
        role = "assistant" if msg["role"] == "model" else "user"
        messages.append({"role": role, "content": msg["parts"][0]["text"]})

    messages.append({"role": "user", "content": (
        f"Câu hỏi: {question}\n\n"
        f"SQL đã chạy: {sql_used}\n"
        f"Mục đích: {explanation}\n\n"
        f"KẾT QUẢ TỪ DATABASE:\n{result_text}"
    )})

    try:
        resp = client.chat.completions.create(
            model=AI_MODEL,
            messages=messages,
            temperature=0.3,
            max_tokens=1500
        )
        return resp.choices[0].message.content or "AI không có phản hồi."
    except Exception as e:
        return f"Lỗi khi sinh câu trả lời: {e}"


# ─────────────────────────────────────────────
# WORKER THREAD
# ─────────────────────────────────────────────

class ChatGPTWorker(QObject):
    finished = pyqtSignal(str)
    error    = pyqtSignal(str)
    status   = pyqtSignal(str)  # Cập nhật trạng thái cho UI

    def __init__(self, question: str, history: list):
        super().__init__()
        self.question = question
        self.history = history

    def run(self):
        try:
            # ── Bước 1: Đọc schema ──────────────────────
            self.status.emit("📋 Đang đọc schema database...")
            schema = get_db_schema()

            # Tạo ngữ cảnh hội thoại ngắn để AI hiểu context
            ctx_lines = []
            for msg in self.history[-6:]:
                role = "User" if msg["role"] == "user" else "Assistant"
                ctx_lines.append(f"{role}: {msg['parts'][0]['text'][:200]}")
            conversation_context = "\n".join(ctx_lines)

            # ── Bước 2: AI sinh SQL ─────────────────────
            self.status.emit("🧠 AI đang phân tích câu hỏi")
            sql_info = ai_generate_sql(self.question, schema, conversation_context)

            if "error" in sql_info:
                self.finished.emit(
                    f"⚠️ Không thể tạo SQL:\n{sql_info['error']}\n\n"
                    f"Vui lòng thử hỏi lại theo cách khác."
                )
                return

            # ── Bước 3: Chạy SQL ────────────────────────
            self.status.emit(f"⚡ Đang truy vấn database...")
            query_result = run_sql(sql_info["sql"])

            # ── Bước 4: AI sinh câu trả lời ─────────────
            self.status.emit("💬 AI đang phân tích kết quả...")
            answer = ai_answer_from_result(
                self.question, sql_info, query_result, self.history
            )

            self.finished.emit(answer)

        except Exception as e:
            self.error.emit(str(e) + "\n\n" + traceback.format_exc())


# ─────────────────────────────────────────────
# UI: MESSAGE BUBBLE
# ─────────────────────────────────────────────

class MessageBubble(QFrame):
    def __init__(self, text, is_user=False):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        label = QLabel(text)
        label.setWordWrap(True)
        label.setMaximumWidth(400)
        label.setTextFormat(Qt.TextFormat.RichText)
        if is_user:
            label.setStyleSheet(
                "background:#2563eb;color:white;border-radius:14px;"
                "padding:10px 14px;font-size:14px;")
            layout.addStretch()
            layout.addWidget(label)
            layout.addWidget(QLabel("👤"))
        else:
            label.setStyleSheet(
                "background:#f1f5f9;color:#1e2937;border:1px solid #e2e8f0;"
                "border-radius:14px;padding:10px 14px;font-size:14px;")
            layout.addWidget(QLabel("🤖"))
            layout.addWidget(label)
            layout.addStretch()


# ─────────────────────────────────────────────
# UI: MAIN DIALOG
# ─────────────────────────────────────────────

class AiAssistantDialog(QDialog):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("🤖 Trợ Lý AI")
        self.resize(560, 620)
        self.history = []
        self._setup_ui()
        self._bot(
            "👋 Xin chào! Tôi là AI Assistant của DoiGiaDung.\n\n"
            "Tôi sẽ trả lời <b>mọi câu hỏi</b> — câu hỏi như:\n"
            "• 📦 <i>\"Liệt kê sản phẩm có giá bán trên 5 triệu\"</i>\n\n"
            "• ⚠️ <i>\"Sản phẩm nào sắp hết hàng?\"</i>\n\n"
            "• 📊 <i>\"Top 3 sản phẩm bán chạy nhất tháng này\"</i>\n"
            "• 💰 <i>\"Lợi nhuận gộp từ đơn hàng đã hoàn thành\"</i>\n"
            "• 👥 <i>\"Khách hàng nào chi tiêu nhiều nhất?\"</i>\n"
            "• 🏭 <i>\"Nhà cung cấp nào cung cấp nhiều sản phẩm nhất?\"</i>\n\n"
            "Hỏi bất kỳ điều gì về dữ liệu kinh doanh!"
        )

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # Header
        hdr = QWidget()
        hdr.setFixedHeight(60)
        hdr.setStyleSheet(
            "background:qlineargradient(x1:0,y1:0,x2:1,y2:0,"
            "stop:0 #1e40af,stop:1 #3b82f6);")
        hl = QHBoxLayout(hdr)
        t = QLabel("🤖 Trợ Lý AI")
        t.setStyleSheet("color:white;font-size:18px;font-weight:bold;")
        hl.addWidget(t)
        hl.addStretch()
        hl.setContentsMargins(16, 0, 16, 0)
        layout.addWidget(hdr)

        # Chat area
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet("QScrollArea{border:none;background:#f8fafc;}")
        self.chat_w = QWidget()
        self.chat_l = QVBoxLayout(self.chat_w)
        self.chat_l.setContentsMargins(12, 12, 12, 20)
        self.chat_l.setSpacing(12)
        self.chat_l.addStretch()
        self.scroll.setWidget(self.chat_w)
        layout.addWidget(self.scroll)

        # Input area
        iw = QWidget()
        iw.setStyleSheet("background:white;border-top:1px solid #e2e8f0;")
        il = QHBoxLayout(iw)
        self.inp = QLineEdit()
        self.inp.setPlaceholderText("Hỏi bất kỳ điều gì về dữ liệu...")
        self.inp.setMinimumHeight(44)
        self.inp.returnPressed.connect(self.send)
        self.btn = QPushButton("Gửi")
        self.btn.setMinimumHeight(44)
        self.btn.setStyleSheet(
            "QPushButton{background:#2563eb;color:white;border:none;"
            "border-radius:8px;padding:0 24px;font-weight:bold;}"
            "QPushButton:hover{background:#1d4ed8;}")
        self.btn.clicked.connect(self.send)
        il.addWidget(self.inp)
        il.addWidget(self.btn)
        layout.addWidget(iw)

    def _insert(self, widget):
        self.chat_l.insertWidget(self.chat_l.count() - 1, widget)
        QTimer.singleShot(50, lambda:
            self.scroll.verticalScrollBar().setValue(
                self.scroll.verticalScrollBar().maximum()))

    def _bot(self, text):
        self._insert(MessageBubble(text, False))

    def _user(self, text):
        self._insert(MessageBubble(text, True))

    def send(self):
        text = self.inp.text().strip()
        if not text:
            return

        self._user(text)
        self.history.append({"role": "user", "parts": [{"text": text}]})
        self.inp.clear()
        self.btn.setEnabled(False)

        # Loading indicator
        self._loading = QLabel("🤖 Đang xử lý...")
        self._loading.setStyleSheet("color:#64748b;font-style:italic;padding:12px;")
        self._insert(self._loading)

        # Worker thread
        self._thread = QThread()
        self._worker = ChatGPTWorker(text, self.history[:-1])  # history không gồm câu vừa hỏi
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.finished.connect(self._on_ok)
        self._worker.error.connect(self._on_err)
        self._worker.status.connect(self._on_status)
        self._worker.finished.connect(self._thread.quit)
        self._worker.error.connect(self._thread.quit)
        self._thread.finished.connect(self._thread.deleteLater)
        self._thread.start()

    def _on_status(self, msg: str):
        """Cập nhật loading indicator theo từng bước."""
        if hasattr(self, "_loading"):
            self._loading.setText(msg)

    def _rm_loading(self):
        if hasattr(self, "_loading"):
            self._loading.setParent(None)
            self._loading.deleteLater()

    def _on_ok(self, reply: str):
        self._rm_loading()
        self._bot(reply)
        self.history.append({"role": "model", "parts": [{"text": reply}]})
        self.btn.setEnabled(True)

    def _on_err(self, err: str):
        self._rm_loading()
        self._bot("❌ Lỗi:\n\n" + err)
        self.btn.setEnabled(True)

    def closeEvent(self, event):
        try:
            if hasattr(self, "_thread"):
                self._thread.quit()
                self._thread.wait()
        except Exception:
            pass
        event.accept()