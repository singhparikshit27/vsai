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
    QSizePolicy, QProgressBar, QLineEdit, QStatusBar, QMainWindow
)
from PyQt6.QtCore import QThread, pyqtSignal, Qt, QTimer, QPropertyAnimation, QEasingCurve
from PyQt6.QtGui import QFont, QColor, QKeySequence, QShortcut, QIcon, QPixmap, QPainter, QLinearGradient, QBrush
from PIL import Image
import pytesseract
import PyPDF2
import docx
import pickle

pytesseract.pytesseract.tesseract_cmd = r"D:\Tesseract\tesseract.exe"


# ══════════════════════════════════════════════
#  SPLASH SCREEN
# ══════════════════════════════════════════════
class SplashScreen(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setFixedSize(520, 300)
        self.center()
        self.setStyleSheet("background: #080f1f;")

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(10)

        # logo text
        logo = QLabel("VSAI")
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setStyleSheet("""
            font-size: 64px;
            font-weight: 900;
            font-family: 'Segoe UI';
            color: transparent;
            background: transparent;
        """)
        # gradient via rich text trick
        logo = QLabel("<span style='color:#38bdf8;'>VS</span><span style='color:#7dd3fc;'>AI</span>")
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setStyleSheet("font-size: 68px; font-weight: 900; font-family: 'Segoe UI';")
        layout.addWidget(logo)

        title = QLabel("Vector Synapse AI")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #e2e8f0; font-family: 'Segoe UI';")
        layout.addWidget(title)

        subtitle = QLabel("AI Enhanced Multimodal Documentation Generator")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setStyleSheet("font-size: 13px; color: #64748b; font-family: 'Segoe UI';")
        layout.addWidget(subtitle)

        layout.addSpacing(20)

        # progress bar
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(4)
        self.progress.setStyleSheet("""
            QProgressBar { background: rgba(255,255,255,0.08); border-radius: 2px; border: none; }
            QProgressBar::chunk { background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                stop:0 #0ea5e9, stop:1 #7dd3fc); border-radius: 2px; }
        """)
        layout.addWidget(self.progress)

        self.status_lbl = QLabel("Initializing...")
        self.status_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_lbl.setStyleSheet("font-size: 11px; color: #38bdf8; font-family: 'Segoe UI';")
        layout.addWidget(self.status_lbl)

        # animate progress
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
            (screen.height() - self.height()) // 2
        )


# ══════════════════════════════════════════════
#  MARKDOWN → HTML
# ══════════════════════════════════════════════
def markdown_to_html(text):
    lines = text.split('\n')
    html_lines = []
    in_list = False
    in_code_block = False
    code_buffer = []

    for line in lines:
        # fenced code block
        if line.strip().startswith('```'):
            if not in_code_block:
                in_code_block = True
                code_buffer = []
            else:
                in_code_block = False
                code = '\n'.join(code_buffer)
                code = code.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
                html_lines.append(
                    f"<pre style='background:rgba(0,0,0,0.4); border:1px solid rgba(56,189,248,0.2); "
                    f"border-radius:8px; padding:12px; font-family:Consolas,monospace; font-size:12px; "
                    f"color:#67e8f9; margin:10px 0; overflow-x:auto;'><code>{code}</code></pre>"
                )
            continue

        if in_code_block:
            code_buffer.append(line)
            continue

        if line.startswith('### '):
            if in_list: html_lines.append('</ul>'); in_list = False
            html_lines.append(f"<h3 style='color:#67e8f9;margin:12px 0 4px 0;font-size:14px;'>{apply_inline(line[4:])}</h3>")
        elif line.startswith('## '):
            if in_list: html_lines.append('</ul>'); in_list = False
            html_lines.append(f"<h2 style='color:#38bdf8;margin:16px 0 6px 0;font-size:16px;"
                              f"border-bottom:1px solid rgba(56,189,248,0.25);padding-bottom:5px;'>{apply_inline(line[3:])}</h2>")
        elif line.startswith('# '):
            if in_list: html_lines.append('</ul>'); in_list = False
            html_lines.append(f"<h1 style='color:#7dd3fc;margin:20px 0 8px 0;font-size:18px;'>{apply_inline(line[2:])}</h1>")
        elif line.startswith('* ') or line.startswith('- '):
            if not in_list:
                html_lines.append("<ul style='margin:6px 0 6px 20px;padding:0;'>")
                in_list = True
            html_lines.append(f"<li style='margin:4px 0;color:#e2e8f0;line-height:1.6;'>{apply_inline(line[2:])}</li>")
        elif re.match(r'^\d+\. ', line):
            if in_list: html_lines.append('</ul>'); in_list = False
            content = re.sub(r'^\d+\. ', '', line)
            html_lines.append(f"<p style='margin:4px 0;color:#e2e8f0;'>• {apply_inline(content)}</p>")
        elif line.strip() == '':
            if in_list: html_lines.append('</ul>'); in_list = False
            html_lines.append("<br>")
        else:
            if in_list: html_lines.append('</ul>'); in_list = False
            html_lines.append(f"<p style='margin:4px 0;color:#e2e8f0;line-height:1.6;'>{apply_inline(line)}</p>")

    if in_list:
        html_lines.append('</ul>')

    return '\n'.join(html_lines)


