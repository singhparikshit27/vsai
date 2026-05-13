import os
import sys
import shutil
import re
import r_and_g

os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

from PyQt6.QtWidgets import (
    QApplication, QWidget, QHBoxLayout, QVBoxLayout,
    QLabel, QPushButton, QTextEdit, QListWidget, QListWidgetItem,
    QFrame, QFileDialog, QInputDialog, QComboBox, QMessageBox,
    QSizePolicy, QProgressBar, QLineEdit, QStatusBar, QMainWindow,
    QGraphicsDropShadowEffect
)
from PyQt6.QtCore import QThread, pyqtSignal, Qt, QTimer, QPropertyAnimation, QEasingCurve
from PyQt6.QtGui import (
    QFont, QColor, QKeySequence, QShortcut, QIcon, QPixmap,
    QPainter, QLinearGradient, QBrush, QPalette
)
from PIL import Image
import pytesseract
import PyPDF2
import docx
import pickle

pytesseract.pytesseract.tesseract_cmd = r"D:\Tesseract\tesseract.exe"


# ══════════════════════════════════════════════
#  SPLASH SCREEN  —  frosted pearl card
# ══════════════════════════════════════════════
class SplashScreen(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(540, 320)
        self.center()

        # outer container — white card with soft shadow
        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 20, 20, 20)

        card = QFrame()
        card.setObjectName("splashCard")
        card.setStyleSheet("""
            #splashCard {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:1,
                    stop:0 #ffffff, stop:0.5 #f8faff, stop:1 #eef4ff);
                border-radius: 20px;
                border: 1px solid rgba(99,102,241,0.15);
            }
        """)
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(48)
        shadow.setOffset(0, 8)
        shadow.setColor(QColor(99, 102, 241, 60))
        card.setGraphicsEffect(shadow)
        outer.addWidget(card)

        layout = QVBoxLayout(card)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(8)
        layout.setContentsMargins(40, 36, 40, 36)

        # gradient logo
        logo = QLabel(
            "<span style='color:#6366f1;'>VS</span>"
            "<span style='color:#8b5cf6;'>AI</span>"
        )
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setStyleSheet(
            "font-size: 64px; font-weight: 900; font-family: 'Segoe UI';"
            "letter-spacing: -2px;"
        )
        layout.addWidget(logo)

        title = QLabel("Vector Synapse AI")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(
            "font-size: 20px; font-weight: 700; color: #1e1b4b;"
            "font-family: 'Segoe UI'; letter-spacing: 0.3px;"
        )
        layout.addWidget(title)

        subtitle = QLabel("AI-Enhanced Multimodal Documentation Generator")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setStyleSheet(
            "font-size: 12px; color: #6b7280; font-family: 'Segoe UI';"
        )
        layout.addWidget(subtitle)

        layout.addSpacing(18)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(5)
        self.progress.setStyleSheet("""
            QProgressBar {
                background: #e5e7eb;
                border-radius: 3px;
                border: none;
            }
            QProgressBar::chunk {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 #6366f1, stop:1 #8b5cf6);
                border-radius: 3px;
            }
        """)
        layout.addWidget(self.progress)

        self.status_lbl = QLabel("Initializing...")
        self.status_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_lbl.setStyleSheet(
            "font-size: 11px; color: #6366f1; font-family: 'Segoe UI';"
        )
        layout.addWidget(self.status_lbl)

        self._steps = [
            (20,  "Loading embedding model..."),
            (45,  "Setting up RAG pipeline..."),
            (70,  "Connecting to Groq API..."),
            (90,  "Preparing interface..."),
            (100, "Ready!"),
        ]
        self._step_idx = 0
        self.timer = QTimer()
        self.timer.timeout.connect(self._advance)
        self.timer.start(450)

    def _advance(self):
        if self._step_idx < len(self._steps):
            val, msg = self._steps[self._step_idx]
            self.progress.setValue(val)
            self.status_lbl.setText(msg)
            self._step_idx += 1
        else:
            self.timer.stop()

    def center(self):
        screen = QApplication.primaryScreen().geometry()
        self.move(
            (screen.width() - self.width()) // 2,
            (screen.height() - self.height()) // 2,
        )


