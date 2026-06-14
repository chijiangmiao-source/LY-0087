from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QStackedWidget, QLabel, QFrame
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont

from views.sample_list import SampleListPage
from views.failure_analysis import FailureAnalysisPage
from views.stats_page import StatsPage


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("旧衣改造工作室 - 版型试样记录板")
        self.setMinimumSize(1200, 750)
        self._init_ui()

    def _init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        nav_frame = QFrame()
        nav_frame.setFixedWidth(200)
        nav_frame.setObjectName("navFrame")
        nav_layout = QVBoxLayout(nav_frame)
        nav_layout.setContentsMargins(10, 20, 10, 20)
        nav_layout.setSpacing(8)

        title_label = QLabel("🧵 版型试样记录板")
        title_label.setObjectName("navTitle")
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        nav_layout.addWidget(title_label)

        nav_layout.addSpacing(20)

        self.nav_buttons = []
        pages_info = [
            ("📋 试样列表", 0),
            ("📊 统计图表", 1),
            ("❌ 失败分析", 2),
        ]
        for text, idx in pages_info:
            btn = QPushButton(text)
            btn.setObjectName("navBtn")
            btn.setCheckable(True)
            btn.clicked.connect(lambda checked, i=idx: self._switch_page(i))
            nav_layout.addWidget(btn)
            self.nav_buttons.append(btn)

        nav_layout.addStretch()

        version_label = QLabel("v1.0.0")
        version_label.setObjectName("versionLabel")
        version_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        nav_layout.addWidget(version_label)

        self.stack = QStackedWidget()
        self.sample_list_page = SampleListPage()
        self.stats_page = StatsPage()
        self.failure_page = FailureAnalysisPage()

        self.stack.addWidget(self.sample_list_page)
        self.stack.addWidget(self.stats_page)
        self.stack.addWidget(self.failure_page)

        main_layout.addWidget(nav_frame)
        main_layout.addWidget(self.stack, 1)

        self.nav_buttons[0].setChecked(True)
        self._apply_styles()

    def _switch_page(self, index: int):
        for i, btn in enumerate(self.nav_buttons):
            btn.setChecked(i == index)
        self.stack.setCurrentIndex(index)
        if index == 1:
            self.stats_page.refresh_charts()
        elif index == 2:
            self.failure_page.refresh_data()

    def _apply_styles(self):
        self.setStyleSheet("""
            QMainWindow { background: #f5f5f5; }
            #navFrame {
                background: #2c3e50;
                border: none;
            }
            #navTitle {
                color: #ecf0f1;
                font-size: 16px;
                font-weight: bold;
                padding: 10px;
            }
            #navBtn {
                background: transparent;
                color: #bdc3c7;
                border: none;
                text-align: left;
                padding: 12px 16px;
                font-size: 14px;
                border-radius: 6px;
            }
            #navBtn:hover {
                background: #34495e;
                color: #ecf0f1;
            }
            #navBtn:checked {
                background: #3498db;
                color: #ffffff;
                font-weight: bold;
            }
            #versionLabel {
                color: #7f8c8d;
                font-size: 11px;
            }
            QStackedWidget {
                background: #f5f5f5;
            }
        """)
