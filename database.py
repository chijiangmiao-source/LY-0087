import os
from datetime import date

from sqlalchemy import create_engine, inspect as sa_inspect, text
from sqlalchemy.orm import sessionmaker, Session

from models import Base

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
os.makedirs(DATA_DIR, exist_ok=True)

DB_PATH = os.path.join(DATA_DIR, "studio.db")
DB_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(DB_URL, echo=False)
SessionFactory = sessionmaker(bind=engine)


def _db_has_table(name: str) -> bool:
    insp = sa_inspect(engine)
    return insp.has_table(name)


def _ensure_check_constraints():
    """对旧数据库缺少的 CheckConstraint 进行重建（SQLite 不支持 ALTER TABLE ADD CONSTRAINT，
    故通过新建表并迁移数据的方式补齐）。"""
    from models import Sample, AdjustmentRecord

    for model, expected_constraints in [
        (
            Sample,
            {
                "ck_sample_no_not_empty",
                "ck_original_type_not_empty",
                "ck_transform_direction_not_empty",
                "ck_responsible_person_not_empty",
                "ck_sample_status_enum",
                "ck_sample_final_result_enum",
            },
        ),
        (
            AdjustmentRecord,
            {
                "ck_adjust_part_not_empty",
                "ck_adjust_method_not_empty",
                "ck_result_eval_enum",
                "ck_failed_requires_remark",
            },
        ),
    ]:
        with engine.connect() as conn:
            result = conn.execute(text(f"PRAGMA index_list({model.__tablename__})")).fetchall()
            existing_names = set()
            for row in result:
                existing_names.add(row[1])
            existing_names.update(_get_check_constraint_names(model.__tablename__, conn))

            missing = expected_constraints - existing_names
            if missing:
                _recreate_table_with_constraints(model, conn)

    with engine.connect() as conn:
        conn.commit()


def _get_check_constraint_names(table_name: str, conn) -> set[str]:
    rows = conn.execute(text(f"SELECT * FROM sqlite_master WHERE type='table' AND name=:t"), {"t": table_name}).fetchall()
    names = set()
    if not rows:
        return names
    sql = rows[0][4] if len(rows[0]) > 4 else ""
    for ck_name in [
        "ck_sample_no_not_empty", "ck_original_type_not_empty",
        "ck_transform_direction_not_empty", "ck_responsible_person_not_empty",
        "ck_sample_status_enum", "ck_sample_final_result_enum",
        "ck_adjust_part_not_empty", "ck_adjust_method_not_empty",
        "ck_result_eval_enum", "ck_failed_requires_remark",
    ]:
        if ck_name in sql:
            names.add(ck_name)
    return names


def _recreate_table_with_constraints(model, conn):
    """通过临时表迁移数据的方式重建表，确保约束完备。"""
    import shutil
    from datetime import datetime

    backup_path = f"{DB_PATH}.backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    try:
        shutil.copy2(DB_PATH, backup_path)
    except Exception:
        pass

    table_name = model.__tablename__
    columns = []
    for col in model.__table__.columns:
        columns.append(f"{col.name} {col.type.compile(dialect=engine.dialect)}")

    const_statements = []
    for const in model.__table__.constraints:
        const_statements.append(str(const.compile(dialect=engine.dialect)))

    create_sql = (
        f"CREATE TABLE {table_name}_new (\n"
        + ",\n    ".join(columns + const_statements)
        + "\n);"
    )

    conn.execute(text(f"ALTER TABLE {table_name} RENAME TO {table_name}_old"))
    conn.execute(text(create_sql))

    column_names = [c.name for c in model.__table__.columns]
    cols_str = ", ".join(column_names)
    conn.execute(text(f"INSERT INTO {table_name}_new ({cols_str}) SELECT {cols_str} FROM {table_name}_old"))
    conn.execute(text(f"DROP TABLE {table_name}_old"))
    conn.commit()


def init_db():
    Base.metadata.create_all(engine)
    try:
        _ensure_check_constraints()
    except Exception:
        pass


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