# ══════════════════════════════════════════════
#  MARKDOWN → HTML  (light-mode palette)
# ══════════════════════════════════════════════
def markdown_to_html(text):
    lines = text.split('\n')
    html_lines = []
    in_list = False
    in_code_block = False
    code_buffer = []

    for line in lines:
        if line.strip().startswith('```'):
            if not in_code_block:
                in_code_block = True
                code_buffer = []
            else:
                in_code_block = False
                code = '\n'.join(code_buffer)
                code = code.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
                html_lines.append(
                    f"<pre style='background:#f0f0ff; border:1px solid #c7d2fe; "
                    f"border-radius:8px; padding:12px; font-family:Consolas,monospace; "
                    f"font-size:12px; color:#3730a3; margin:10px 0; overflow-x:auto;'>"
                    f"<code>{code}</code></pre>"
                )
            continue

        if in_code_block:
            code_buffer.append(line)
            continue

        if line.startswith('### '):
            if in_list: html_lines.append('</ul>'); in_list = False
            html_lines.append(
                f"<h3 style='color:#4f46e5;margin:12px 0 4px 0;font-size:14px;'>"
                f"{apply_inline(line[4:])}</h3>"
            )
        elif line.startswith('## '):
            if in_list: html_lines.append('</ul>'); in_list = False
            html_lines.append(
                f"<h2 style='color:#3730a3;margin:16px 0 6px 0;font-size:16px;"
                f"border-bottom:1px solid #c7d2fe;padding-bottom:5px;'>"
                f"{apply_inline(line[3:])}</h2>"
            )
        elif line.startswith('# '):
            if in_list: html_lines.append('</ul>'); in_list = False
            html_lines.append(
                f"<h1 style='color:#1e1b4b;margin:20px 0 8px 0;font-size:18px;'>"
                f"{apply_inline(line[2:])}</h1>"
            )
        elif line.startswith('* ') or line.startswith('- '):
            if not in_list:
                html_lines.append("<ul style='margin:6px 0 6px 20px;padding:0;'>")
                in_list = True
            html_lines.append(
                f"<li style='margin:4px 0;color:#374151;line-height:1.7;'>"
                f"{apply_inline(line[2:])}</li>"
            )
        elif re.match(r'^\d+\. ', line):
            if in_list: html_lines.append('</ul>'); in_list = False
            content = re.sub(r'^\d+\. ', '', line)
            html_lines.append(
                f"<p style='margin:4px 0;color:#374151;'>• {apply_inline(content)}</p>"
            )
        elif line.strip() == '':
            if in_list: html_lines.append('</ul>'); in_list = False
            html_lines.append("<br>")
        else:
            if in_list: html_lines.append('</ul>'); in_list = False
            html_lines.append(
                f"<p style='margin:4px 0;color:#374151;line-height:1.7;'>"
                f"{apply_inline(line)}</p>"
            )

    if in_list:
        html_lines.append('</ul>')

    return '\n'.join(html_lines)


def apply_inline(text):
    text = re.sub(r'\*\*(.+?)\*\*', r"<b style='color:#1e1b4b;'>\1</b>", text)
    text = re.sub(r'\*(.+?)\*',     r"<i style='color:#4f46e5;'>\1</i>", text)
    text = re.sub(
        r'`(.+?)`',
        r"<code style='background:#ede9fe;color:#4f46e5;"
        r"padding:1px 5px;border-radius:4px;font-family:Consolas;'>\1</code>",
        text,
    )
    return text


# ══════════════════════════════════════════════
#  UPLOAD WORKER
# ══════════════════════════════════════════════
class UploadWorker(QThread):
    progress = pyqtSignal(str, int)
    finished = pyqtSignal(str, str)

    def __init__(self, file, project_name):
        super().__init__()
        self.file = file
        self.project_name = project_name

    def run(self):
        try:
            fname = os.path.basename(self.file)
            self.progress.emit("Reading file...", 15)
            text = ""

            if self.file.lower().endswith((".png", ".jpg", ".jpeg")):
                self.progress.emit("Running OCR...", 35)
                img = Image.open(self.file).convert("L")
                text = pytesseract.image_to_string(img, config="--psm 6")
                if not text.strip():
                    self.finished.emit("No text detected in image.", fname)
                    return

            elif self.file.lower().endswith(".pdf"):
                self.progress.emit("Extracting PDF text...", 35)
                with open(self.file, "rb") as f:
                    for page in PyPDF2.PdfReader(f).pages:
                        text += page.extract_text() or ""
                if not text.strip():
                    self.finished.emit("Could not extract text from PDF.", fname)
                    return

            elif self.file.lower().endswith(".docx"):
                self.progress.emit("Reading DOCX...", 35)
                text = "\n".join([p.text for p in docx.Document(self.file).paragraphs])

            else:
                self.progress.emit("Reading file...", 35)
                with open(self.file, "r", encoding="utf-8", errors="ignore") as f:
                    text = f.read()

            if not text.strip():
                self.finished.emit("File appears empty.", fname)
                return

            self.progress.emit("Chunking text...", 60)
            from store_memory import store_project_memory

            self.progress.emit("Generating embeddings...", 80)
            result = store_project_memory(self.project_name, text)

            self.progress.emit("Saving to index...", 95)
            self.finished.emit(result, fname)

        except Exception as e:
            self.finished.emit(f"Error: {str(e)}", "")


