from datetime import date

from PyQt6.QtWidgets import (
    QDialog, QFormLayout, QLineEdit, QComboBox,
    QDateEdit, QMessageBox, QDialogButtonBox, QVBoxLayout
)
from PyQt6.QtCore import QDate

from database import get_session, validate_sample
from models import Sample


class SampleDialog(QDialog):
    def __init__(self, sample_id: int | None = None, parent=None):
        super().__init__(parent)
        self.sample_id = sample_id
        self._is_edit = sample_id is not None
        self.setWindowTitle("编辑试样" if self._is_edit else "新增试样")
        self.setMinimumWidth(480)
        self._init_ui()
        if self._is_edit:
            self._load_data()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.sample_no_edit = QLineEdit()
        self.sample_no_edit.setPlaceholderText("请输入唯一试样编号")
        form.addRow("试样编号*:", self.sample_no_edit)

        self.original_type_edit = QLineEdit()
        self.original_type_edit.setPlaceholderText("如：西装外套、连衣裙等")
        form.addRow("原衣类型*:", self.original_type_edit)

        self.transform_direction_edit = QLineEdit()
        self.transform_direction_edit.setPlaceholderText("如：改短款、拼接重组等")
        form.addRow("改造方向*:", self.transform_direction_edit)

        self.sample_date_edit = QDateEdit()
        self.sample_date_edit.setCalendarPopup(True)
        self.sample_date_edit.setDate(QDate.currentDate())
        self.sample_date_edit.setDisplayFormat("yyyy-MM-dd")
        form.addRow("打样日期*:", self.sample_date_edit)

        self.person_edit = QLineEdit()
        self.person_edit.setPlaceholderText("负责人姓名")
        form.addRow("负责人*:", self.person_edit)

        self.status_combo = QComboBox()
        for s in Sample.STATUS_OPTIONS:
            self.status_combo.addItem(s)
        form.addRow("试样状态:", self.status_combo)

        self.result_combo = QComboBox()
        self.result_combo.addItem("")
        for r in Sample.RESULT_OPTIONS:
            self.result_combo.addItem(r)
        form.addRow("最终采用结果:", self.result_combo)

        layout.addLayout(form)

        self.button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.button_box.accepted.connect(self._on_accept)
        self.button_box.rejected.connect(self.reject)
        layout.addWidget(self.button_box)

        self._apply_styles()

    def _apply_styles(self):
        self.setStyleSheet("""
            QDialog { background: #fff; }
            QLineEdit, QComboBox, QDateEdit {
                padding: 8px 12px;
                border: 1px solid #ddd;
                border-radius: 4px;
                font-size: 13px;
                min-width: 280px;
            }
            QLineEdit:focus, QComboBox:focus, QDateEdit:focus {
                border-color: #3498db;
            }
            QLabel {
                font-size: 13px;
                font-weight: bold;
                color: #2c3e50;
            }
        """)

    def _load_data(self):
        session = get_session()
        try:
            sample = session.query(Sample).get(self.sample_id)
            if sample:
                self.sample_no_edit.setText(sample.sample_no)
                self.original_type_edit.setText(sample.original_type)
                self.transform_direction_edit.setText(sample.transform_direction)
                self.sample_date_edit.setDate(
                    QDate(sample.sample_date.year, sample.sample_date.month, sample.sample_date.day)
                )
                self.person_edit.setText(sample.responsible_person)
                idx = self.status_combo.findText(sample.status)
                if idx >= 0:
                    self.status_combo.setCurrentIndex(idx)
                if sample.final_result:
                    ridx = self.result_combo.findText(sample.final_result)
                    if ridx >= 0:
                        self.result_combo.setCurrentIndex(ridx)
        finally:
            session.close()

    def _on_accept(self):
        data = {
            "sample_no": self.sample_no_edit.text().strip(),
            "original_type": self.original_type_edit.text().strip(),
            "transform_direction": self.transform_direction_edit.text().strip(),
            "sample_date": self.sample_date_edit.date().toPyDate(),
            "responsible_person": self.person_edit.text().strip(),
            "status": self.status_combo.currentText(),
            "final_result": self.result_combo.currentText().strip() or None,
        }

        if data["final_result"] is None:
            data["final_result"] = ""

        session = get_session()
        try:
            errors = validate_sample(session, data, exclude_id=self.sample_id if self._is_edit else None)

            if data["status"] == "版型定稿" and self._is_edit:
                from models import Sample
                sample = session.query(Sample).get(self.sample_id)
                if sample and len(sample.adjustments) < 2:
                    if '标记为"版型定稿"前，同一试样至少需要两条调整记录' not in errors:
                        errors.append('标记为"版型定稿"前，同一试样至少需要两条调整记录')

            if errors:
                QMessageBox.warning(self, "校验失败", "\n".join(errors))
                return

            if self._is_edit:
                sample = session.query(Sample).get(self.sample_id)
                if sample:
                    sample.sample_no = data["sample_no"]
                    sample.original_type = data["original_type"]
                    sample.transform_direction = data["transform_direction"]
                    sample.sample_date = data["sample_date"]
                    sample.responsible_person = data["responsible_person"]
                    sample.status = data["status"]
                    sample.final_result = data["final_result"] if data["final_result"] else None
            else:
                sample = Sample(
                    sample_no=data["sample_no"],
                    original_type=data["original_type"],
                    transform_direction=data["transform_direction"],
                    sample_date=data["sample_date"],
                    responsible_person=data["responsible_person"],
                    status=data["status"],
                    final_result=data["final_result"] if data["final_result"] else None,
                )
                session.add(sample)

            session.commit()
            self.accept()
        except Exception as e:
            session.rollback()
            QMessageBox.critical(self, "错误", f"保存失败：{str(e)}")
        finally:
            session.close()
