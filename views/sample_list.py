from datetime import date

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QComboBox,
    QLineEdit, QLabel, QMessageBox, QAbstractItemView, QGroupBox
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont

from database import get_session, validate_sample
from models import Sample


class SampleListPage(QWidget):
    data_changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        toolbar_group = QGroupBox("筛选条件")
        toolbar_layout = QHBoxLayout(toolbar_group)
        toolbar_layout.setSpacing(12)

        toolbar_layout.addWidget(QLabel("状态:"))
        self.status_filter = QComboBox()
        self.status_filter.addItem("全部", "")
        for s in Sample.STATUS_OPTIONS:
            self.status_filter.addItem(s, s)
        self.status_filter.currentIndexChanged.connect(self._load_data)
        toolbar_layout.addWidget(self.status_filter)

        toolbar_layout.addWidget(QLabel("搜索:"))
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("按编号/原衣类型/负责人搜索...")
        self.search_input.setFixedWidth(280)
        self.search_input.textChanged.connect(self._load_data)
        toolbar_layout.addWidget(self.search_input)

        toolbar_layout.addStretch()

        self.btn_add = QPushButton("➕ 新增试样")
        self.btn_add.setObjectName("btnPrimary")
        self.btn_add.clicked.connect(self._on_add)
        toolbar_layout.addWidget(self.btn_add)

        self.btn_export = QPushButton("📤 导出数据")
        self.btn_export.setObjectName("btnExport")
        self.btn_export.clicked.connect(self._on_export)
        toolbar_layout.addWidget(self.btn_export)

        layout.addWidget(toolbar_group)

        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels([
            "试样编号", "原衣类型", "改造方向", "打样日期",
            "负责人", "试样状态", "最终采用结果"
        ])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        layout.addWidget(self.table)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        self.btn_edit = QPushButton("✏️ 编辑")
        self.btn_edit.setObjectName("btnEdit")
        self.btn_edit.clicked.connect(self._on_edit)
        btn_layout.addWidget(self.btn_edit)

        self.btn_adjust = QPushButton("🔧 调整记录")
        self.btn_adjust.setObjectName("btnAdjust")
        self.btn_adjust.clicked.connect(self._on_adjust)
        btn_layout.addWidget(self.btn_adjust)

        self.btn_compare = QPushButton("📊 版型对比")
        self.btn_compare.setObjectName("btnCompare")
        self.btn_compare.clicked.connect(self._on_compare)
        btn_layout.addWidget(self.btn_compare)

        self.btn_delete = QPushButton("🗑️ 删除")
        self.btn_delete.setObjectName("btnDanger")
        self.btn_delete.clicked.connect(self._on_delete)
        btn_layout.addWidget(self.btn_delete)

        layout.addLayout(btn_layout)

        self._apply_styles()
        self._load_data()

    def _apply_styles(self):
        self.setStyleSheet("""
            QGroupBox {
                font-weight: bold;
                font-size: 13px;
                border: 1px solid #ddd;
                border-radius: 6px;
                margin-top: 8px;
                padding-top: 16px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 6px;
            }
            QTableWidget {
                background: #fff;
                border: 1px solid #ddd;
                border-radius: 6px;
                gridline-color: #eee;
                font-size: 13px;
            }
            QTableWidget::item:alternate {
                background: #f9f9f9;
            }
            QHeaderView::section {
                background: #3498db;
                color: white;
                font-weight: bold;
                padding: 8px;
                border: none;
                font-size: 13px;
            }
            #btnPrimary {
                background: #27ae60;
                color: white;
                border: none;
                padding: 8px 18px;
                border-radius: 4px;
                font-size: 13px;
                font-weight: bold;
            }
            #btnPrimary:hover { background: #219a52; }
            #btnExport {
                background: #8e44ad;
                color: white;
                border: none;
                padding: 8px 18px;
                border-radius: 4px;
                font-size: 13px;
                font-weight: bold;
            }
            #btnExport:hover { background: #7d3c98; }
            #btnEdit {
                background: #2980b9;
                color: white;
                border: none;
                padding: 8px 18px;
                border-radius: 4px;
                font-size: 13px;
            }
            #btnEdit:hover { background: #2471a3; }
            #btnAdjust {
                background: #e67e22;
                color: white;
                border: none;
                padding: 8px 18px;
                border-radius: 4px;
                font-size: 13px;
            }
            #btnAdjust:hover { background: #d35400; }
            #btnCompare {
                background: #16a085;
                color: white;
                border: none;
                padding: 8px 18px;
                border-radius: 4px;
                font-size: 13px;
            }
            #btnCompare:hover { background: #138d75; }
            #btnDanger {
                background: #e74c3c;
                color: white;
                border: none;
                padding: 8px 18px;
                border-radius: 4px;
                font-size: 13px;
            }
            #btnDanger:hover { background: #c0392b; }
            QLineEdit, QComboBox {
                padding: 6px 10px;
                border: 1px solid #ddd;
                border-radius: 4px;
                font-size: 13px;
            }
        """)

    def _load_data(self):
        session = get_session()
        try:
            query = session.query(Sample)
            status_val = self.status_filter.currentData()
            if status_val:
                query = query.filter(Sample.status == status_val)
            search = self.search_input.text().strip()
            if search:
                like = f"%{search}%"
                query = query.filter(
                    (Sample.sample_no.like(like)) |
                    (Sample.original_type.like(like)) |
                    (Sample.responsible_person.like(like))
                )
            query = query.order_by(Sample.id.desc())
            samples = query.all()
            self.table.setRowCount(len(samples))
            for row, s in enumerate(samples):
                self.table.setItem(row, 0, QTableWidgetItem(s.sample_no))
                self.table.setItem(row, 1, QTableWidgetItem(s.original_type))
                self.table.setItem(row, 2, QTableWidgetItem(s.transform_direction))
                self.table.setItem(row, 3, QTableWidgetItem(str(s.sample_date)))
                self.table.setItem(row, 4, QTableWidgetItem(s.responsible_person))

                status_item = QTableWidgetItem(s.status)
                color_map = {
                    "进行中": QColor("#3498db"),
                    "版型定稿": QColor("#f39c12"),
                    "已完成": QColor("#27ae60"),
                    "已废弃": QColor("#95a5a6"),
                }
                status_item.setForeground(color_map.get(s.status, QColor("#333")))
                font = status_item.font()
                font.setBold(True)
                status_item.setFont(font)
                self.table.setItem(row, 5, status_item)

                self.table.setItem(row, 6, QTableWidgetItem(s.final_result or ""))

                for col in range(7):
                    item = self.table.item(row, col)
                    if item:
                        item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        finally:
            session.close()

    def _get_selected_sample_id(self) -> int | None:
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            QMessageBox.warning(self, "提示", "请先选择一条试样记录")
            return None
        row = rows[0].row()
        sample_no = self.table.item(row, 0).text()
        session = get_session()
        try:
            sample = session.query(Sample).filter(Sample.sample_no == sample_no).first()
            return sample.id if sample else None
        finally:
            session.close()

    def _on_add(self):
        from views.sample_dialog import SampleDialog
        dlg = SampleDialog(parent=self)
        if dlg.exec() == SampleDialog.DialogCode.Accepted:
            self._load_data()
            self.data_changed.emit()

    def _on_edit(self):
        sample_id = self._get_selected_sample_id()
        if sample_id is None:
            return
        from views.sample_dialog import SampleDialog
        dlg = SampleDialog(sample_id=sample_id, parent=self)
        if dlg.exec() == SampleDialog.DialogCode.Accepted:
            self._load_data()
            self.data_changed.emit()

    def _on_adjust(self):
        sample_id = self._get_selected_sample_id()
        if sample_id is None:
            return
        from views.adjustment_dialog import AdjustmentDialog
        dlg = AdjustmentDialog(sample_id=sample_id, parent=self)
        dlg.exec()
        self._load_data()

    def _on_compare(self):
        sample_id = self._get_selected_sample_id()
        if sample_id is None:
            return
        from views.comparison_view import ComparisonDialog
        dlg = ComparisonDialog(sample_id=sample_id, parent=self)
        dlg.exec()

    def _on_delete(self):
        sample_id = self._get_selected_sample_id()
        if sample_id is None:
            return
        reply = QMessageBox.question(
            self, "确认删除",
            "确定要删除该试样及其所有调整记录吗？此操作不可撤销。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            session = get_session()
            try:
                sample = session.query(Sample).get(sample_id)
                if sample:
                    session.delete(sample)
                    session.commit()
                    self._load_data()
                    self.data_changed.emit()
            finally:
                session.close()

    def _on_export(self):
        from views.export_utils import export_samples
        export_samples(self)
