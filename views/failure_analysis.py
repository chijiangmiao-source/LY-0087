from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget,
    QTableWidgetItem, QHeaderView, QLabel, QGroupBox,
    QAbstractItemView, QComboBox, QPushButton
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor

from database import get_session
from models import Sample, AdjustmentRecord


class FailureAnalysisPage(QWidget):
    def __init__(self):
        super().__init__()
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        title = QLabel("❌ 失败原因归类分析")
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: #2c3e50; padding: 4px;")
        layout.addWidget(title)

        filter_layout = QHBoxLayout()
        filter_layout.addWidget(QLabel("按部位筛选:"))
        self.part_filter = QComboBox()
        self.part_filter.addItem("全部", "")
        self.part_filter.currentIndexChanged.connect(self.refresh_data)
        filter_layout.addWidget(self.part_filter)
        filter_layout.addStretch()
        layout.addLayout(filter_layout)

        summary_group = QGroupBox("失败统计概览")
        summary_layout = QHBoxLayout(summary_group)

        self.lbl_total = QLabel("总失败次数: 0")
        self.lbl_total.setStyleSheet("font-size: 15px; font-weight: bold; color: #e74c3c; padding: 10px;")
        summary_layout.addWidget(self.lbl_total)

        self.lbl_parts = QLabel("涉及部位: 无")
        self.lbl_parts.setStyleSheet("font-size: 13px; color: #2c3e50; padding: 10px;")
        summary_layout.addWidget(self.lbl_parts)

        self.lbl_methods = QLabel("调整方式: 无")
        self.lbl_methods.setStyleSheet("font-size: 13px; color: #2c3e50; padding: 10px;")
        summary_layout.addWidget(self.lbl_methods)

        layout.addWidget(summary_group)

        by_part_group = QGroupBox("按部位归类")
        by_part_layout = QVBoxLayout(by_part_group)
        self.part_table = QTableWidget()
        self.part_table.setColumnCount(3)
        self.part_table.setHorizontalHeaderLabels(["调整部位", "失败次数", "占比"])
        self.part_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.part_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.part_table.setAlternatingRowColors(True)
        by_part_layout.addWidget(self.part_table)
        layout.addWidget(by_part_group)

        detail_group = QGroupBox("失败记录明细")
        detail_layout = QVBoxLayout(detail_group)
        self.detail_table = QTableWidget()
        self.detail_table.setColumnCount(6)
        self.detail_table.setHorizontalHeaderLabels([
            "试样编号", "调整日期", "调整部位", "调整方式", "结果评价", "备注"
        ])
        self.detail_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.detail_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.detail_table.setAlternatingRowColors(True)
        detail_layout.addWidget(self.detail_table)
        layout.addWidget(detail_group)

        self._apply_styles()
        self.refresh_data()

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
            QTableWidget::item:alternate { background: #f9f9f9; }
            QHeaderView::section {
                background: #e74c3c;
                color: white;
                font-weight: bold;
                padding: 6px;
                border: none;
            }
            QComboBox {
                padding: 6px 10px;
                border: 1px solid #ddd;
                border-radius: 4px;
                font-size: 13px;
            }
        """)

    def refresh_data(self):
        session = get_session()
        try:
            failed_records = (
                session.query(AdjustmentRecord)
                .filter(AdjustmentRecord.result_eval == "失败")
                .all()
            )

            all_parts = sorted(set(r.adjust_part for r in failed_records))
            current_part = self.part_filter.currentData()

            self.part_filter.blockSignals(True)
            self.part_filter.clear()
            self.part_filter.addItem("全部", "")
            for p in all_parts:
                self.part_filter.addItem(p, p)
            if current_part and current_part in all_parts:
                idx = self.part_filter.findData(current_part)
                if idx >= 0:
                    self.part_filter.setCurrentIndex(idx)
            self.part_filter.blockSignals(False)

            current_part = self.part_filter.currentData()

            filtered = failed_records
            if current_part:
                filtered = [r for r in failed_records if r.adjust_part == current_part]

            self.lbl_total.setText(f"总失败次数: {len(filtered)}")

            parts_in_filtered = sorted(set(r.adjust_part for r in filtered))
            self.lbl_parts.setText(f"涉及部位: {'、'.join(parts_in_filtered) if parts_in_filtered else '无'}")

            methods_in_filtered = sorted(set(r.adjust_method for r in filtered))
            self.lbl_methods.setText(f"调整方式: {'、'.join(methods_in_filtered[:5]) if methods_in_filtered else '无'}")

            part_counts = {}
            for r in filtered:
                part_counts[r.adjust_part] = part_counts.get(r.adjust_part, 0) + 1

            self.part_table.setRowCount(len(part_counts))
            total = len(filtered) or 1
            for row, (part, count) in enumerate(sorted(part_counts.items(), key=lambda x: -x[1])):
                self.part_table.setItem(row, 0, QTableWidgetItem(part))
                self.part_table.setItem(row, 1, QTableWidgetItem(str(count)))
                pct_item = QTableWidgetItem(f"{count / total * 100:.1f}%")
                self.part_table.setItem(row, 2, pct_item)
                for col in range(3):
                    item = self.part_table.item(row, col)
                    if item:
                        item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            self.detail_table.setRowCount(len(filtered))
            for row, r in enumerate(filtered):
                sample = session.query(Sample).get(r.sample_id)
                sample_no = sample.sample_no if sample else ""

                self.detail_table.setItem(row, 0, QTableWidgetItem(sample_no))
                self.detail_table.setItem(row, 1, QTableWidgetItem(str(r.adjust_date)))
                self.detail_table.setItem(row, 2, QTableWidgetItem(r.adjust_part))
                self.detail_table.setItem(row, 3, QTableWidgetItem(r.adjust_method))
                eval_item = QTableWidgetItem(r.result_eval)
                eval_item.setForeground(QColor("#e74c3c"))
                self.detail_table.setItem(row, 4, eval_item)
                self.detail_table.setItem(row, 5, QTableWidgetItem(r.remark or ""))
                for col in range(6):
                    item = self.detail_table.item(row, col)
                    if item:
                        item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        finally:
            session.close()
