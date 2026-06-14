import os

from PyQt6.QtWidgets import QFileDialog, QMessageBox

import pandas as pd

from database import get_session
from models import Sample, AdjustmentRecord


def export_samples(parent_widget):
    file_path, file_filter = QFileDialog.getSaveFileName(
        parent_widget,
        "导出试样数据",
        os.path.expanduser("~"),
        "Excel 文件 (*.xlsx);;CSV 文件 (*.csv)"
    )
    if not file_path:
        return

    session = get_session()
    try:
        samples = session.query(Sample).all()

        rows = []
        for s in samples:
            rows.append({
                "试样编号": s.sample_no,
                "原衣类型": s.original_type,
                "改造方向": s.transform_direction,
                "打样日期": str(s.sample_date),
                "负责人": s.responsible_person,
                "试样状态": s.status,
                "最终采用结果": s.final_result or "",
                "调整记录数": len(s.adjustments),
            })

        df = pd.DataFrame(rows)

        if file_path.endswith(".csv"):
            df.to_csv(file_path, index=False, encoding="utf-8-sig")
        else:
            with pd.ExcelWriter(file_path, engine="openpyxl") as writer:
                df.to_excel(writer, sheet_name="试样汇总", index=False)

                adj_rows = []
                for s in samples:
                    for a in s.adjustments:
                        adj_rows.append({
                            "试样编号": s.sample_no,
                            "调整日期": str(a.adjust_date),
                            "调整部位": a.adjust_part,
                            "调整方式": a.adjust_method,
                            "结果评价": a.result_eval,
                            "备注": a.remark or "",
                        })
                if adj_rows:
                    adj_df = pd.DataFrame(adj_rows)
                    adj_df.to_excel(writer, sheet_name="调整记录明细", index=False)

        QMessageBox.information(parent_widget, "导出成功", f"数据已导出至：\n{file_path}")
    except Exception as e:
        QMessageBox.critical(parent_widget, "导出失败", f"导出时发生错误：\n{str(e)}")
    finally:
        session.close()
