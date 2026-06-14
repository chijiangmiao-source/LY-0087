from datetime import date

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QTableWidget,
    QTableWidgetItem, QPushButton, QFormLayout, QDateEdit,
    QComboBox, QLineEdit, QMessageBox, QHeaderView,
    QAbstractItemView, QGroupBox, QLabel, QDialogButtonBox
)
from PyQt6.QtCore import QDate, Qt

from database import get_session, validate_adjustment
from models import Sample, AdjustmentRecord


class AdjustmentDialog(QDialog):
    def __init__(self, sample_id: int, parent=None):
        super().__init__(parent)
        self.sample_id = sample_id
        self.setWindowTitle("调整记录维护")
        self.setMinimumSize(800, 550)
        self._init_ui()
        self._load_data()

    def _init_ui(self):
        layout = QVBoxLayout(self)

        session = get_session()
        try:
            sample = session.query(Sample).get(self.sample_id)
            if sample:
                header_text = f"试样编号: {sample.sample_no} | 原衣类型: {sample.original_type} | 改造方向: {sample.transform_direction}"
                header_label = QLabel(header_text)
                header_label.setStyleSheet("font-size: 14px; font-weight: bold; color: #2c3e50; padding: 8px;")
                layout.addWidget(header_label)
        finally:
            session.close()

        form_group = QGroupBox("新增调整记录")
        form_layout = QFormLayout(form_group)

        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDate(QDate.currentDate())
        self.date_edit.setDisplayFormat("yyyy-MM-dd")
        form_layout.addRow("调整日期*:", self.date_edit)

        self.part_edit = QLineEdit()
        self.part_edit.setPlaceholderText("如：肩部、腰线、袖口等")
        form_layout.addRow("调整部位*:", self.part_edit)

        self.method_edit = QLineEdit()
        self.method_edit.setPlaceholderText("如：收窄2cm、加放3cm等")
        form_layout.addRow("调整方式*:", self.method_edit)

        self.eval_combo = QComboBox()
        for e in AdjustmentRecord.EVAL_OPTIONS:
            self.eval_combo.addItem(e)
        self.eval_combo.currentTextChanged.connect(self._on_eval_changed)
        form_layout.addRow("结果评价*:", self.eval_combo)

        self.remark_edit = QLineEdit()
        self.remark_edit.setPlaceholderText("备注信息（失败时必填，不少于5字）")
        form_layout.addRow("备注:", self.remark_edit)

        self.btn_add_record = QPushButton("➕ 添加调整记录")
        self.btn_add_record.setObjectName("btnPrimary")
        self.btn_add_record.clicked.connect(self._on_add_record)
        form_layout.addRow(self.btn_add_record)

        layout.addWidget(form_group)

        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels([
            "调整日期", "调整部位", "调整方式", "结果评价", "备注", "操作"
        ])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        layout.addWidget(self.table)

        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn)

        self._apply_styles()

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
                background: #e67e22;
                color: white;
                font-weight: bold;
                padding: 6px;
                border: none;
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
            QLineEdit, QComboBox, QDateEdit {
                padding: 6px 10px;
                border: 1px solid #ddd;
                border-radius: 4px;
                font-size: 13px;
            }
        """)

    def _on_eval_changed(self, text):
        if text == "失败":
            self.remark_edit.setStyleSheet(
                "padding: 6px 10px; border: 2px solid #e74c3c; border-radius: 4px; font-size: 13px;"
            )
        else:
            self.remark_edit.setStyleSheet(
                "padding: 6px 10px; border: 1px solid #ddd; border-radius: 4px; font-size: 13px;"
            )

    def _load_data(self):
        session = get_session()
        try:
            records = (
                session.query(AdjustmentRecord)
                .filter(AdjustmentRecord.sample_id == self.sample_id)
                .order_by(AdjustmentRecord.adjust_date)
                .all()
            )
            self.table.setRowCount(len(records))
            for row, r in enumerate(records):
                self.table.setItem(row, 0, QTableWidgetItem(str(r.adjust_date)))
                self.table.setItem(row, 1, QTableWidgetItem(r.adjust_part))
                self.table.setItem(row, 2, QTableWidgetItem(r.adjust_method))

                eval_item = QTableWidgetItem(r.result_eval)
                color_map = {"成功": "#27ae60", "部分成功": "#f39c12", "失败": "#e74c3c"}
                from PyQt6.QtGui import QColor, QFont
                eval_item.setForeground(QColor(color_map.get(r.result_eval, "#333")))
                font = eval_item.font()
                font.setBold(True)
                eval_item.setFont(font)
                self.table.setItem(row, 3, eval_item)

                self.table.setItem(row, 4, QTableWidgetItem(r.remark or ""))

                del_btn = QPushButton("删除")
                del_btn.setStyleSheet("background: #e74c3c; color: white; border: none; padding: 4px 12px; border-radius: 3px;")
                del_btn.clicked.connect(lambda checked, rid=r.id: self._on_delete_record(rid))
                self.table.setCellWidget(row, 5, del_btn)

                for col in range(5):
                    item = self.table.item(row, col)
                    if item:
                        item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        finally:
            session.close()

    def _on_add_record(self):
        data = {
            "adjust_date": self.date_edit.date().toPyDate(),
            "adjust_part": self.part_edit.text().strip(),
            "adjust_method": self.method_edit.text().strip(),
            "result_eval": self.eval_combo.currentText(),
            "remark": self.remark_edit.text().strip(),
        }

        errors = validate_adjustment(data)
        if errors:
            QMessageBox.warning(self, "校验失败", "\n".join(errors))
            return

        session = get_session()
        try:
            record = AdjustmentRecord(
                sample_id=self.sample_id,
                adjust_date=data["adjust_date"],
                adjust_part=data["adjust_part"],
                adjust_method=data["adjust_method"],
                result_eval=data["result_eval"],
                remark=data["remark"] if data["remark"] else None,
            )
            session.add(record)
            session.commit()
            self._load_data()
            self.part_edit.clear()
            self.method_edit.clear()
            self.remark_edit.clear()
        except Exception as e:
            session.rollback()
            QMessageBox.critical(self, "错误", f"添加失败：{str(e)}")
        finally:
            session.close()

    def _on_delete_record(self, record_id: int):
        reply = QMessageBox.question(
            self, "确认删除",
            "确定要删除该调整记录吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            session = get_session()
            try:
                record = session.query(AdjustmentRecord).get(record_id)
                if record:
                    session.delete(record)
                    session.commit()
                    self._load_data()
            finally:
                session.close()
