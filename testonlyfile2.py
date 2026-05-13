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
    QSizePolicy, QSpacerItem
)
from PyQt6.QtCore import QThread, pyqtSignal, Qt
from PyQt6.QtGui import QFont, QColor
from PIL import Image
import pytesseract
import PyPDF2
import docx

pytesseract.pytesseract.tesseract_cmd = r"D:\Tesseract\tesseract.exe"


# -------- MARKDOWN → HTML CONVERTER --------
def markdown_to_html(text):
    lines = text.split('\n')
    html_lines = []
    in_list = False

    for line in lines:
        # headings
        if line.startswith('### '):
            if in_list:
                html_lines.append('</ul>')
                in_list = False
            html_lines.append(f"<h3 style='color:#67e8f9; margin:12px 0 4px 0;'>{line[4:]}</h3>")
        elif line.startswith('## '):
            if in_list:
                html_lines.append('</ul>')
                in_list = False
            html_lines.append(f"<h2 style='color:#38bdf8; margin:16px 0 6px 0; border-bottom:1px solid rgba(56,189,248,0.3); padding-bottom:4px;'>{line[3:]}</h2>")
        elif line.startswith('# '):
            if in_list:
                html_lines.append('</ul>')
                in_list = False
            html_lines.append(f"<h1 style='color:#7dd3fc; margin:20px 0 8px 0;'>{line[2:]}</h1>")

        # bullet points
        elif line.startswith('* ') or line.startswith('- '):
            if not in_list:
                html_lines.append("<ul style='margin:6px 0 6px 20px; padding:0;'>")
                in_list = True
            content = line[2:]
            content = apply_inline(content)
            html_lines.append(f"<li style='margin:3px 0; color:#e2e8f0;'>{content}</li>")

        # numbered list
        elif re.match(r'^\d+\. ', line):
            if in_list:
                html_lines.append('</ul>')
                in_list = False
            content = re.sub(r'^\d+\. ', '', line)
            content = apply_inline(content)
            html_lines.append(f"<p style='margin:4px 0; color:#e2e8f0;'>• {content}</p>")

        # empty line
        elif line.strip() == '':
            if in_list:
                html_lines.append('</ul>')
                in_list = False
            html_lines.append("<br>")

        # normal paragraph
        else:
            if in_list:
                html_lines.append('</ul>')
                in_list = False
            content = apply_inline(line)
            html_lines.append(f"<p style='margin:4px 0; color:#e2e8f0; line-height:1.6;'>{content}</p>")

    if in_list:
        html_lines.append('</ul>')

    return '\n'.join(html_lines)


def apply_inline(text):
    # bold
    text = re.sub(r'\*\*(.+?)\*\*', r"<b style='color:#f0f9ff;'>\1</b>", text)
    # italic
    text = re.sub(r'\*(.+?)\*', r"<i style='color:#bae6fd;'>\1</i>", text)
    # inline code
    text = re.sub(r'`(.+?)`', r"<code style='background:rgba(56,189,248,0.15); color:#67e8f9; padding:1px 5px; border-radius:4px; font-family:Consolas;'>\1</code>", text)
    return text


# -------- WORKER THREAD --------
class Worker(QThread):
    finished = pyqtSignal(str, str)  # (raw_text, html)

    def __init__(self, project, query, mode):
        super().__init__()
        self.project = project
        self.query = query
        self.mode = mode

    def run(self):
        try:
            raw = r_and_g.generate_documentation(
                self.project, self.query, mode=self.mode
            )

            mode_colors = {
                "RAG":   "#34d399",
                "AI":    "#38bdf8",
                "SMART": "#f472b6"
            }
            color = mode_colors.get(self.mode, "#ffffff")

            body_html = markdown_to_html(raw)

            html = f"""
<div style='font-family: "Segoe UI", sans-serif;'>
  <div style='margin-bottom:12px;'>
    <span style='background:rgba(56,189,248,0.15); color:{color}; padding:3px 10px; border-radius:20px; font-size:12px; font-weight:bold;'>
      {self.mode} MODE
    </span>
    <span style='color:#64748b; font-size:12px; margin-left:8px;'>Query: {self.query[:60]}{'...' if len(self.query)>60 else ''}</span>
  </div>
  <hr style='border:none; border-top:1px solid rgba(255,255,255,0.08); margin:8px 0 14px 0;'>
  {body_html}
</div>
"""
            self.finished.emit(raw, html)

        except Exception as e:
            err = f"❌ Error: {str(e)}"
            self.finished.emit(err, err)