def apply_inline(text):
    text = re.sub(r'\*\*(.+?)\*\*', r"<b style='color:#f0f9ff;'>\1</b>", text)
    text = re.sub(r'\*(.+?)\*',     r"<i style='color:#bae6fd;'>\1</i>", text)
    text = re.sub(r'`(.+?)`',
                  r"<code style='background:rgba(56,189,248,0.15);color:#67e8f9;"
                  r"padding:1px 5px;border-radius:4px;font-family:Consolas;'>\1</code>", text)
    return text


# ══════════════════════════════════════════════
#  UPLOAD WORKER (with progress signals)
# ══════════════════════════════════════════════
class UploadWorker(QThread):
    progress = pyqtSignal(str, int)   # (message, percent)
    finished = pyqtSignal(str, str)   # (status_msg, filename)

    def __init__(self, file, project_name):
        super().__init__()
        self.file = file
        self.project_name = project_name

    def run(self):
        try:
            fname = os.path.basename(self.file)
            self.progress.emit("📂 Reading file...", 15)
            text = ""

            if self.file.lower().endswith((".png", ".jpg", ".jpeg")):
                self.progress.emit("🔍 Running OCR...", 35)
                img = Image.open(self.file).convert("L")
                text = pytesseract.image_to_string(img, config="--psm 6")
                if not text.strip():
                    self.finished.emit("⚠ No text detected in image.", fname)
                    return

            elif self.file.lower().endswith(".pdf"):
                self.progress.emit("📄 Extracting PDF text...", 35)
                with open(self.file, "rb") as f:
                    for page in PyPDF2.PdfReader(f).pages:
                        text += page.extract_text() or ""
                if not text.strip():
                    self.finished.emit("⚠ Could not extract text from PDF.", fname)
                    return

            elif self.file.lower().endswith(".docx"):
                self.progress.emit("📝 Reading DOCX...", 35)
                text = "\n".join([p.text for p in docx.Document(self.file).paragraphs])

            else:
                self.progress.emit("💻 Reading file...", 35)
                with open(self.file, "r", encoding="utf-8", errors="ignore") as f:
                    text = f.read()

            if not text.strip():
                self.finished.emit("⚠ File appears empty.", fname)
                return

            self.progress.emit("✂️ Chunking text...", 60)
            from store_memory import store_project_memory

            self.progress.emit("🧠 Generating embeddings...", 80)
            result = store_project_memory(self.project_name, text)

            self.progress.emit("💾 Saving to index...", 95)
            self.finished.emit(result, fname)

        except Exception as e:
            self.finished.emit(f"❌ Error: {str(e)}", "")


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

            mode_colors = {"RAG": "#34d399", "AI": "#38bdf8", "SMART": "#f472b6"}
            color = mode_colors.get(self.mode, "#ffffff")
            body_html = markdown_to_html(raw)

            word_count = len(raw.split())
            short_q = self.query[:60] + ("..." if len(self.query) > 60 else "")

            html = f"""
<div style='font-family:"Segoe UI",sans-serif;'>
  <div style='margin-bottom:10px; display:flex; align-items:center; gap:8px;'>
    <span style='background:rgba(56,189,248,0.12);color:{color};padding:3px 12px;
                 border-radius:20px;font-size:11px;font-weight:bold;'>{self.mode} MODE</span>
    <span style='color:#475569;font-size:11px;'>"{short_q}"</span>
    <span style='color:#334155;font-size:11px;margin-left:auto;'>📝 {word_count} words</span>
  </div>
  <hr style='border:none;border-top:1px solid rgba(255,255,255,0.07);margin:8px 0 14px 0;'>
  {body_html}
</div>"""
            self.finished.emit(raw, html)

        except Exception as e:
            err = f"❌ Error: {str(e)}"
            self.finished.emit(err, err)


