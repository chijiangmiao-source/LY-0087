import os
import tempfile

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QGroupBox, QComboBox, QPushButton
)
from PyQt6.QtCore import QUrl
from PyQt6.QtWebEngineWidgets import QWebEngineView

from database import get_session
from models import Sample, AdjustmentRecord


class StatsPage(QWidget):
    def __init__(self):
        super().__init__()
        self._temp_dir = tempfile.mkdtemp(prefix="pyecharts_")
        self._current_html = None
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
        self.web_view.setMinimumHeight(500)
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
            self._show_message("<h3 style='color:red;padding:40px;'>pyecharts 未安装，请执行 pip install pyecharts</h3>")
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

    def _show_message(self, html):
        self._current_html = None
        self.web_view.setHtml(html)

    def _render_status_pie(self, samples):
        from pyecharts.charts import Pie
        from pyecharts import options as opts

        status_counts = {}
        for s in samples:
            status_counts[s.status] = status_counts.get(s.status, 0) + 1

        data = [(k, v) for k, v in status_counts.items()]
        if not data:
            self._show_message("<h3 style='padding:40px;text-align:center;'>暂无数据</h3>")
            return

        pie = Pie(init_opts=opts.InitOpts(width="100%", height="480px", bg_color="#ffffff"))
        pie.add(
            "试样状态",
            data,
            radius=["40%", "70%"],
            label_opts=opts.LabelOpts(formatter="{b}: {c} ({d}%)", font_size=13),
        )
        pie.set_global_opts(
            title_opts=opts.TitleOpts(
                title="试样状态分布",
                subtitle=f"共计 {len(samples)} 条试样",
                title_textstyle_opts=opts.TextStyleOpts(font_size=20, font_weight="bold"),
                pos_left="center",
            ),
            legend_opts=opts.LegendOpts(
                orient="vertical",
                pos_top="15%",
                pos_left="2%",
                textstyle_opts=opts.TextStyleOpts(font_size=13),
            ),
        )
        pie.set_colors(["#3498db", "#f39c12", "#27ae60", "#95a5a6"])
        self._show_chart(pie)

    def _render_direction_bar(self, samples):
        from pyecharts.charts import Bar
        from pyecharts import options as opts

        dir_counts = {}
        for s in samples:
            dir_counts[s.transform_direction] = dir_counts.get(s.transform_direction, 0) + 1

        if not dir_counts:
            self._show_message("<h3 style='padding:40px;text-align:center;'>暂无数据</h3>")
            return

        sorted_items = sorted(dir_counts.items(), key=lambda x: -x[1])
        x_data = [item[0] for item in sorted_items]
        y_data = [item[1] for item in sorted_items]

        bar = Bar(init_opts=opts.InitOpts(width="100%", height="480px", bg_color="#ffffff"))
        bar.add_xaxis(x_data)
        bar.add_yaxis(
            "数量",
            y_data,
            label_opts=opts.LabelOpts(position="top", font_size=12, font_weight="bold"),
            bar_max_width="60",
        )
        bar.set_global_opts(
            title_opts=opts.TitleOpts(
                title="改造方向分布",
                subtitle=f"共 {len(dir_counts)} 种改造方向",
                title_textstyle_opts=opts.TextStyleOpts(font_size=20, font_weight="bold"),
                pos_left="center",
            ),
            xaxis_opts=opts.AxisOpts(
                axislabel_opts=opts.LabelOpts(rotate=30, font_size=12),
                name="改造方向",
                name_textstyle_opts=opts.TextStyleOpts(font_size=13),
            ),
            yaxis_opts=opts.AxisOpts(
                name="数量",
                name_textstyle_opts=opts.TextStyleOpts(font_size=13),
                axislabel_opts=opts.LabelOpts(font_size=12),
            ),
            datazoom_opts=[
                opts.DataZoomOpts(type_="inside", range_start=0, range_end=100),
                opts.DataZoomOpts(type_="slider", range_start=0, range_end=100, pos_bottom="5%"),
            ],
        )
        bar.set_colors(["#3498db"])
        self._show_chart(bar)

    def _render_eval_bar(self, session):
        from pyecharts.charts import Bar
        from pyecharts import options as opts

        records = session.query(AdjustmentRecord).all()
        eval_counts = {}
        for r in records:
            eval_counts[r.result_eval] = eval_counts.get(r.result_eval, 0) + 1

        if not eval_counts:
            self._show_message("<h3 style='padding:40px;text-align:center;'>暂无数据</h3>")
            return

        order = ["成功", "部分成功", "失败"]
        x_data = [k for k in order if k in eval_counts]
        y_data = [eval_counts[k] for k in x_data]
        color_map = {"成功": "#27ae60", "部分成功": "#f39c12", "失败": "#e74c3c"}
        color_list = [color_map[k] for k in x_data]

        bar = Bar(init_opts=opts.InitOpts(width="100%", height="480px", bg_color="#ffffff"))
        bar.add_xaxis(x_data)
        bar.add_yaxis(
            "次数",
            y_data,
            label_opts=opts.LabelOpts(position="top", font_size=14, font_weight="bold"),
            bar_max_width="120",
        )
        bar.set_colors(color_list)
        bar.set_global_opts(
            title_opts=opts.TitleOpts(
                title="调整结果评价统计",
                subtitle=f"共 {len(records)} 条调整记录",
                title_textstyle_opts=opts.TextStyleOpts(font_size=20, font_weight="bold"),
                pos_left="center",
            ),
            xaxis_opts=opts.AxisOpts(
                axislabel_opts=opts.LabelOpts(font_size=14, font_weight="bold"),
                name="评价结果",
                name_textstyle_opts=opts.TextStyleOpts(font_size=13),
            ),
            yaxis_opts=opts.AxisOpts(
                name="次数",
                name_textstyle_opts=opts.TextStyleOpts(font_size=13),
                axislabel_opts=opts.LabelOpts(font_size=12),
            ),
            tooltip_opts=opts.TooltipOpts(
                trigger="axis",
                axis_pointer_type="shadow",
                formatter="{b}: {c} 次",
            ),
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
            self._show_message("<h3 style='padding:40px;text-align:center;'>暂无数据</h3>")
            return

        sorted_items = sorted(month_counts.items())
        x_data = [item[0] for item in sorted_items]
        y_data = [item[1] for item in sorted_items]
        max_val = max(y_data) if y_data else 1

        line = Line(init_opts=opts.InitOpts(width="100%", height="480px", bg_color="#ffffff"))
        line.add_xaxis(x_data)
        line.add_yaxis(
            "打样数量",
            y_data,
            is_smooth=True,
            linestyle_opts=opts.LineStyleOpts(width=3, color="#e67e22"),
            areastyle_opts=opts.AreaStyleOpts(opacity=0.3, color="#e67e22"),
            label_opts=opts.LabelOpts(position="top", font_size=12, font_weight="bold"),
            symbol_size=10,
            markpoint_opts=opts.MarkPointOpts(
                data=[
                    opts.MarkPointItem(type_="max", name="峰值"),
                    opts.MarkPointItem(type_="min", name="低谷"),
                ]
            ),
            markline_opts=opts.MarkLineOpts(
                data=[opts.MarkLineItem(type_="average", name="平均值")]
            ),
        )
        line.set_global_opts(
            title_opts=opts.TitleOpts(
                title="月度打样趋势",
                subtitle=f"共 {len(x_data)} 个月 / 总计 {sum(y_data)} 条试样",
                title_textstyle_opts=opts.TextStyleOpts(font_size=20, font_weight="bold"),
                pos_left="center",
            ),
            xaxis_opts=opts.AxisOpts(
                axislabel_opts=opts.LabelOpts(rotate=30, font_size=12),
                name="月份",
                name_textstyle_opts=opts.TextStyleOpts(font_size=13),
            ),
            yaxis_opts=opts.AxisOpts(
                name="打样数量",
                name_textstyle_opts=opts.TextStyleOpts(font_size=13),
                axislabel_opts=opts.LabelOpts(font_size=12),
                max_=max_val + 1,
            ),
            tooltip_opts=opts.TooltipOpts(
                trigger="axis",
                formatter="{b}<br/>打样: {c} 条",
            ),
            datazoom_opts=[
                opts.DataZoomOpts(type_="inside", range_start=0, range_end=100),
            ],
        )
        line.set_colors(["#e67e22"])
        self._show_chart(line)

    def _show_chart(self, chart):
        import uuid
        filename = f"chart_{uuid.uuid4().hex}.html"
        filepath = os.path.join(self._temp_dir, filename)

        try:
            chart.render(filepath)
        except Exception as e:
            self._show_message(f"<h3 style='color:red;padding:40px;'>渲染图表失败：{str(e)}</h3>")
            return

        self._current_html = filepath
        self.web_view.load(QUrl.fromLocalFile(filepath))
        self._cleanup_old_files(filepath)

    def _cleanup_old_files(self, keep_file: str):
        try:
            for fname in os.listdir(self._temp_dir):
                fpath = os.path.join(self._temp_dir, fname)
                if fpath != keep_file and fname.startswith("chart_"):
                    try:
                        os.unlink(fpath)
                    except Exception:
                        pass
        except Exception:
            pass

    def cleanup(self):
        import shutil
        try:
            shutil.rmtree(self._temp_dir, ignore_errors=True)
        except Exception:
            pass