# -------- MAIN UI --------
class App(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AI Documentation Assistant")
        self.setGeometry(80, 40, 1300, 760)
        self.history = []   # list of (query, mode, raw_text, html)
        self.init_ui()
        self.load_projects()

    def init_ui(self):
        main = QVBoxLayout()
        main.setSpacing(0)
        main.setContentsMargins(0, 0, 0, 0)

        # -------- TOP BAR --------
        topbar = QFrame()
        topbar.setObjectName("topbar")
        topbar.setFixedHeight(54)
        top = QHBoxLayout(topbar)
        top.setContentsMargins(16, 0, 16, 0)

        self.menu_btn = QPushButton("☰")
        self.menu_btn.setFixedSize(36, 36)
        self.menu_btn.setObjectName("iconBtn")
        self.menu_btn.clicked.connect(self.toggle_menu)
        top.addWidget(self.menu_btn)

        title = QLabel("AI Documentation Assistant")
        title.setObjectName("appTitle")
        top.addWidget(title)

        top.addStretch()

        mode_label = QLabel("Mode:")
        mode_label.setObjectName("modeLabel")
        top.addWidget(mode_label)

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

        # -------- BODY --------
        body = QHBoxLayout()
        body.setSpacing(10)
        body.setContentsMargins(12, 10, 12, 12)

        # -------- SIDE MENU --------
        self.menu = self.panel()
        self.menu.setFixedWidth(170)
        self.menu.setVisible(False)

        m = QVBoxLayout(self.menu)
        m.setSpacing(8)

        menu_title = QLabel("⚙  Options")
        menu_title.setObjectName("panelTitle")
        m.addWidget(menu_title)

        for label, fn in [("🗑  Delete Project", self.delete_project),
                           ("📤  Export PDF", self.export_pdf)]:
            b = QPushButton(label)
            b.setObjectName("sideBtn")
            b.clicked.connect(fn)
            m.addWidget(b)

        m.addStretch()

        # -------- LEFT — PROJECTS --------
        left = self.panel()
        left.setFixedWidth(195)
        l = QVBoxLayout(left)
        l.setSpacing(8)

        lbl = QLabel("📁  Projects")
        lbl.setObjectName("panelTitle")
        l.addWidget(lbl)

        self.projects = QListWidget()
        self.projects.setObjectName("projectList")
        l.addWidget(self.projects)

        btn_new = QPushButton("＋  New Project")
        btn_new.setObjectName("primaryBtn")
        btn_new.clicked.connect(self.create_project)
        l.addWidget(btn_new)

        # -------- CENTER — CHAT --------
        center = self.panel()
        center.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        c = QVBoxLayout(center)
        c.setSpacing(8)

        chat_lbl = QLabel("💬  Chat History")
        chat_lbl.setObjectName("panelTitle")
        c.addWidget(chat_lbl)

        self.chat_history_list = QListWidget()
        self.chat_history_list.setObjectName("chatList")
        self.chat_history_list.itemClicked.connect(self.load_history_item)
        c.addWidget(self.chat_history_list)

        query_lbl = QLabel("❓  Ask / Describe what to document")
        query_lbl.setObjectName("subLabel")
        c.addWidget(query_lbl)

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

        # -------- RIGHT — OUTPUT --------
        right = self.panel()
        right.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        r = QVBoxLayout(right)
        r.setSpacing(8)

        out_lbl = QLabel("📄  Generated Documentation")
        out_lbl.setObjectName("panelTitle")
        r.addWidget(out_lbl)

        self.output_display = QTextEdit(readOnly=True)
        self.output_display.setObjectName("outputBox")
        r.addWidget(self.output_display)

        # save row
        save_row = QHBoxLayout()
        save_row.setSpacing(6)
        for text, fn in [
            ("💾 Save TXT",  self.save_txt),
            ("📝 Save DOCX", self.save_docx),
            ("📋 Copy",      self.copy_output),
        ]:
            b = QPushButton(text)
            b.setObjectName("saveBtn")
            b.clicked.connect(fn)
            save_row.addWidget(b)
        r.addLayout(save_row)

        # -------- ASSEMBLE --------
        body.addWidget(self.menu)
        body.addWidget(left)
        body.addWidget(center)
        body.addWidget(right)

        main.addLayout(body)
        self.setLayout(main)
        self.apply_style()

    def panel(self):
        p = QFrame()
        p.setObjectName("glass")
        return p

    def apply_style(self):
        self.setStyleSheet("""
            /* ── Base ── */
            QWidget {
                background: #080f1f;
                color: #e2e8f0;
                font-family: 'Segoe UI', sans-serif;
                font-size: 13px;
            }

            /* ── Top Bar ── */
            #topbar {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 #0d1f3c, stop:1 #0a1628);
                border-bottom: 1px solid rgba(56,189,248,0.2);
            }
            #appTitle {
                font-size: 17px;
                font-weight: bold;
                color: #38bdf8;
                letter-spacing: 0.5px;
                margin-left: 10px;
            }
            #modeLabel {
                color: #64748b;
                font-size: 12px;
                margin-right: 4px;
            }

            /* ── Glass Panels ── */
            #glass {
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1,
                    stop:0 rgba(255,255,255,0.06),
                    stop:1 rgba(255,255,255,0.03));
                border-radius: 14px;
                border: 1px solid rgba(255,255,255,0.09);
                padding: 12px;
            }

            /* ── Labels ── */
            #panelTitle {
                font-size: 13px;
                font-weight: bold;
                color: #7dd3fc;
                padding-bottom: 4px;
                border-bottom: 1px solid rgba(125,211,252,0.2);
                margin-bottom: 6px;
            }
            #subLabel {
                font-size: 12px;
                color: #64748b;
            }

            /* ── Buttons ── */
            QPushButton {
                border-radius: 9px;
                padding: 7px 12px;
                font-size: 13px;
                font-weight: 500;
            }
            #primaryBtn {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 #0ea5e9, stop:1 #0284c7);
                color: white;
                border: none;
            }
            #primaryBtn:hover {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 #38bdf8, stop:1 #0ea5e9);
            }
            #primaryBtn:disabled { background: #1e3a5f; color: #475569; }

            #secondaryBtn {
                background: rgba(255,255,255,0.07);
                border: 1px solid rgba(255,255,255,0.1);
                color: #cbd5e1;
            }
            #secondaryBtn:hover {
                background: rgba(56,189,248,0.12);
                border-color: rgba(56,189,248,0.35);
                color: #38bdf8;
            }

            #saveBtn {
                background: rgba(255,255,255,0.05);
                border: 1px solid rgba(255,255,255,0.08);
                color: #94a3b8;
                font-size: 12px;
                padding: 5px 10px;
            }
            #saveBtn:hover {
                background: rgba(52,211,153,0.12);
                border-color: rgba(52,211,153,0.3);
                color: #34d399;
            }

            #sideBtn {
                background: rgba(255,255,255,0.05);
                border: 1px solid rgba(255,255,255,0.08);
                color: #94a3b8;
                text-align: left;
                padding-left: 10px;
            }
            #sideBtn:hover {
                background: rgba(248,113,113,0.12);
                border-color: rgba(248,113,113,0.3);
                color: #f87171;
            }

            #iconBtn {
                background: rgba(255,255,255,0.07);
                border: 1px solid rgba(255,255,255,0.1);
                border-radius: 8px;
                color: #94a3b8;
                font-size: 16px;
            }
            #iconBtn:hover { background: rgba(56,189,248,0.15); color: #38bdf8; }

            /* ── Inputs ── */
            QTextEdit, QListWidget {
                background: rgba(0,0,0,0.25);
                border: 1px solid rgba(255,255,255,0.08);
                border-radius: 10px;
                padding: 8px;
                color: #e2e8f0;
                selection-background-color: rgba(56,189,248,0.25);
            }
            QTextEdit:focus, #queryBox:focus {
                border-color: rgba(56,189,248,0.4);
            }

            /* ── Combo ── */
            #modeCombo {
                background: rgba(14,165,233,0.12);
                border: 1px solid rgba(56,189,248,0.3);
                border-radius: 8px;
                padding: 4px 8px;
                color: #38bdf8;
                font-weight: bold;
            }
            #modeCombo::drop-down { border: none; width: 20px; }
            QComboBox QAbstractItemView {
                background: #0d1f3c;
                border: 1px solid rgba(56,189,248,0.3);
                color: #e2e8f0;
                selection-background-color: rgba(56,189,248,0.2);
            }

            /* ── Lists ── */
            #projectList::item { padding: 7px 10px; border-radius: 8px; }
            #projectList::item:selected {
                background: rgba(56,189,248,0.18);
                color: #38bdf8;
            }
            #projectList::item:hover { background: rgba(255,255,255,0.06); }

            #chatList::item {
                padding: 8px 10px;
                border-radius: 8px;
                border-bottom: 1px solid rgba(255,255,255,0.04);
                color: #94a3b8;
            }
            #chatList::item:selected {
                background: rgba(56,189,248,0.15);
                color: #7dd3fc;
            }
            #chatList::item:hover { background: rgba(255,255,255,0.05); color: #e2e8f0; }

            /* ── Scrollbars ── */
            QScrollBar:vertical {
                background: transparent; width: 6px; margin: 0;
            }
            QScrollBar::handle:vertical {
                background: rgba(255,255,255,0.15); border-radius: 3px; min-height: 30px;
            }
            QScrollBar::handle:vertical:hover { background: rgba(56,189,248,0.4); }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
        """)

    # -------- PROJECT MANAGEMENT --------
    def load_projects(self):
        self.projects.clear()
        os.makedirs("projects", exist_ok=True)
        for p in sorted(os.listdir("projects")):
            if os.path.isdir(os.path.join("projects", p)):
                self.projects.addItem(p)

    def create_project(self):
        name, ok = QInputDialog.getText(self, "New Project", "Project name:")
        if ok and name.strip():
            os.makedirs(f"projects/{name.strip()}", exist_ok=True)
            self.load_projects()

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
            self.load_projects()

    # -------- GENERATE --------
    def run_generation(self):
        item = self.projects.currentItem()
        if not item:
            QMessageBox.warning(self, "No Project", "Please select or create a project first.")
            return

        q = self.query_input.toPlainText().strip()
        if not q:
            QMessageBox.warning(self, "Empty Query", "Please enter a question or topic.")
            return

        self.output_display.setHtml("<p style='color:#64748b;'>⏳ Generating documentation...</p>")
        self.setEnabled(False)

        self.worker = Worker(item.text(), q, self.mode_selector.currentText())
        self.worker.finished.connect(self.handle_result)
        self.worker.start()

    def handle_result(self, raw, html):
        self.setEnabled(True)
        self.output_display.setHtml(html)

        mode = self.mode_selector.currentText()
        query = self.query_input.toPlainText().strip()

        # store in history
        self.history.append((query, mode, raw, html))

        # add to chat history list
        mode_icons = {"RAG": "🟢", "AI": "🔵", "SMART": "🟣"}
        icon = mode_icons.get(mode, "⚪")
        short_q = query[:55] + "..." if len(query) > 55 else query
        item = QListWidgetItem(f"{icon} [{mode}]  {short_q}")
        item.setData(Qt.ItemDataRole.UserRole, len(self.history) - 1)
        self.chat_history_list.addItem(item)
        self.chat_history_list.scrollToBottom()

    def load_history_item(self, item):
        idx = item.data(Qt.ItemDataRole.UserRole)
        if idx is not None and idx < len(self.history):
            _, _, _, html = self.history[idx]
            self.output_display.setHtml(html)

    # -------- FILE UPLOAD --------
    def upload_file(self):
        item = self.projects.currentItem()
        if not item:
            QMessageBox.warning(self, "No Project", "Please select or create a project first.")
            return

        file, _ = QFileDialog.getOpenFileName(
            self, "Select File", "",
            "Supported Files (*.png *.jpg *.jpeg *.pdf *.docx *.txt *.py *.js *.ts *.html *.css *.md *.json *.csv)"
        )
        if not file:
            return

        text = ""
        try:
            self.output_display.setHtml("<p style='color:#64748b;'>⏳ Processing file...</p>")

            if file.lower().endswith((".png", ".jpg", ".jpeg")):
                img = Image.open(file).convert("L")
                text = pytesseract.image_to_string(img, config="--psm 6")
                if not text.strip():
                    self.output_display.setText("⚠ No text detected in image.")
                    return

            elif file.lower().endswith(".pdf"):
                with open(file, "rb") as f:
                    for page in PyPDF2.PdfReader(f).pages:
                        text += page.extract_text() or ""
                if not text.strip():
                    self.output_display.setText("⚠ Could not extract text from PDF.")
                    return

            elif file.lower().endswith(".docx"):
                text = "\n".join([p.text for p in docx.Document(file).paragraphs])

            else:
                with open(file, "r", encoding="utf-8", errors="ignore") as f:
                    text = f.read()

            if not text.strip():
                self.output_display.setText("⚠ File appears empty.")
                return

            from store_memory import store_project_memory
            result = store_project_memory(item.text(), text)

            fname = os.path.basename(file)
            self.output_display.setHtml(
                f"<p style='color:#34d399; font-size:14px;'>✅ {result}</p>"
                f"<p style='color:#64748b; font-size:12px;'>File: {fname}</p>"
            )

            # log in chat history
            log_item = QListWidgetItem(f"📎  Uploaded: {fname}")
            log_item.setForeground(QColor("#f472b6"))
            self.chat_history_list.addItem(log_item)

        except Exception as e:
            self.output_display.setText(f"❌ Upload Error: {str(e)}")

    # -------- SAVE / EXPORT --------
    def save_txt(self):
        file, _ = QFileDialog.getSaveFileName(self, "Save as TXT", "", "Text Files (*.txt)")
        if file:
            with open(file, "w", encoding="utf-8") as f:
                f.write(self.output_display.toPlainText())
            self._show_saved("TXT")

    def save_docx(self):
        file, _ = QFileDialog.getSaveFileName(self, "Save as DOCX", "", "Word Document (*.docx)")
        if not file:
            return
        try:
            import docx as docx_lib
            from docx.shared import Pt, RGBColor
            from docx.enum.text import WD_ALIGN_PARAGRAPH

            doc = docx_lib.Document()

            # style the document
            style = doc.styles['Normal']
            style.font.name = 'Calibri'
            style.font.size = Pt(11)

            raw = self.output_display.toPlainText()
            for line in raw.split('\n'):
                if line.startswith('# '):
                    p = doc.add_heading(line[2:], level=1)
                elif line.startswith('## '):
                    p = doc.add_heading(line[3:], level=2)
                elif line.startswith('### '):
                    p = doc.add_heading(line[4:], level=3)
                elif line.startswith('* ') or line.startswith('- '):
                    doc.add_paragraph(line[2:], style='List Bullet')
                elif line.strip():
                    doc.add_paragraph(line)
                else:
                    doc.add_paragraph('')

            doc.save(file)
            self._show_saved("DOCX")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not save DOCX:\n{str(e)}")

    def export_pdf(self):
        try:
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.units import inch
            from reportlab.lib import colors

            file, _ = QFileDialog.getSaveFileName(self, "Export PDF", "", "PDF Files (*.pdf)")
            if not file:
                return

            doc = SimpleDocTemplate(file, leftMargin=inch, rightMargin=inch,
                                    topMargin=inch, bottomMargin=inch)
            styles = getSampleStyleSheet()
            content = []

            for line in self.output_display.toPlainText().split('\n'):
                stripped = line.strip()
                if not stripped:
                    content.append(Spacer(1, 0.1 * inch))
                elif stripped.startswith('# '):
                    content.append(Paragraph(stripped[2:], styles['Heading1']))
                elif stripped.startswith('## '):
                    content.append(Paragraph(stripped[3:], styles['Heading2']))
                elif stripped.startswith('### '):
                    content.append(Paragraph(stripped[4:], styles['Heading3']))
                elif stripped.startswith('* ') or stripped.startswith('- '):
                    content.append(Paragraph(f"• {stripped[2:]}", styles['Normal']))
                else:
                    content.append(Paragraph(stripped, styles['Normal']))
                    content.append(Spacer(1, 0.05 * inch))

            doc.build(content)
            self._show_saved("PDF")

        except Exception as e:
            QMessageBox.critical(self, "Error", f"PDF export failed:\n{str(e)}")

    def copy_output(self):
        QApplication.clipboard().setText(self.output_display.toPlainText())
        log = QListWidgetItem("📋  Copied to clipboard")
        log.setForeground(QColor("#34d399"))
        self.chat_history_list.addItem(log)

    def _show_saved(self, fmt):
        log = QListWidgetItem(f"💾  Saved as {fmt}")
        log.setForeground(QColor("#34d399"))
        self.chat_history_list.addItem(log)

    # -------- UTIL --------
    def clear_fields(self):
        self.query_input.clear()
        self.output_display.clear()
        self.chat_history_list.clear()
        self.history.clear()

    def toggle_menu(self):
        self.menu.setVisible(not self.menu.isVisible())


# -------- RUN --------
if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = App()
    window.show()
    sys.exit(app.exec())