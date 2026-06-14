import re
from collections import defaultdict

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QTableWidget,
    QTableWidgetItem, QHeaderView, QLabel, QAbstractItemView,
    QGroupBox, QFormLayout, QScrollArea, QWidget, QFrame,
    QPushButton, QSplitter, QComboBox, QTextEdit, QSizePolicy
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont

from database import get_session
from models import Sample, AdjustmentRecord


def _parse_numeric_value(text: str):
    match = re.search(r"(\d+(?:\.\d+)?)\s*(cm|毫米|mm|CM|公分|寸|英寸)?", text)
    if match:
        val = float(match.group(1))
        unit = match.group(2) or "cm"
        return (val, unit)
    return (None, None)


def _extract_trend(part_records):
    if not part_records:
        return "无数据"
    values = []
    for r in part_records:
        v, _ = _parse_numeric_value(r.adjust_method)
        if v is not None:
            values.append(v)
    if len(values) < 2:
        return "数值样本不足"
    diff = values[-1] - values[0]
    if abs(diff) < 0.001:
        return f"→ 稳定在约 {values[0]}"
    direction = "递增" if diff > 0 else "递减"
    return f"→ {direction}变化: {values[0]} → {values[-1]} (Δ{diff:+.1f})"


def _get_change_hint(prev, curr):
    if prev.result_eval == curr.result_eval and prev.result_eval == "成功":
        return "✅ 保持成功"
    if prev.result_eval == "失败" and curr.result_eval == "成功":
        return "📈 改进成功"
    if prev.result_eval == "成功" and curr.result_eval == "失败":
        return "📉 回退失败"
    if prev.result_eval == "部分成功" and curr.result_eval == "成功":
        return "📈 进一步改善"
    if prev.result_eval == "部分成功" and curr.result_eval == "失败":
        return "📉 恶化"
    return "—"


