import sys
from PyQt6.QtWidgets import (
    QApplication, QWidget, QHBoxLayout, QVBoxLayout,
    QLabel, QPushButton, QTextEdit, QListWidget,
    QLineEdit, QComboBox, QFrame, QSizePolicy
)
from PyQt6.QtCore import Qt, QTimer


class UltraFinalUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Snap Snip Search - AI Documentation")
        self.setGeometry(100, 50, 1250, 720)

        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(12, 12, 12, 12)
        main_layout.setSpacing(10)

        # -------- TOP BAR --------
        top_bar = QHBoxLayout()

        self.menu_btn = QPushButton("☰")
        self.menu_btn.setFixedWidth(40)
        self.menu_btn.clicked.connect(self.toggle_menu)
        top_bar.addWidget(self.menu_btn)

        title = QLabel("AI Documentation Assistant")
        title.setStyleSheet("font-size: 20px; font-weight: bold;")
        top_bar.addWidget(title)

        top_bar.addStretch()

        status = QLabel("● Online")
        status.setStyleSheet("color: #22C55E; font-size: 12px;")
        top_bar.addWidget(status)

        main_layout.addLayout(top_bar)

        # -------- MAIN CONTENT --------
        content_layout = QHBoxLayout()
        content_layout.setSpacing(15)

        # -------- MENU --------
        self.menu_widget = self.create_card()
        menu_layout = QVBoxLayout()

        menu_layout.addWidget(QLabel("⚙ Settings"))
        menu_layout.addWidget(QPushButton("🎨 Theme"))
        menu_layout.addWidget(QPushButton("📁 Manage Projects"))
        menu_layout.addWidget(QPushButton("💾 Save"))
        menu_layout.addWidget(QPushButton("ℹ About"))
        menu_layout.addWidget(QPushButton("🚪 Exit"))

        self.menu_widget.setLayout(menu_layout)
        self.menu_widget.setFixedWidth(180)
        self.menu_widget.setVisible(False)

        # -------- LEFT PANEL --------
        left_widget = self.create_card()
        left = QVBoxLayout()

        left.addWidget(QLabel("📁 Projects", styleSheet="font-weight:bold;"))

        self.project_list = QListWidget()
        self.project_list.addItems(["Project_A", "Project_B"])
        left.addWidget(self.project_list)

        left.addWidget(QPushButton("➕ New Project"))
        left.addWidget(QPushButton("🗑 Delete Project"))

        left_widget.setLayout(left)
        left_widget.setFixedWidth(220)

        # -------- CENTER (CHAT AREA) --------
        center_widget = self.create_card()
        center = QVBoxLayout()

        self.mode_selector = QComboBox()
        self.mode_selector.addItems(["RAG Mode", "AI Only", "Smart Mode"])
        center.addWidget(self.mode_selector)

        # Chat area
        self.chat_area = QVBoxLayout()
        self.chat_area.setSpacing(10)

        chat_container = QWidget()
        chat_container.setLayout(self.chat_area)

        self.chat_box = QTextEdit()
        self.chat_box.setReadOnly(True)
        center.addWidget(self.chat_box)

        # Input
        self.query_box = QTextEdit()
        self.query_box.setFixedHeight(100)
        self.query_box.setPlaceholderText("Type your query...")
        center.addWidget(self.query_box)

        # Buttons
        btn_row = QHBoxLayout()

        self.generate_btn = QPushButton("⚡ Generate")
        self.generate_btn.clicked.connect(self.handle_generate)
        btn_row.addWidget(self.generate_btn)

        self.clear_btn = QPushButton("🧹 Clear")
        self.clear_btn.clicked.connect(self.clear_all)
        btn_row.addWidget(self.clear_btn)

        center.addLayout(btn_row)
        center_widget.setLayout(center)

        # -------- RIGHT PANEL --------
        right_widget = self.create_card()
        right = QVBoxLayout()

        right.addWidget(QLabel("📄 Output", styleSheet="font-weight:bold;"))

        self.output_box = QTextEdit()
        self.output_box.setReadOnly(True)
        right.addWidget(self.output_box)

        right_widget.setLayout(right)
        right_widget.setFixedWidth(300)

        # -------- ADD --------
        content_layout.addWidget(self.menu_widget)
        content_layout.addWidget(left_widget)
        content_layout.addWidget(center_widget)
        content_layout.addWidget(right_widget)

        main_layout.addLayout(content_layout)

        # -------- STATUS --------
        status = QLabel("⚡ Ready | AI Active")
        status.setStyleSheet("font-size: 11px; color:#94A3B8;")
        main_layout.addWidget(status)

        self.setLayout(main_layout)
        self.apply_styles()

    # -------- CARD --------
    def create_card(self):
        frame = QFrame()
        frame.setStyleSheet("""
            background: rgba(255,255,255,0.05);
            border-radius: 16px;
            border: 1px solid rgba(255,255,255,0.12);
        """)
        return frame

    # -------- MENU --------
    def toggle_menu(self):
        self.menu_widget.setVisible(not self.menu_widget.isVisible())

    # -------- GENERATE --------
    def handle_generate(self):
        item = self.project_list.currentItem()

        if item is None:
            self.output_box.setText("Select a project")
            return

        query = self.query_box.toPlainText()

        if not query.strip():
            return

        # show user message
        self.chat_box.append(f"🧑 You:\n{query}\n")

        self.output_box.setText("Generating... ⏳")

        try:
            from r_and_g import generate_documentation
            result = generate_documentation(item.text(), query)

            self.output_box.setText(result)

            # simulate typing
            self.typing_effect(result)

        except Exception as e:
            self.output_box.setText(str(e))

    # -------- TYPING EFFECT --------
    def typing_effect(self, text):
        self.current_text = text
        self.index = 0

        self.timer = QTimer()
        self.timer.timeout.connect(self.update_typing)
        self.timer.start(10)

    def update_typing(self):
        if self.index < len(self.current_text):
            self.chat_box.insertPlainText(self.current_text[self.index])
            self.index += 1
        else:
            self.chat_box.append("\n\n")
            self.timer.stop()

    # -------- CLEAR --------
    def clear_all(self):
        self.query_box.clear()
        self.output_box.clear()
        self.chat_box.clear()

    # -------- STYLE --------
    def apply_styles(self):
        self.setStyleSheet("""
            QWidget {
                background-color: #0F172A;
                color: #E2E8F0;
                font-family: Segoe UI;
            }

            QTextEdit, QListWidget {
                background: rgba(255,255,255,0.08);
                border-radius: 14px;
                padding: 10px;
                color: white;
            }

            QPushButton {
                background-color: rgba(37, 99, 235, 0.9);
                border-radius: 12px;
                padding: 8px;
                color: white;
            }

            QPushButton:hover {
                background-color: rgba(30, 64, 175, 1);
            }
        """)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = UltraFinalUI()
    window.show()
    sys.exit(app.exec())