from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QTableWidget,
    QTableWidgetItem, QHeaderView, QLabel, QAbstractItemView
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont

from database import get_session
from models import Sample, AdjustmentRecord


class ComparisonDialog(QDialog):
    def __init__(self, sample_id: int, parent=None):
        super().__init__(parent)
        self.sample_id = sample_id
        self.setWindowTitle("版型对比查看")
        self.setMinimumSize(900, 500)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)

        session = get_session()
        try:
            sample = session.query(Sample).get(self.sample_id)
            if not sample:
                layout.addWidget(QLabel("未找到试样信息"))
                return

            header_text = (
                f"试样编号: {sample.sample_no} | "
                f"原衣类型: {sample.original_type} | "
                f"改造方向: {sample.transform_direction} | "
                f"状态: {sample.status}"
            )
            header_label = QLabel(header_text)
            header_label.setStyleSheet("font-size: 14px; font-weight: bold; color: #2c3e50; padding: 8px;")
            layout.addWidget(header_label)

            records = (
                session.query(AdjustmentRecord)
                .filter(AdjustmentRecord.sample_id == self.sample_id)
                .order_by(AdjustmentRecord.adjust_date)
                .all()
            )

            if len(records) < 2:
                info = QLabel("⚠️ 该试样调整记录不足2条，暂无法进行版型对比")
                info.setStyleSheet("color: #e67e22; font-size: 14px; padding: 20px;")
                layout.addWidget(info)
            else:
                info = QLabel(f"共 {len(records)} 条调整记录，对比展示如下：")
                info.setStyleSheet("color: #2c3e50; font-size: 13px; padding: 4px;")
                layout.addWidget(info)

                self.table = QTableWidget()
                self.table.setRowCount(len(records))
                self.table.setColumnCount(5)
                self.table.setHorizontalHeaderLabels([
                    "序号", "调整日期", "调整部位", "调整方式", "结果评价"
                ])
                self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
                self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
                self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
                self.table.setAlternatingRowColors(True)

                for row, r in enumerate(records):
                    idx_item = QTableWidgetItem(str(row + 1))
                    idx_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    self.table.setItem(row, 0, idx_item)

                    date_item = QTableWidgetItem(str(r.adjust_date))
                    date_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    self.table.setItem(row, 1, date_item)

                    part_item = QTableWidgetItem(r.adjust_part)
                    part_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    self.table.setItem(row, 2, part_item)

                    method_item = QTableWidgetItem(r.adjust_method)
                    method_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    self.table.setItem(row, 3, method_item)

                    eval_item = QTableWidgetItem(r.result_eval)
                    color_map = {"成功": "#27ae60", "部分成功": "#f39c12", "失败": "#e74c3c"}
                    eval_item.setForeground(QColor(color_map.get(r.result_eval, "#333")))
                    font = eval_item.font()
                    font.setBold(True)
                    eval_item.setFont(font)
                    eval_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    self.table.setItem(row, 4, eval_item)

                layout.addWidget(self.table)

                summary_group = self._build_summary(records)
                layout.addWidget(summary_group)
        finally:
            session.close()

        close_btn = QLabel("")
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        close_button = QPushButton("关闭") if False else None

        from PyQt6.QtWidgets import QPushButton
        close_btn_widget = QPushButton("关闭")
        close_btn_widget.setStyleSheet(
            "background: #3498db; color: white; border: none; padding: 8px 30px; border-radius: 4px; font-size: 13px;"
        )
        close_btn_widget.clicked.connect(self.accept)
        btn_layout.addWidget(close_btn_widget)
        layout.addLayout(btn_layout)

        self.setStyleSheet("""
            QTableWidget {
                background: #fff;
                border: 1px solid #ddd;
                border-radius: 6px;
                gridline-color: #eee;
                font-size: 13px;
            }
            QTableWidget::item:alternate { background: #f9f9f9; }
            QHeaderView::section {
                background: #16a085;
                color: white;
                font-weight: bold;
                padding: 6px;
                border: none;
            }
        """)

    def _build_summary(self, records):
        from PyQt6.QtWidgets import QGroupBox, QFormLayout
        group = QGroupBox("对比摘要")
        form = QFormLayout(group)

        success_count = sum(1 for r in records if r.result_eval == "成功")
        partial_count = sum(1 for r in records if r.result_eval == "部分成功")
        fail_count = sum(1 for r in records if r.result_eval == "失败")

        form.addRow("总调整次数:", QLabel(str(len(records))))
        form.addRow("成功次数:", QLabel(str(success_count)))
        form.addRow("部分成功次数:", QLabel(str(partial_count)))
        form.addRow("失败次数:", QLabel(str(fail_count)))

        parts = set(r.adjust_part for r in records)
        form.addRow("涉及部位:", QLabel("、".join(sorted(parts))))

        return group