class ComparisonDialog(QDialog):
    def __init__(self, sample_id: int, parent=None):
        super().__init__(parent)
        self.sample_id = sample_id
        self.records = []
        self.sample = None
        self.setWindowTitle("版型对比查看")
        self.setMinimumSize(1100, 700)
        self.resize(1180, 780)
        self._init_ui()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(16, 16, 16, 16)
        main_layout.setSpacing(12)

        session = get_session()
        try:
            self.sample = session.query(Sample).get(self.sample_id)
            if not self.sample:
                main_layout.addWidget(QLabel("未找到试样信息"))
                return

            self.records = (
                session.query(AdjustmentRecord)
                .filter(AdjustmentRecord.sample_id == self.sample_id)
                .order_by(AdjustmentRecord.adjust_date, AdjustmentRecord.id)
                .all()
            )

            header_group = QGroupBox("试样信息")
            header_layout = QFormLayout(header_group)
            header_layout.addRow("试样编号:", QLabel(self.sample.sample_no))
            header_layout.addRow("原衣类型:", QLabel(self.sample.original_type))
            header_layout.addRow("改造方向:", QLabel(self.sample.transform_direction))
            header_layout.addRow("打样日期:", QLabel(str(self.sample.sample_date)))
            header_layout.addRow("负责人:", QLabel(self.sample.responsible_person))
            header_layout.addRow("当前状态:", self._make_status_label(self.sample.status))
            header_layout.addRow("最终采用结果:", QLabel(self.sample.final_result or "—"))
            main_layout.addWidget(header_group)

            if len(self.records) < 2:
                info = QLabel("⚠️ 该试样调整记录不足2条，暂无法进行有效的版型对比。请先在【调整记录维护】中添加更多记录。")
                info.setStyleSheet(
                    "color: #e67e22; font-size: 14px; padding: 24px; "
                    "background: #fff8e1; border-radius: 6px; border: 1px solid #ffecb3;"
                )
                info.setWordWrap(True)
                main_layout.addWidget(info)
            else:
                main_layout.addWidget(self._build_analysis_section())

                splitter = QSplitter(Qt.Orientation.Horizontal)

                left_panel = QWidget()
                left_layout = QVBoxLayout(left_panel)
                left_layout.setContentsMargins(0, 0, 0, 0)

                left_layout.addWidget(self._build_timeline_table())

                part_group = QGroupBox("按部位分组对比（选择查看详情）")
                part_layout = QVBoxLayout(part_group)
                part_select = QHBoxLayout()
                part_select.addWidget(QLabel("调整部位:"))
                self.part_combo = QComboBox()
                parts = sorted(set(r.adjust_part for r in self.records))
                if len(parts) > 1:
                    self.part_combo.addItem("全部部位", "ALL")
                for p in parts:
                    self.part_combo.addItem(p, p)
                self.part_combo.currentIndexChanged.connect(self._refresh_part_detail)
                part_select.addWidget(self.part_combo)
                part_select.addStretch()
                part_layout.addLayout(part_select)

                self.part_detail = QTextEdit()
                self.part_detail.setReadOnly(True)
                self.part_detail.setStyleSheet(
                    "background: #fafafa; border: 1px solid #ddd; border-radius: 4px; font-family: 'Consolas', 'Microsoft YaHei'; font-size: 12px;"
                )
                self.part_detail.setMinimumHeight(180)
                part_layout.addWidget(self.part_detail)
                left_layout.addWidget(part_group)

                splitter.addWidget(left_panel)

                right_panel = self._build_right_panel()
                splitter.addWidget(right_panel)
                splitter.setSizes([650, 450])
                main_layout.addWidget(splitter, 1)

                self._refresh_part_detail()

        finally:
            session.close()

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        close_btn = QPushButton("关闭")
        close_btn.setStyleSheet(
            "background: #3498db; color: white; border: none; padding: 8px 30px; border-radius: 4px; font-size: 13px;"
        )
        close_btn.clicked.connect(self.accept)
        btn_layout.addWidget(close_btn)
        main_layout.addLayout(btn_layout)

        self.setStyleSheet("""
            QGroupBox {
                font-weight: bold; font-size: 13px;
                border: 1px solid #ddd; border-radius: 6px;
                margin-top: 10px; padding-top: 16px;
            }
            QGroupBox::title {
                subcontrol-origin: margin; left: 12px; padding: 0 6px;
            }
            QTableWidget {
                background: #fff; border: 1px solid #ddd;
                border-radius: 6px; gridline-color: #eee; font-size: 12px;
            }
            QTableWidget::item:alternate { background: #f9f9f9; }
            QHeaderView::section {
                background: #16a085; color: white;
                font-weight: bold; padding: 6px; border: none; font-size: 12px;
            }
            QComboBox, QTextEdit {
                padding: 4px 8px; border: 1px solid #ddd;
                border-radius: 4px; font-size: 12px;
            }
        """)

    def _make_status_label(self, status: str) -> QLabel:
        label = QLabel(status)
        color_map = {
            "进行中": "#3498db",
            "版型定稿": "#f39c12",
            "已完成": "#27ae60",
            "已废弃": "#95a5a6",
        }
        label.setStyleSheet(
            f"color: white; background: {color_map.get(status, '#333')}; "
            f"padding: 3px 14px; border-radius: 10px; font-weight: bold; font-size: 12px;"
        )
        return label

    def _build_analysis_section(self) -> QWidget:
        records = self.records
        success_count = sum(1 for r in records if r.result_eval == "成功")
        partial_count = sum(1 for r in records if r.result_eval == "部分成功")
        fail_count = sum(1 for r in records if r.result_eval == "失败")
        total = len(records)
        success_rate = (success_count + partial_count * 0.5) / total * 100

        part_map = defaultdict(list)
        for r in records:
            part_map[r.adjust_part].append(r)
        multi_parts = [p for p, lst in part_map.items() if len(lst) >= 2]

        group = QGroupBox("🔍 版型分析总览")
        layout = QHBoxLayout(group)

        cards = [
            ("📈 总调整次数", str(total), "#2980b9"),
            ("✅ 成功", str(success_count), "#27ae60"),
            ("🟡 部分成功", str(partial_count), "#f39c12"),
            ("❌ 失败", str(fail_count), "#e74c3c"),
            ("📊 综合成功率", f"{success_rate:.1f}%", "#8e44ad"),
            ("🧩 反复调整部位", f"{len(multi_parts)} 个", "#e67e22"),
        ]
        for title, value, color in cards:
            card = QFrame()
            card.setStyleSheet(
                f"background: white; border-left: 5px solid {color}; "
                f"border-radius: 4px; padding: 10px;"
            )
            cl = QVBoxLayout(card)
            cl.setContentsMargins(10, 6, 10, 6)
            tl = QLabel(title)
            tl.setStyleSheet("font-size: 11px; color: #7f8c8d;")
            vl = QLabel(value)
            vl.setStyleSheet(f"font-size: 22px; font-weight: bold; color: {color};")
            cl.addWidget(tl)
            cl.addWidget(vl)
            layout.addWidget(card)

        return group

    def _build_timeline_table(self) -> QGroupBox:
        records = self.records
        group = QGroupBox("⏱ 调整时间线（含相邻对比）")
        layout = QVBoxLayout(group)

        table = QTableWidget()
        cols = ["第N次", "调整日期", "调整部位", "调整方式", "本次评价", "备注", "与上次对比"]
        table.setColumnCount(len(cols))
        table.setHorizontalHeaderLabels(cols)
        table.setRowCount(len(records))
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        for i in range(7):
            table.horizontalHeader().setSectionResizeMode(i, QHeaderView.ResizeMode.Stretch)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setAlternatingRowColors(True)

        color_map = {"成功": "#27ae60", "部分成功": "#f39c12", "失败": "#e74c3c"}

        for row, r in enumerate(records):
            items_data = [
                str(row + 1),
                str(r.adjust_date),
                r.adjust_part,
                r.adjust_method,
                r.result_eval,
                r.remark or "",
            ]
            for col, text in enumerate(items_data):
                item = QTableWidgetItem(text)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if col == 4:
                    item.setForeground(QColor(color_map.get(r.result_eval, "#333")))
                    font = item.font()
                    font.setBold(True)
                    item.setFont(font)
                table.setItem(row, col, item)

            if row > 0:
                hint = _get_change_hint(records[row - 1], r)
                hint_item = QTableWidgetItem(hint)
                hint_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if "📈" in hint:
                    hint_item.setForeground(QColor("#27ae60"))
                elif "📉" in hint:
                    hint_item.setForeground(QColor("#e74c3c"))
                font = hint_item.font()
                font.setBold(True)
                hint_item.setFont(font)
                table.setItem(row, 6, hint_item)
            else:
                item = QTableWidgetItem("(首次)")
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                item.setForeground(QColor("#95a5a6"))
                table.setItem(row, 6, item)

        table.setMinimumHeight(260)
        layout.addWidget(table)
        return group

    def _build_right_panel(self) -> QWidget:
        records = self.records
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)

        part_map = defaultdict(list)
        for r in records:
            part_map[r.adjust_part].append(r)

        overall_group = QGroupBox("📋 部位调整轨迹与趋势")
        overall_layout = QVBoxLayout(overall_group)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: #fafafa; }")
        content = QWidget()
        scroll_layout = QVBoxLayout(content)
        scroll_layout.setSpacing(8)

        for part in sorted(part_map.keys()):
            plst = part_map[part]
            part_card = QFrame()
            part_card.setStyleSheet(
                "background: white; border: 1px solid #e0e0e0; border-radius: 6px;"
            )
            card_layout = QVBoxLayout(part_card)
            card_layout.setContentsMargins(10, 8, 10, 8)
            card_layout.setSpacing(4)

            count = len(plst)
            trend = _extract_trend(plst)
            success_parts = sum(1 for x in plst if x.result_eval == "成功")
            header_layout = QHBoxLayout()
            title_lbl = QLabel(f"🔧 {part}")
            title_lbl.setStyleSheet("font-size: 13px; font-weight: bold; color: #2c3e50;")
            header_layout.addWidget(title_lbl)
            count_lbl = QLabel(f"共调整 {count} 次｜成功 {success_parts} 次｜{trend}")
            count_lbl.setStyleSheet("font-size: 11px; color: #7f8c8d;")
            header_layout.addWidget(count_lbl)
            header_layout.addStretch()
            card_layout.addLayout(header_layout)

            steps = []
            for idx, step in enumerate(plst):
                icon = {"成功": "✅", "部分成功": "🟡", "失败": "❌"}.get(step.result_eval, "•")
                step_txt = (
                    f"  {idx + 1}. [{step.adjust_date}] {step.adjust_method}"
                    f" → {icon} {step.result_eval}"
                )
                if step.remark:
                    step_txt += f"  （备注: {step.remark}）"
                steps.append(step_txt)

            steps_lbl = QLabel("\n".join(steps))
            steps_lbl.setStyleSheet(
                "font-size: 11px; color: #555; padding: 4px 0 2px 6px;"
                "font-family: 'Consolas', 'Microsoft YaHei';"
            )
            steps_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            card_layout.addWidget(steps_lbl)

            scroll_layout.addWidget(part_card)

        scroll_layout.addStretch()
        scroll.setWidget(content)
        overall_layout.addWidget(scroll)
        layout.addWidget(overall_group, 1)

        timeline_group = QGroupBox("🎯 关键时间节点")
        timeline_layout = QVBoxLayout(timeline_group)
        first = records[0]
        last = records[-1]
        first_success = next((r for r in records if r.result_eval == "成功"), None)
        last_fail = next((r for r in reversed(records) if r.result_eval == "失败"), None)

        key_nodes = [
            ("🚀 首次调整", f"{first.adjust_date}｜{first.adjust_part}｜{first.adjust_method}"),
            ("🏁 最近一次调整", f"{last.adjust_date}｜{last.adjust_part}｜{last.adjust_method}｜评价: {last.result_eval}"),
        ]
        if first_success:
            key_nodes.append(("🎉 首次成功", f"{first_success.adjust_date}｜{first_success.adjust_part}｜{first_success.adjust_method}"))
        if last_fail:
            key_nodes.append(("⚠️ 最近一次失败", f"{last_fail.adjust_date}｜{last_fail.adjust_part}｜原因: {last_fail.remark or '无备注'}"))

        form = QFormLayout()
        for title, content in key_nodes:
            lbl = QLabel(content)
            lbl.setStyleSheet("font-size: 11px; color: #555; padding: 2px;")
            lbl.setWordWrap(True)
            form.addRow(title + ":", lbl)
        timeline_layout.addLayout(form)
        layout.addWidget(timeline_group)

        return container

    def _refresh_part_detail(self):
        if not hasattr(self, "part_combo"):
            return
        part = self.part_combo.currentData()
        if part == "ALL" or not part:
            filtered = self.records
            title = "【全部部位】各次调整完整内容"
        else:
            filtered = [r for r in self.records if r.adjust_part == part]
            trend = _extract_trend(filtered)
            title = f"【{part}】调整详情（共{len(filtered)}次｜{trend}）"

        lines = [
            f"{'='*60}",
            f"  {title}",
            f"{'='*60}",
            "",
        ]
        for idx, r in enumerate(filtered, 1):
            eval_icon = {"成功": "✅", "部分成功": "🟡", "失败": "❌"}.get(r.result_eval, "•")
            lines.append(f"▶ 第 {idx} 次调整（{r.adjust_date}）")
            lines.append(f"   调整方式: {r.adjust_method}")
            lines.append(f"   结果评价: {eval_icon} {r.result_eval}")
            if r.remark:
                lines.append(f"   备注: {r.remark}")
            if idx > 1:
                lines.append(f"   对比前次: {_get_change_hint(filtered[idx - 2], r)}")
            lines.append("")
        self.part_detail.setPlainText("\n".join(lines))