# ══════════════════════════════════════════════
#  LOADING DOTS WIDGET
# ══════════════════════════════════════════════
class LoadingDots(QLabel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet("color:#38bdf8; font-size:13px; background:transparent;")
        self._dots = 0
        self._timer = QTimer()
        self._timer.timeout.connect(self._tick)
        self._base = "Generating"

    def start(self, msg="Generating"):
        self._base = msg
        self._dots = 0
        self._timer.start(400)
        self.setText(f"{self._base}")
        self.show()

    def stop(self):
        self._timer.stop()
        self.hide()

    def _tick(self):
        self._dots = (self._dots + 1) % 4
        self.setText(f"{self._base}{'.' * self._dots}")


# ══════════════════════════════════════════════
#  MAIN APP
# ══════════════════════════════════════════════
class App(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Vector Synapse AI")
        self.setGeometry(80, 40, 1340, 780)
        self.history = []
        self._init_ui()
        self._load_projects()
        self._setup_shortcuts()

        # status bar
        self.statusBar().showMessage("  ✅  Vector Synapse AI — Ready")
        self.statusBar().setStyleSheet(
            "QStatusBar { background:#080f1f; color:#475569; font-size:11px; "
            "border-top:1px solid rgba(255,255,255,0.06); }"
        )

    def _setup_shortcuts(self):
        # Ctrl+Enter → Generate
        sc = QShortcut(QKeySequence("Ctrl+Return"), self)
        sc.activated.connect(self.run_generation)

    # ── UI BUILD ──────────────────────────────
    def _init_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        main = QVBoxLayout(root)
        main.setSpacing(0)
        main.setContentsMargins(0, 0, 0, 0)

        # TOP BAR
        topbar = QFrame()
        topbar.setObjectName("topbar")
        topbar.setFixedHeight(56)
        top = QHBoxLayout(topbar)
        top.setContentsMargins(16, 0, 16, 0)
        top.setSpacing(10)

        self.menu_btn = QPushButton("☰")
        self.menu_btn.setFixedSize(36, 36)
        self.menu_btn.setObjectName("iconBtn")
        self.menu_btn.clicked.connect(self.toggle_menu)
        top.addWidget(self.menu_btn)

        brand = QLabel("<span style='color:#38bdf8;font-weight:900;'>VS</span>"
                       "<span style='color:#7dd3fc;font-weight:900;'>AI</span>"
                       "<span style='color:#475569;font-weight:400;font-size:13px;'>"
                       "  ·  Vector Synapse AI</span>")
        brand.setStyleSheet("font-size:18px; font-family:'Segoe UI';")
        top.addWidget(brand)
        top.addStretch()

        mode_lbl = QLabel("Mode:")
        mode_lbl.setStyleSheet("color:#475569; font-size:12px;")
        top.addWidget(mode_lbl)

        self.mode_selector = QComboBox()
        self.mode_selector.addItems(["RAG", "AI", "SMART"])
        self.mode_selector.setObjectName("modeCombo")
        self.mode_selector.setFixedWidth(100)
        self.mode_selector.setToolTip(
            "RAG: Strict — only uploaded content\n"
            "AI: Free — general AI knowledge\n"
            "SMART: Mix — uploaded content + AI"
        )
        top.addWidget(self.mode_selector)

        main.addWidget(topbar)

        # BODY
        body = QHBoxLayout()
        body.setSpacing(10)
        body.setContentsMargins(12, 10, 12, 10)

        # SIDE MENU
        self.menu = self._panel()
        self.menu.setFixedWidth(170)
        self.menu.setVisible(False)
        m = QVBoxLayout(self.menu)
        m.setSpacing(8)
        m.addWidget(self._panel_title("⚙  Options"))
        for lbl, fn in [("🗑  Delete Project", self.delete_project),
                         ("📤  Export PDF",     self.export_pdf)]:
            b = QPushButton(lbl)
            b.setObjectName("sideBtn")
            b.clicked.connect(fn)
            m.addWidget(b)
        m.addStretch()

        # LEFT — PROJECTS
        left = self._panel()
        left.setFixedWidth(195)
        l = QVBoxLayout(left)
        l.setSpacing(8)
        l.addWidget(self._panel_title("📁  Projects"))

        self.projects = QListWidget()
        self.projects.setObjectName("projectList")
        self.projects.itemClicked.connect(self._show_project_stats)
        l.addWidget(self.projects)

        # project stats card
        self.stats_card = QLabel("")
        self.stats_card.setObjectName("statsCard")
        self.stats_card.setWordWrap(True)
        self.stats_card.hide()
        l.addWidget(self.stats_card)

        btn_new = QPushButton("＋  New Project")
        btn_new.setObjectName("primaryBtn")
        btn_new.clicked.connect(self.create_project)
        l.addWidget(btn_new)

        # CENTER — CHAT
        center = self._panel()
        center.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        c = QVBoxLayout(center)
        c.setSpacing(8)
        c.addWidget(self._panel_title("💬  Chat History"))

        # search bar
        self.search_bar = QLineEdit()
        self.search_bar.setObjectName("searchBar")
        self.search_bar.setPlaceholderText("🔍  Search history...")
        self.search_bar.setFixedHeight(32)
        self.search_bar.textChanged.connect(self._filter_history)
        c.addWidget(self.search_bar)

        self.chat_history_list = QListWidget()
        self.chat_history_list.setObjectName("chatList")
        self.chat_history_list.itemClicked.connect(self._load_history_item)
        c.addWidget(self.chat_history_list)

        c.addWidget(self._sub_label("❓  Ask / Describe what to document  "
                                    "<span style='color:#334155;font-size:11px;'>(Ctrl+Enter to generate)</span>"))

        self.query_input = QTextEdit()
        self.query_input.setFixedHeight(88)
        self.query_input.setObjectName("queryBox")
        self.query_input.setPlaceholderText("e.g. Generate documentation for the login function...")
        c.addWidget(self.query_input)

        row = QHBoxLayout()
        row.setSpacing(8)
        for text, fn, obj in [
            ("⚡  Generate", self.run_generation, "primaryBtn"),
            ("🧹  Clear",    self.clear_fields,   "secondaryBtn"),
            ("📎  Upload",   self.upload_file,     "secondaryBtn"),
        ]:
            b = QPushButton(text)
            b.setObjectName(obj)
            b.clicked.connect(fn)
            row.addWidget(b)
        c.addLayout(row)

        # RIGHT — OUTPUT
        right = self._panel()
        right.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        r = QVBoxLayout(right)
        r.setSpacing(8)
        r.addWidget(self._panel_title("📄  Generated Documentation"))

        # loading dots
        self.loading_dots = LoadingDots()
        self.loading_dots.hide()
        r.addWidget(self.loading_dots)

        # upload progress
        self.upload_progress = QProgressBar()
        self.upload_progress.setRange(0, 100)
        self.upload_progress.setTextVisible(False)
        self.upload_progress.setFixedHeight(4)
        self.upload_progress.setStyleSheet("""
            QProgressBar { background:rgba(255,255,255,0.06); border-radius:2px; border:none; }
            QProgressBar::chunk { background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                stop:0 #f472b6, stop:1 #38bdf8); border-radius:2px; }
        """)
        self.upload_progress.hide()
        r.addWidget(self.upload_progress)

        self.upload_status = QLabel("")
        self.upload_status.setStyleSheet("color:#64748b; font-size:11px;")
        self.upload_status.hide()
        r.addWidget(self.upload_status)

        self.output_display = QTextEdit(readOnly=True)
        self.output_display.setObjectName("outputBox")
        r.addWidget(self.output_display)

        save_row = QHBoxLayout()
        save_row.setSpacing(6)
        for text, fn in [
            ("💾 Save TXT",  self.save_txt),
            ("📝 Save DOCX", self.save_docx),
            ("📤 Export PDF",self.export_pdf),
            ("📋 Copy",      self.copy_output),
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

    def _panel(self):
        p = QFrame()
        p.setObjectName("glass")
        return p

    def _panel_title(self, text):
        l = QLabel(text)
        l.setObjectName("panelTitle")
        return l

    def _sub_label(self, text):
        l = QLabel(text)
        l.setObjectName("subLabel")
        return l

    def _apply_style(self):
        self.setStyleSheet("""
            QMainWindow, QWidget { background:#080f1f; color:#e2e8f0;
                                   font-family:'Segoe UI',sans-serif; font-size:13px; }

            #topbar { background:qlineargradient(x1:0,y1:0,x2:1,y2:0,
                          stop:0 #0d1f3c,stop:1 #0a1628);
                      border-bottom:1px solid rgba(56,189,248,0.18); }

            #glass { background:qlineargradient(x1:0,y1:0,x2:0,y2:1,
                         stop:0 rgba(255,255,255,0.055),stop:1 rgba(255,255,255,0.025));
                     border-radius:14px; border:1px solid rgba(255,255,255,0.08); padding:12px; }

            #panelTitle { font-size:13px; font-weight:bold; color:#7dd3fc;
                          padding-bottom:5px; border-bottom:1px solid rgba(125,211,252,0.18);
                          margin-bottom:4px; }
            #subLabel   { font-size:12px; color:#475569; }

            #statsCard  { background:rgba(56,189,248,0.07); border:1px solid rgba(56,189,248,0.2);
                          border-radius:8px; padding:8px; font-size:11px; color:#7dd3fc;
                          line-height:1.6; }

            QPushButton { border-radius:9px; padding:7px 12px;
                          font-size:13px; font-weight:500; }

            #primaryBtn { background:qlineargradient(x1:0,y1:0,x2:1,y2:0,
                              stop:0 #0ea5e9,stop:1 #0284c7);
                          color:white; border:none; }
            #primaryBtn:hover { background:qlineargradient(x1:0,y1:0,x2:1,y2:0,
                                    stop:0 #38bdf8,stop:1 #0ea5e9); }
            #primaryBtn:disabled { background:#1e3a5f; color:#475569; }

            #secondaryBtn { background:rgba(255,255,255,0.06);
                            border:1px solid rgba(255,255,255,0.09); color:#cbd5e1; }
            #secondaryBtn:hover { background:rgba(56,189,248,0.1);
                                  border-color:rgba(56,189,248,0.3); color:#38bdf8; }

            #saveBtn { background:rgba(255,255,255,0.04); border:1px solid rgba(255,255,255,0.07);
                       color:#64748b; font-size:12px; padding:5px 10px; }
            #saveBtn:hover { background:rgba(52,211,153,0.1);
                             border-color:rgba(52,211,153,0.28); color:#34d399; }

            #sideBtn { background:rgba(255,255,255,0.04); border:1px solid rgba(255,255,255,0.07);
                       color:#94a3b8; text-align:left; padding-left:10px; }
            #sideBtn:hover { background:rgba(248,113,113,0.1);
                             border-color:rgba(248,113,113,0.28); color:#f87171; }

            #iconBtn { background:rgba(255,255,255,0.06); border:1px solid rgba(255,255,255,0.09);
                       border-radius:8px; color:#94a3b8; font-size:16px; }
            #iconBtn:hover { background:rgba(56,189,248,0.12); color:#38bdf8; }

            QTextEdit, QListWidget { background:rgba(0,0,0,0.22);
                                     border:1px solid rgba(255,255,255,0.07);
                                     border-radius:10px; padding:8px; color:#e2e8f0;
                                     selection-background-color:rgba(56,189,248,0.22); }
            #queryBox:focus { border-color:rgba(56,189,248,0.38); }

            #searchBar { background:rgba(0,0,0,0.2); border:1px solid rgba(255,255,255,0.07);
                         border-radius:8px; padding:4px 10px; color:#94a3b8; font-size:12px; }
            #searchBar:focus { border-color:rgba(56,189,248,0.3); color:#e2e8f0; }

            #modeCombo { background:rgba(14,165,233,0.1); border:1px solid rgba(56,189,248,0.28);
                         border-radius:8px; padding:4px 8px; color:#38bdf8; font-weight:bold; }
            #modeCombo::drop-down { border:none; width:20px; }
            QComboBox QAbstractItemView { background:#0d1f3c; border:1px solid rgba(56,189,248,0.28);
                                          color:#e2e8f0;
                                          selection-background-color:rgba(56,189,248,0.18); }

            #projectList::item { padding:7px 10px; border-radius:8px; }
            #projectList::item:selected { background:rgba(56,189,248,0.16); color:#38bdf8; }
            #projectList::item:hover    { background:rgba(255,255,255,0.05); }

            #chatList::item { padding:8px 10px; border-radius:8px;
                              border-bottom:1px solid rgba(255,255,255,0.03); color:#64748b; }
            #chatList::item:selected { background:rgba(56,189,248,0.13); color:#7dd3fc; }
            #chatList::item:hover    { background:rgba(255,255,255,0.04); color:#e2e8f0; }

            QScrollBar:vertical { background:transparent; width:5px; margin:0; }
            QScrollBar::handle:vertical { background:rgba(255,255,255,0.12);
                                          border-radius:3px; min-height:30px; }
            QScrollBar::handle:vertical:hover { background:rgba(56,189,248,0.35); }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0; }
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
                f"📦 {chunk_count} chunks stored<br>"
                f"💽 {size_kb} KB index size"
            )
        else:
            self.stats_card.setText(f"<b>{item.text()}</b><br>📭 No files uploaded yet")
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
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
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
        self.statusBar().showMessage("  ⏳  Generating documentation...")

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

        icons = {"RAG": "🟢", "AI": "🔵", "SMART": "🟣"}
        icon  = icons.get(mode, "⚪")
        short = query[:52] + "..." if len(query) > 52 else query
        li = QListWidgetItem(f"{icon} [{mode}]  {short}")
        li.setData(Qt.ItemDataRole.UserRole, len(self.history) - 1)
        self.chat_history_list.addItem(li)
        self.chat_history_list.scrollToBottom()

        wc = len(raw.split())
        self.statusBar().showMessage(f"  ✅  Done — {wc} words generated")

    # ── HISTORY ───────────────────────────────
    def _load_history_item(self, item):
        idx = item.data(Qt.ItemDataRole.UserRole)
        if idx is not None and idx < len(self.history):
            self.output_display.setHtml(self.history[idx][3])

    def _filter_history(self, text):
        for i in range(self.chat_history_list.count()):
            item = self.chat_history_list.item(i)
            item.setHidden(text.lower() not in item.text().lower())

    # ── UPLOAD ────────────────────────────────
    def upload_file(self):
        item = self.projects.currentItem()
        if not item:
            QMessageBox.warning(self, "No Project", "Please select or create a project first.")
            return

        file, _ = QFileDialog.getOpenFileName(
            self, "Select File", "",
            "Supported Files (*.png *.jpg *.jpeg *.pdf *.docx *.txt "
            "*.py *.js *.ts *.html *.css *.md *.json *.csv)"
        )
        if not file:
            return

        self.upload_progress.setValue(0)
        self.upload_progress.show()
        self.upload_status.show()
        self.setEnabled(False)
        self.statusBar().showMessage("  📎  Uploading file...")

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
            self.upload_status.hide()
        ))

        self.output_display.setHtml(
            f"<p style='color:#34d399;font-size:14px;'>✅ {result}</p>"
            f"<p style='color:#475569;font-size:12px;'>File: {fname}</p>"
        )

        li = QListWidgetItem(f"📎  Uploaded: {fname}")
        li.setForeground(QColor("#f472b6"))
        self.chat_history_list.addItem(li)

        # refresh stats
        sel = self.projects.currentItem()
        if sel:
            self._show_project_stats(sel)

        self.statusBar().showMessage(f"  ✅  Uploaded: {fname}")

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
            doc = SimpleDocTemplate(file, leftMargin=inch, rightMargin=inch,
                                    topMargin=inch, bottomMargin=inch)
            styles = getSampleStyleSheet()
            content = []
            for line in self.output_display.toPlainText().split('\n'):
                s = line.strip()
                if not s:
                    content.append(Spacer(1, 0.1*inch))
                elif s.startswith('# '):   content.append(Paragraph(s[2:],  styles['Heading1']))
                elif s.startswith('## '):  content.append(Paragraph(s[3:],  styles['Heading2']))
                elif s.startswith('### '): content.append(Paragraph(s[4:],  styles['Heading3']))
                elif s.startswith(('* ', '- ')):
                    content.append(Paragraph(f"• {s[2:]}", styles['Normal']))
                else:
                    content.append(Paragraph(s, styles['Normal']))
                    content.append(Spacer(1, 0.05*inch))
            doc.build(content)
            self._log_save("PDF")
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def copy_output(self):
        QApplication.clipboard().setText(self.output_display.toPlainText())
        self.statusBar().showMessage("  📋  Copied to clipboard")

    def _log_save(self, fmt):
        li = QListWidgetItem(f"💾  Saved as {fmt}")
        li.setForeground(QColor("#34d399"))
        self.chat_history_list.addItem(li)
        self.statusBar().showMessage(f"  💾  Saved as {fmt}")

    # ── UTIL ──────────────────────────────────
    def clear_fields(self):
        self.query_input.clear()
        self.output_display.clear()
        self.chat_history_list.clear()
        self.history.clear()
        self.statusBar().showMessage("  🧹  Cleared")

    def toggle_menu(self):
        self.menu.setVisible(not self.menu.isVisible())


# ══════════════════════════════════════════════
#  ENTRY POINT
# ══════════════════════════════════════════════
if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("Vector Synapse AI")

    # show splash
    splash = SplashScreen()
    splash.show()
    app.processEvents()

    # load main window after splash
    def launch():
        splash.close()
        global window
        window = App()
        window.show()

    QTimer.singleShot(2600, launch)
    sys.exit(app.exec())