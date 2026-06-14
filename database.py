import os
from datetime import date

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

from models import Base

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
os.makedirs(DATA_DIR, exist_ok=True)

DB_PATH = os.path.join(DATA_DIR, "studio.db")
DB_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(DB_URL, echo=False)
SessionFactory = sessionmaker(bind=engine)


def init_db():
    Base.metadata.create_all(engine)


def get_session() -> Session:
    return SessionFactory()


def validate_sample(session, data: dict, exclude_id: int | None = None) -> list[str]:
    errors = []

    if not data.get("sample_no", "").strip():
        errors.append("试样编号不能为空")
    else:
        from models import Sample
        query = session.query(Sample).filter(Sample.sample_no == data["sample_no"].strip())
        if exclude_id is not None:
            query = query.filter(Sample.id != exclude_id)
        if query.first() is not None:
            errors.append("试样编号已存在，不能重复")

    if not data.get("original_type", "").strip():
        errors.append("原衣类型不能为空")

    if not data.get("transform_direction", "").strip():
        errors.append("改造方向不能为空")

    if data.get("sample_date") is None:
        errors.append("打样日期不能为空")
    elif isinstance(data["sample_date"], date) and data["sample_date"] > date.today():
        errors.append("打样日期不能晚于当前日期")

    if not data.get("responsible_person", "").strip():
        errors.append("负责人不能为空")

    if data.get("status") == "已完成" and not data.get("final_result", "").strip():
        errors.append('试样状态为"已完成"时，必须填写最终采用结果')

    if data.get("status") == "版型定稿":
        from models import Sample
        if exclude_id is not None:
            sample = session.query(Sample).filter(Sample.id == exclude_id).first()
            if sample is not None:
                adj_count = len(sample.adjustments)
            else:
                adj_count = 0
        else:
            adj_count = 0
        if adj_count < 2:
            errors.append('标记为"版型定稿"前，同一试样至少需要两条调整记录')

    return errors


def validate_adjustment(data: dict) -> list[str]:
    errors = []

    if data.get("adjust_date") is None:
        errors.append("调整日期不能为空")
    elif isinstance(data["adjust_date"], date) and data["adjust_date"] > date.today():
        errors.append("调整日期不能晚于当前日期")

    if not data.get("adjust_part", "").strip():
        errors.append("调整部位不能为空")

    if not data.get("adjust_method", "").strip():
        errors.append("调整方式不能为空")

    if not data.get("result_eval", "").strip():
        errors.append("结果评价不能为空")

    if data.get("result_eval") == "失败":
        remark = data.get("remark", "").strip()
        if not remark:
            errors.append('结果评价为"失败"时，备注不能为空')
        elif len(remark) < 5:
            errors.append('结果评价为"失败"时，备注不能少于5个字')

    return errors
