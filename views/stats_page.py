import os
import tempfile

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QGroupBox, QComboBox, QPushButton
)
from PyQt6.QtWebEngineWidgets import QWebEngineView

from database import get_session
from models import Sample, AdjustmentRecord


class StatsPage(QWidget):
    def __init__(self):
        super().__init__()
        self._temp_files = []
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        title = QLabel("📊 统计图表")
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: #2c3e50; padding: 4px;")
        layout.addWidget(title)

        toolbar = QHBoxLayout()
        toolbar.addWidget(QLabel("图表类型:"))
        self.chart_type = QComboBox()
        self.chart_type.addItem("试样状态分布", "status_pie")
        self.chart_type.addItem("改造方向分布", "direction_bar")
        self.chart_type.addItem("结果评价统计", "eval_bar")
        self.chart_type.addItem("月度打样趋势", "monthly_trend")
        self.chart_type.currentIndexChanged.connect(self.refresh_charts)
        toolbar.addWidget(self.chart_type)
        toolbar.addStretch()

        refresh_btn = QPushButton("🔄 刷新")
        refresh_btn.setStyleSheet(
            "background: #3498db; color: white; border: none; padding: 8px 18px; border-radius: 4px; font-size: 13px;"
        )
        refresh_btn.clicked.connect(self.refresh_charts)
        toolbar.addWidget(refresh_btn)
        layout.addLayout(toolbar)

        chart_group = QGroupBox("图表展示")
        chart_layout = QVBoxLayout(chart_group)
        self.web_view = QWebEngineView()
        chart_layout.addWidget(self.web_view)
        layout.addWidget(chart_group)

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
            QComboBox {
                padding: 6px 10px;
                border: 1px solid #ddd;
                border-radius: 4px;
                font-size: 13px;
            }
        """)

    def refresh_charts(self):
        chart_key = self.chart_type.currentData()
        if not chart_key:
            return

        try:
            from pyecharts.charts import Pie, Bar, Line
            from pyecharts import options as opts
        except ImportError:
            self.web_view.setHtml("<h3 style='color:red;padding:40px;'>pyecharts 未安装，请执行 pip install pyecharts</h3>")
            return

        session = get_session()
        try:
            samples = session.query(Sample).all()

            if chart_key == "status_pie":
                self._render_status_pie(samples)
            elif chart_key == "direction_bar":
                self._render_direction_bar(samples)
            elif chart_key == "eval_bar":
                self._render_eval_bar(session)
            elif chart_key == "monthly_trend":
                self._render_monthly_trend(samples)
        finally:
            session.close()

    def _render_status_pie(self, samples):
        from pyecharts.charts import Pie
        from pyecharts import options as opts

        status_counts = {}
        for s in samples:
            status_counts[s.status] = status_counts.get(s.status, 0) + 1

        data = [(k, v) for k, v in status_counts.items()]
        if not data:
            self.web_view.setHtml("<h3 style='padding:40px;'>暂无数据</h3>")
            return

        pie = Pie()
        pie.add(
            "试样状态",
            data,
            radius=["40%", "70%"],
            label_opts=opts.LabelOpts(formatter="{b}: {c} ({d}%)"),
        )
        pie.set_global_opts(
            title_opts=opts.TitleOpts(title="试样状态分布"),
            legend_opts=opts.LegendOpts(orient="vertical", pos_top="15%", pos_left="2%"),
        )
        self._show_chart(pie)

    def _render_direction_bar(self, samples):
        from pyecharts.charts import Bar
        from pyecharts import options as opts

        dir_counts = {}
        for s in samples:
            dir_counts[s.transform_direction] = dir_counts.get(s.transform_direction, 0) + 1

        if not dir_counts:
            self.web_view.setHtml("<h3 style='padding:40px;'>暂无数据</h3>")
            return

        sorted_items = sorted(dir_counts.items(), key=lambda x: -x[1])
        x_data = [item[0] for item in sorted_items]
        y_data = [item[1] for item in sorted_items]

        bar = Bar()
        bar.add_xaxis(x_data)
        bar.add_yaxis("数量", y_data, color="#3498db")
        bar.set_global_opts(
            title_opts=opts.TitleOpts(title="改造方向分布"),
            xaxis_opts=opts.AxisOpts(axislabel_opts=opts.LabelOpts(rotate=30)),
            yaxis_opts=opts.AxisOpts(name="数量"),
        )
        self._show_chart(bar)

    def _render_eval_bar(self, session):
        from pyecharts.charts import Bar
        from pyecharts import options as opts

        records = session.query(AdjustmentRecord).all()
        eval_counts = {}
        for r in records:
            eval_counts[r.result_eval] = eval_counts.get(r.result_eval, 0) + 1

        if not eval_counts:
            self.web_view.setHtml("<h3 style='padding:40px;'>暂无数据</h3>")
            return

        order = ["成功", "部分成功", "失败"]
        x_data = [k for k in order if k in eval_counts]
        y_data = [eval_counts[k] for k in x_data]
        colors = {"成功": "#27ae60", "部分成功": "#f39c12", "失败": "#e74c3c"}

        bar = Bar()
        bar.add_xaxis(x_data)
        bar.add_yaxis(
            "次数",
            y_data,
            itemstyle_opts=opts.ItemStyleOpts(color=lambda params: colors.get(params, "#3498db")),
        )
        bar.set_global_opts(
            title_opts=opts.TitleOpts(title="调整结果评价统计"),
            yaxis_opts=opts.AxisOpts(name="次数"),
        )
        self._show_chart(bar)

    def _render_monthly_trend(self, samples):
        from pyecharts.charts import Line
        from pyecharts import options as opts

        month_counts = {}
        for s in samples:
            key = s.sample_date.strftime("%Y-%m")
            month_counts[key] = month_counts.get(key, 0) + 1

        if not month_counts:
            self.web_view.setHtml("<h3 style='padding:40px;'>暂无数据</h3>")
            return

        sorted_items = sorted(month_counts.items())
        x_data = [item[0] for item in sorted_items]
        y_data = [item[1] for item in sorted_items]

        line = Line()
        line.add_xaxis(x_data)
        line.add_yaxis(
            "打样数量",
            y_data,
            is_smooth=True,
            linestyle_opts=opts.LineStyleOpts(width=3),
            areastyle_opts=opts.AreaStyleOpts(opacity=0.3),
        )
        line.set_global_opts(
            title_opts=opts.TitleOpts(title="月度打样趋势"),
            xaxis_opts=opts.AxisOpts(axislabel_opts=opts.LabelOpts(rotate=30)),
            yaxis_opts=opts.AxisOpts(name="数量"),
        )
        self._show_chart(line)

    def _show_chart(self, chart):
        html_content = chart.render_embed()
        self.web_view.setHtml(html_content)

    def cleanup(self):
        for f in self._temp_files:
            try:
                os.unlink(f)
            except Exception:
                pass
        self._temp_files.clear()