# ══════════════════════════════════════════════
#  GENERATION WORKER
# ══════════════════════════════════════════════
class Worker(QThread):
    finished = pyqtSignal(str, str)

    def __init__(self, project, query, mode):
        super().__init__()
        self.project = project
        self.query = query
        self.mode = mode

    def run(self):
        try:
            raw = r_and_g.generate_documentation(self.project, self.query, mode=self.mode)

            mode_colors = {"RAG": "#059669", "AI": "#4f46e5", "SMART": "#7c3aed"}
            mode_bg     = {"RAG": "#d1fae5", "AI": "#e0e7ff", "SMART": "#ede9fe"}
            color  = mode_colors.get(self.mode, "#374151")
            bg     = mode_bg.get(self.mode, "#f3f4f6")
            body_html = markdown_to_html(raw)

            word_count = len(raw.split())
            short_q = self.query[:60] + ("..." if len(self.query) > 60 else "")

            html = f"""
<div style='font-family:"Segoe UI",sans-serif; color:#374151;'>
  <div style='display:flex; align-items:center; gap:8px; margin-bottom:10px;'>
    <span style='background:{bg};color:{color};padding:3px 12px;
                 border-radius:20px;font-size:11px;font-weight:700;
                 border:1px solid {color}33;'>{self.mode} MODE</span>
    <span style='color:#9ca3af;font-size:11px;'>"{short_q}"</span>
    <span style='color:#d1d5db;font-size:11px;margin-left:auto;'>
      {word_count} words
    </span>
  </div>
  <hr style='border:none;border-top:1px solid #e5e7eb;margin:8px 0 14px 0;'>
  {body_html}
</div>"""
            self.finished.emit(raw, html)

        except Exception as e:
            err_html = (
                f"<p style='color:#dc2626;font-size:13px;font-family:Segoe UI;'>"
                f"Error: {str(e)}</p>"
            )
            self.finished.emit(f"Error: {str(e)}", err_html)


# ══════════════════════════════════════════════
#  LOADING DOTS
# ══════════════════════════════════════════════
class LoadingDots(QLabel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet("color:#6366f1; font-size:12px; background:transparent;")
        self._dots = 0
        self._timer = QTimer()
        self._timer.timeout.connect(self._tick)
        self._base = "Generating"

    def start(self, msg="Generating"):
        self._base = msg
        self._dots = 0
        self._timer.start(400)
        self.setText(self._base)
        self.show()

    def stop(self):
        self._timer.stop()
        self.hide()

    def _tick(self):
        self._dots = (self._dots + 1) % 4
        self.setText(f"{self._base}{'.' * self._dots}")


# ══════════════════════════════════════════════
#  DIVIDER HELPER
# ══════════════════════════════════════════════
def _divider():
    line = QFrame()
    line.setFrameShape(QFrame.Shape.HLine)
    line.setStyleSheet("border: none; border-top: 1px solid #e5e7eb; margin: 2px 0;")
    return line


# ══════════════════════════════════════════════
#  MAIN APP
# ══════════════════════════════════════════════
class App(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Vector Synapse AI")
        self.setGeometry(80, 40, 1380, 800)
        self.history = []
        self._init_ui()
        self._load_projects()
        self._setup_shortcuts()
        self.statusBar().showMessage("  Vector Synapse AI — Ready")
        self.statusBar().setStyleSheet(
            "QStatusBar { background:#f9fafb; color:#9ca3af; font-size:11px;"
            "border-top:1px solid #e5e7eb; }"
        )

    def _setup_shortcuts(self):
        sc = QShortcut(QKeySequence("Ctrl+Return"), self)
        sc.activated.connect(self.run_generation)

    # ── UI BUILD ──────────────────────────────
    def _init_ui(self):
        root = QWidget()
        root.setObjectName("rootWidget")
        self.setCentralWidget(root)
        main = QVBoxLayout(root)
        main.setSpacing(0)
        main.setContentsMargins(0, 0, 0, 0)

        # ── TOP BAR ───────────────────────────
        topbar = QFrame()
        topbar.setObjectName("topbar")
        topbar.setFixedHeight(60)
        top = QHBoxLayout(topbar)
        top.setContentsMargins(20, 0, 20, 0)
        top.setSpacing(12)

        # Hamburger
        self.menu_btn = QPushButton("☰")
        self.menu_btn.setFixedSize(38, 38)
        self.menu_btn.setObjectName("iconBtn")
        self.menu_btn.setToolTip("Toggle options menu")
        self.menu_btn.clicked.connect(self.toggle_menu)
        top.addWidget(self.menu_btn)

        # Brand
        brand = QLabel(
            "<span style='color:#6366f1;font-weight:900;'>VS</span>"
            "<span style='color:#8b5cf6;font-weight:900;'>AI</span>"
            "<span style='color:#d1d5db;font-weight:300;font-size:13px;'>"
            "  ·  Vector Synapse</span>"
        )
        brand.setStyleSheet("font-size: 20px; font-family: 'Segoe UI';")
        top.addWidget(brand)
        top.addStretch()

        # Mode badge + selector
        mode_lbl = QLabel("Mode")
        mode_lbl.setStyleSheet("color:#9ca3af; font-size:12px; font-weight:500;")
        top.addWidget(mode_lbl)

        self.mode_selector = QComboBox()
        self.mode_selector.addItems(["RAG", "AI", "SMART"])
        self.mode_selector.setObjectName("modeCombo")
        self.mode_selector.setFixedWidth(110)
        self.mode_selector.setToolTip(
            "RAG: Strict — only uploaded content\n"
            "AI: Free — general AI knowledge\n"
            "SMART: Mix — uploaded content + AI"
        )
        top.addWidget(self.mode_selector)

        main.addWidget(topbar)

        # ── BODY ──────────────────────────────
        body = QHBoxLayout()
        body.setSpacing(12)
        body.setContentsMargins(16, 14, 16, 14)

        # ── SIDE MENU (hidden by default) ─────
        self.menu = self._card()
        self.menu.setFixedWidth(178)
        self.menu.setVisible(False)
        m = QVBoxLayout(self.menu)
        m.setSpacing(6)
        m.setContentsMargins(14, 14, 14, 14)
        m.addWidget(self._card_title("Options"))
        m.addWidget(_divider())
        for lbl, fn in [
            ("🗑  Delete Project", self.delete_project),
            ("📤  Export PDF",     self.export_pdf),
        ]:
            b = QPushButton(lbl)
            b.setObjectName("sideBtn")
            b.clicked.connect(fn)
            m.addWidget(b)
        m.addStretch()

        # ── LEFT — PROJECTS ───────────────────
        left = self._card()
        left.setFixedWidth(200)
        l = QVBoxLayout(left)
        l.setSpacing(8)
        l.setContentsMargins(14, 14, 14, 14)
        l.addWidget(self._card_title("Projects"))
        l.addWidget(_divider())

        self.projects = QListWidget()
        self.projects.setObjectName("projectList")
        self.projects.itemClicked.connect(self._show_project_stats)
        l.addWidget(self.projects)

        self.stats_card = QLabel("")
        self.stats_card.setObjectName("statsCard")
        self.stats_card.setWordWrap(True)
        self.stats_card.hide()
        l.addWidget(self.stats_card)

        btn_new = QPushButton("＋  New Project")
        btn_new.setObjectName("primaryBtn")
        btn_new.clicked.connect(self.create_project)
        l.addWidget(btn_new)

        # ── CENTER — CHAT & INPUT ─────────────
        center = self._card()
        center.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        c = QVBoxLayout(center)
        c.setSpacing(8)
        c.setContentsMargins(14, 14, 14, 14)
        c.addWidget(self._card_title("Session History"))
        c.addWidget(_divider())

        self.search_bar = QLineEdit()
        self.search_bar.setObjectName("searchBar")
        self.search_bar.setPlaceholderText("Search history...")
        self.search_bar.setFixedHeight(34)
        self.search_bar.textChanged.connect(self._filter_history)
        c.addWidget(self.search_bar)

        self.chat_history_list = QListWidget()
        self.chat_history_list.setObjectName("chatList")
        self.chat_history_list.itemClicked.connect(self._load_history_item)
        c.addWidget(self.chat_history_list)

        c.addWidget(_divider())

        hint = QLabel(
            "Ask / describe what to document  "
            "<span style='color:#d1d5db;font-size:11px;'>(Ctrl+Enter)</span>"
        )
        hint.setObjectName("hintLabel")
        c.addWidget(hint)

        self.query_input = QTextEdit()
        self.query_input.setFixedHeight(92)
        self.query_input.setObjectName("queryBox")
        self.query_input.setPlaceholderText(
            "e.g. Generate documentation for the login function..."
        )
        c.addWidget(self.query_input)

        action_row = QHBoxLayout()
        action_row.setSpacing(8)
        for text, fn, obj in [
            ("⚡  Generate", self.run_generation, "primaryBtn"),
            ("📎  Upload",   self.upload_file,    "secondaryBtn"),
            ("🧹  Clear",    self.clear_fields,   "ghostBtn"),
        ]:
            b = QPushButton(text)
            b.setObjectName(obj)
            b.clicked.connect(fn)
            action_row.addWidget(b)
        c.addLayout(action_row)

        # ── RIGHT — OUTPUT ────────────────────
        right = self._card()
        right.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        r = QVBoxLayout(right)
        r.setSpacing(8)
        r.setContentsMargins(14, 14, 14, 14)

        out_header = QHBoxLayout()
        out_header.addWidget(self._card_title("Generated Documentation"))
        out_header.addStretch()
        r.addLayout(out_header)
        r.addWidget(_divider())

        self.loading_dots = LoadingDots()
        self.loading_dots.hide()
        r.addWidget(self.loading_dots)

        # upload progress
        self.upload_progress = QProgressBar()
        self.upload_progress.setRange(0, 100)
        self.upload_progress.setTextVisible(False)
        self.upload_progress.setFixedHeight(4)
        self.upload_progress.setStyleSheet("""
            QProgressBar { background:#e5e7eb; border-radius:2px; border:none; }
            QProgressBar::chunk {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 #6366f1, stop:1 #8b5cf6);
                border-radius:2px;
            }
        """)
        self.upload_progress.hide()
        r.addWidget(self.upload_progress)

        self.upload_status = QLabel("")
        self.upload_status.setStyleSheet("color:#6b7280; font-size:11px;")
        self.upload_status.hide()
        r.addWidget(self.upload_status)

        self.output_display = QTextEdit(readOnly=True)
        self.output_display.setObjectName("outputBox")
        r.addWidget(self.output_display)

        save_row = QHBoxLayout()
        save_row.setSpacing(6)
        for text, fn in [
            ("Save TXT",   self.save_txt),
            ("Save DOCX",  self.save_docx),
            ("Export PDF", self.export_pdf),
            ("Copy",       self.copy_output),
        ]:
            b = QPushButton(text)
            b.setObjectName("saveBtn")
            b.clicked.connect(fn)
            save_row.addWidget(b)
        r.addLayout(save_row)

        body.addWidget(self.menu)
        body.addWidget(left)
        body.addWidget(center)
        body.addWidget(right)
        main.addLayout(body)
        self._apply_style()

    # ── WIDGET FACTORIES ──────────────────────
    def _card(self):
        p = QFrame()
        p.setObjectName("card")
        return p

    def _card_title(self, text):
        l = QLabel(text)
        l.setObjectName("cardTitle")
        return l

    # ── STYLESHEET ────────────────────────────
    def _apply_style(self):
        self.setStyleSheet("""
            /* ── ROOT ───────────────────────── */
            QMainWindow, #rootWidget {
                background: #f1f5f9;
                font-family: 'Segoe UI', sans-serif;
                font-size: 13px;
                color: #374151;
            }

            /* ── TOP BAR ────────────────────── */
            #topbar {
                background: #ffffff;
                border-bottom: 1px solid #e5e7eb;
            }

            /* ── CARDS ───────────────────────── */
            #card {
                background: #ffffff;
                border-radius: 14px;
                border: 1px solid #e5e7eb;
                /* subtle gloss via gradient */
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1,
                    stop:0 #ffffff,
                    stop:0.4 #fafbff,
                    stop:1 #f5f7ff);
            }

            #cardTitle {
                font-size: 12px;
                font-weight: 700;
                color: #6b7280;
                text-transform: uppercase;
                letter-spacing: 0.6px;
                padding-bottom: 2px;
            }

            /* ── STATS CARD ─────────────────── */
            #statsCard {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:1,
                    stop:0 #eef2ff, stop:1 #ede9fe);
                border: 1px solid #c7d2fe;
                border-radius: 10px;
                padding: 10px 12px;
                font-size: 12px;
                color: #4338ca;
                line-height: 1.7;
            }

            #hintLabel {
                font-size: 12px;
                color: #9ca3af;
                font-weight: 500;
            }

            /* ── PRIMARY BUTTON ─────────────── */
            #primaryBtn {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 #6366f1, stop:1 #8b5cf6);
                color: white;
                border: none;
                border-radius: 9px;
                padding: 8px 14px;
                font-size: 13px;
                font-weight: 600;
            }
            #primaryBtn:hover {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 #818cf8, stop:1 #a78bfa);
            }
            #primaryBtn:disabled {
                background: #e5e7eb;
                color: #9ca3af;
            }

            /* ── SECONDARY BUTTON ───────────── */
            #secondaryBtn {
                background: #ffffff;
                border: 1.5px solid #e5e7eb;
                border-radius: 9px;
                padding: 8px 14px;
                font-size: 13px;
                font-weight: 500;
                color: #374151;
            }
            #secondaryBtn:hover {
                border-color: #a5b4fc;
                color: #4f46e5;
                background: #eef2ff;
            }

            /* ── GHOST BUTTON ───────────────── */
            #ghostBtn {
                background: transparent;
                border: none;
                border-radius: 9px;
                padding: 8px 14px;
                font-size: 13px;
                color: #9ca3af;
            }
            #ghostBtn:hover {
                background: #fee2e2;
                color: #ef4444;
            }

            /* ── SAVE BUTTONS ───────────────── */
            #saveBtn {
                background: #f9fafb;
                border: 1px solid #e5e7eb;
                border-radius: 8px;
                padding: 5px 12px;
                font-size: 12px;
                color: #6b7280;
                font-weight: 500;
            }
            #saveBtn:hover {
                background: #eef2ff;
                border-color: #c7d2fe;
                color: #4f46e5;
            }

            /* ── SIDE OPTION BUTTONS ────────── */
            #sideBtn {
                background: #f9fafb;
                border: 1px solid #e5e7eb;
                border-radius: 9px;
                padding: 7px 12px;
                font-size: 12px;
                color: #6b7280;
                text-align: left;
            }
            #sideBtn:hover {
                background: #fee2e2;
                border-color: #fca5a5;
                color: #dc2626;
            }

            /* ── ICON (hamburger) BUTTON ─────── */
            #iconBtn {
                background: #f3f4f6;
                border: 1px solid #e5e7eb;
                border-radius: 9px;
                color: #6b7280;
                font-size: 16px;
            }
            #iconBtn:hover {
                background: #eef2ff;
                border-color: #c7d2fe;
                color: #6366f1;
            }

            /* ── TEXT AREAS ─────────────────── */
            QTextEdit {
                background: #ffffff;
                border: 1.5px solid #e5e7eb;
                border-radius: 10px;
                padding: 10px;
                color: #374151;
                selection-background-color: #c7d2fe;
                font-size: 13px;
            }
            #queryBox:focus, #outputBox:focus {
                border-color: #a5b4fc;
            }
            #outputBox {
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1,
                    stop:0 #ffffff, stop:1 #fbfaff);
            }

            /* ── LIST WIDGETS ────────────────── */
            QListWidget {
                background: #f9fafb;
                border: 1.5px solid #e5e7eb;
                border-radius: 10px;
                padding: 4px;
                color: #374151;
                outline: none;
            }

            #projectList::item {
                padding: 8px 10px;
                border-radius: 8px;
                color: #374151;
            }
            #projectList::item:selected {
                background: #eef2ff;
                color: #4f46e5;
                font-weight: 600;
            }
            #projectList::item:hover {
                background: #f3f4f6;
            }

            #chatList::item {
                padding: 8px 10px;
                border-radius: 8px;
                color: #6b7280;
                font-size: 12px;
                border-bottom: 1px solid #f3f4f6;
            }
            #chatList::item:selected {
                background: #eef2ff;
                color: #4f46e5;
            }
            #chatList::item:hover {
                background: #f9fafb;
                color: #374151;
            }

            /* ── SEARCH BAR ─────────────────── */
            #searchBar {
                background: #f9fafb;
                border: 1.5px solid #e5e7eb;
                border-radius: 9px;
                padding: 4px 12px;
                color: #374151;
                font-size: 12px;
            }
            #searchBar:focus {
                border-color: #a5b4fc;
                background: #ffffff;
            }

            /* ── MODE COMBO ─────────────────── */
            #modeCombo {
                background: #eef2ff;
                border: 1.5px solid #c7d2fe;
                border-radius: 9px;
                padding: 4px 10px;
                color: #4f46e5;
                font-weight: 700;
                font-size: 12px;
            }
            #modeCombo::drop-down { border: none; width: 20px; }
            QComboBox QAbstractItemView {
                background: #ffffff;
                border: 1px solid #c7d2fe;
                border-radius: 8px;
                color: #374151;
                selection-background-color: #eef2ff;
                selection-color: #4f46e5;
            }

            /* ── SCROLLBARS ─────────────────── */
            QScrollBar:vertical {
                background: transparent;
                width: 5px;
                margin: 0;
            }
            QScrollBar::handle:vertical {
                background: #d1d5db;
                border-radius: 3px;
                min-height: 30px;
            }
            QScrollBar::handle:vertical:hover {
                background: #a5b4fc;
            }
            QScrollBar::add-line:vertical,
            QScrollBar::sub-line:vertical { height: 0; }
        """)

    # ── PROJECTS ──────────────────────────────
    def _load_projects(self):
        self.projects.clear()
        os.makedirs("projects", exist_ok=True)
        for p in sorted(os.listdir("projects")):
            if os.path.isdir(os.path.join("projects", p)):
                self.projects.addItem(p)

    def _show_project_stats(self, item):
        path = os.path.join("projects", item.text())
        docs_path = os.path.join(path, "documents.pkl")
        if os.path.exists(docs_path):
            with open(docs_path, "rb") as f:
                docs = pickle.load(f)
            chunk_count = len(docs)
            size_kb = os.path.getsize(docs_path) // 1024
            self.stats_card.setText(
                f"<b>{item.text()}</b><br>"
                f"{chunk_count} chunks stored &nbsp;·&nbsp; {size_kb} KB"
            )
        else:
            self.stats_card.setText(f"<b>{item.text()}</b><br>No files uploaded yet")
        self.stats_card.show()

    def create_project(self):
        name, ok = QInputDialog.getText(self, "New Project", "Project name:")
        if ok and name.strip():
            os.makedirs(f"projects/{name.strip()}", exist_ok=True)
            self._load_projects()

    def delete_project(self):
        item = self.projects.currentItem()
        if not item:
            return
        confirm = QMessageBox.question(
            self, "Delete", f"Delete project '{item.text()}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if confirm == QMessageBox.StandardButton.Yes:
            shutil.rmtree(f"projects/{item.text()}")
            self.stats_card.hide()
            self._load_projects()

    # ── GENERATE ──────────────────────────────
    def run_generation(self):
        item = self.projects.currentItem()
        if not item:
            QMessageBox.warning(self, "No Project", "Please select or create a project first.")
            return
        q = self.query_input.toPlainText().strip()
        if not q:
            QMessageBox.warning(self, "Empty Query", "Please enter a question or topic.")
            return

        self.output_display.clear()
        self.loading_dots.start("Generating documentation")
        self.setEnabled(False)
        self.statusBar().showMessage("  Generating documentation...")

        self.worker = Worker(item.text(), q, self.mode_selector.currentText())
        self.worker.finished.connect(self._handle_result)
        self.worker.start()

    def _handle_result(self, raw, html):
        self.setEnabled(True)
        self.loading_dots.stop()
        self.output_display.setHtml(html)

        mode  = self.mode_selector.currentText()
        query = self.query_input.toPlainText().strip()
        self.history.append((query, mode, raw, html))

        mode_prefix = {"RAG": "● RAG", "AI": "● AI", "SMART": "● SMART"}
        prefix = mode_prefix.get(mode, "●")
        short = query[:52] + "..." if len(query) > 52 else query
        li = QListWidgetItem(f"{prefix}  {short}")
        li.setData(Qt.ItemDataRole.UserRole, len(self.history) - 1)
        self.chat_history_list.addItem(li)
        self.chat_history_list.scrollToBottom()

        wc = len(raw.split())
        self.statusBar().showMessage(f"  Done — {wc} words generated")

    # ── HISTORY ───────────────────────────────
    def _load_history_item(self, item):
        idx = item.data(Qt.ItemDataRole.UserRole)
        if idx is not None and idx < len(self.history):
            self.output_display.setHtml(self.history[idx][3])

    def _filter_history(self, text):
        for i in range(self.chat_history_list.count()):
            it = self.chat_history_list.item(i)
            it.setHidden(text.lower() not in it.text().lower())

    # ── UPLOAD ────────────────────────────────
    def upload_file(self):
        item = self.projects.currentItem()
        if not item:
            QMessageBox.warning(self, "No Project", "Please select or create a project first.")
            return

        file, _ = QFileDialog.getOpenFileName(
            self, "Select File", "",
            "Supported Files (*.png *.jpg *.jpeg *.pdf *.docx *.txt "
            "*.py *.js *.ts *.html *.css *.md *.json *.csv)",
        )
        if not file:
            return

        self.upload_progress.setValue(0)
        self.upload_progress.show()
        self.upload_status.show()
        self.setEnabled(False)
        self.statusBar().showMessage("  Uploading file...")

        self.upload_worker = UploadWorker(file, item.text())
        self.upload_worker.progress.connect(self._upload_progress)
        self.upload_worker.finished.connect(self._upload_done)
        self.upload_worker.start()

    def _upload_progress(self, msg, pct):
        self.upload_progress.setValue(pct)
        self.upload_status.setText(msg)

    def _upload_done(self, result, fname):
        self.setEnabled(True)
        self.upload_progress.setValue(100)
        self.upload_status.setText(result)

        QTimer.singleShot(2000, lambda: (
            self.upload_progress.hide(),
            self.upload_status.hide(),
        ))

        self.output_display.setHtml(
            f"<p style='color:#059669;font-size:14px;font-family:Segoe UI;'>"
            f"✓ {result}</p>"
            f"<p style='color:#9ca3af;font-size:12px;font-family:Segoe UI;'>"
            f"File: {fname}</p>"
        )

        li = QListWidgetItem(f"📎  {fname}")
        li.setForeground(QColor("#8b5cf6"))
        self.chat_history_list.addItem(li)

        sel = self.projects.currentItem()
        if sel:
            self._show_project_stats(sel)

        self.statusBar().showMessage(f"  Uploaded: {fname}")

    # ── SAVE / EXPORT ─────────────────────────
    def save_txt(self):
        file, _ = QFileDialog.getSaveFileName(self, "Save as TXT", "", "Text Files (*.txt)")
        if file:
            with open(file, "w", encoding="utf-8") as f:
                f.write(self.output_display.toPlainText())
            self._log_save("TXT")

    def save_docx(self):
        file, _ = QFileDialog.getSaveFileName(self, "Save as DOCX", "", "Word Document (*.docx)")
        if not file:
            return
        try:
            import docx as docx_lib
            from docx.shared import Pt
            d = docx_lib.Document()
            d.styles['Normal'].font.name = 'Calibri'
            d.styles['Normal'].font.size = Pt(11)
            for line in self.output_display.toPlainText().split('\n'):
                if   line.startswith('# '):   d.add_heading(line[2:], 1)
                elif line.startswith('## '):  d.add_heading(line[3:], 2)
                elif line.startswith('### '): d.add_heading(line[4:], 3)
                elif line.startswith(('* ', '- ')): d.add_paragraph(line[2:], 'List Bullet')
                elif line.strip(): d.add_paragraph(line)
                else: d.add_paragraph('')
            d.save(file)
            self._log_save("DOCX")
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def export_pdf(self):
        try:
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
            from reportlab.lib.styles import getSampleStyleSheet
            from reportlab.lib.units import inch
            file, _ = QFileDialog.getSaveFileName(self, "Export PDF", "", "PDF Files (*.pdf)")
            if not file:
                return
            doc = SimpleDocTemplate(
                file, leftMargin=inch, rightMargin=inch,
                topMargin=inch, bottomMargin=inch,
            )
            styles = getSampleStyleSheet()
            content = []
            for line in self.output_display.toPlainText().split('\n'):
                s = line.strip()
                if not s:
                    content.append(Spacer(1, 0.1 * inch))
                elif s.startswith('# '):   content.append(Paragraph(s[2:],  styles['Heading1']))
                elif s.startswith('## '):  content.append(Paragraph(s[3:],  styles['Heading2']))
                elif s.startswith('### '): content.append(Paragraph(s[4:],  styles['Heading3']))
                elif s.startswith(('* ', '- ')):
                    content.append(Paragraph(f"• {s[2:]}", styles['Normal']))
                else:
                    content.append(Paragraph(s, styles['Normal']))
                    content.append(Spacer(1, 0.05 * inch))
            doc.build(content)
            self._log_save("PDF")
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def copy_output(self):
        QApplication.clipboard().setText(self.output_display.toPlainText())
        self.statusBar().showMessage("  Copied to clipboard")

    def _log_save(self, fmt):
        li = QListWidgetItem(f"💾  Saved as {fmt}")
        li.setForeground(QColor("#059669"))
        self.chat_history_list.addItem(li)
        self.statusBar().showMessage(f"  Saved as {fmt}")

    # ── UTIL ──────────────────────────────────
    def clear_fields(self):
        self.query_input.clear()
        self.output_display.clear()
        self.chat_history_list.clear()
        self.history.clear()
        self.statusBar().showMessage("  Cleared")

    def toggle_menu(self):
        self.menu.setVisible(not self.menu.isVisible())


# ══════════════════════════════════════════════
#  ENTRY POINT
# ══════════════════════════════════════════════
if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("Vector Synapse AI")

    splash = SplashScreen()
    splash.show()
    app.processEvents()

    def launch():
        splash.close()
        global window
        window = App()
        window.show()

    QTimer.singleShot(2600, launch)
    sys.exit(app.exec())