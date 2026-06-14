from datetime import date

from sqlalchemy import ForeignKey, String, Date, Text, Integer, CheckConstraint, event, orm
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, validates


class Base(DeclarativeBase):
    pass


class Sample(Base):
    __tablename__ = "samples"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sample_no: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    original_type: Mapped[str] = mapped_column(String(100), nullable=False)
    transform_direction: Mapped[str] = mapped_column(String(100), nullable=False)
    sample_date: Mapped[date] = mapped_column(Date, nullable=False)
    responsible_person: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="进行中")
    final_result: Mapped[str | None] = mapped_column(String(50), nullable=True)

    adjustments: Mapped[list["AdjustmentRecord"]] = relationship(
        back_populates="sample",
        cascade="all, delete-orphan",
        order_by="AdjustmentRecord.adjust_date",
        lazy="selectin",
    )

    __table_args__ = (
        CheckConstraint(
            "length(trim(sample_no)) > 0",
            name="ck_sample_no_not_empty",
        ),
        CheckConstraint(
            "length(trim(original_type)) > 0",
            name="ck_original_type_not_empty",
        ),
        CheckConstraint(
            "length(trim(transform_direction)) > 0",
            name="ck_transform_direction_not_empty",
        ),
        CheckConstraint(
            "length(trim(responsible_person)) > 0",
            name="ck_responsible_person_not_empty",
        ),
        CheckConstraint(
            "status IN ('进行中', '版型定稿', '已完成', '已废弃')",
            name="ck_sample_status_enum",
        ),
        CheckConstraint(
            "final_result IS NULL OR final_result IN ('采用', '部分采用', '未采用')",
            name="ck_sample_final_result_enum",
        ),
    )

    STATUS_OPTIONS = ["进行中", "版型定稿", "已完成", "已废弃"]
    RESULT_OPTIONS = ["采用", "部分采用", "未采用"]

    @validates("sample_no")
    def _validate_sample_no(self, key, value):
        if value is None or not str(value).strip():
            raise ValueError("试样编号不能为空")
        return str(value).strip()

    @validates("original_type")
    def _validate_original_type(self, key, value):
        if value is None or not str(value).strip():
            raise ValueError("原衣类型不能为空")
        return str(value).strip()

    @validates("transform_direction")
    def _validate_transform_direction(self, key, value):
        if value is None or not str(value).strip():
            raise ValueError("改造方向不能为空")
        return str(value).strip()

    @validates("responsible_person")
    def _validate_responsible_person(self, key, value):
        if value is None or not str(value).strip():
            raise ValueError("负责人不能为空")
        return str(value).strip()

    @validates("sample_date")
    def _validate_sample_date(self, key, value):
        if value is None:
            raise ValueError("打样日期不能为空")
        if isinstance(value, date) and value > date.today():
            raise ValueError("打样日期不能晚于当前日期")
        return value

    @validates("status")
    def _validate_status(self, key, value):
        if value is None or not str(value).strip():
            raise ValueError("试样状态不能为空")
        if value not in self.STATUS_OPTIONS:
            raise ValueError(f"无效的试样状态: {value}")
        return value

    @validates("final_result")
    def _validate_final_result(self, key, value):
        if value is not None and str(value).strip() == "":
            return None
        if value is not None and value not in self.RESULT_OPTIONS:
            raise ValueError(f"无效的最终采用结果: {value}")
        return value if value else None

    def __repr__(self) -> str:
        return f"<Sample {self.sample_no}>"


class AdjustmentRecord(Base):
    __tablename__ = "adjustment_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sample_id: Mapped[int] = mapped_column(ForeignKey("samples.id"), nullable=False)
    adjust_date: Mapped[date] = mapped_column(Date, nullable=False)
    adjust_part: Mapped[str] = mapped_column(String(100), nullable=False)
    adjust_method: Mapped[str] = mapped_column(String(200), nullable=False)
    result_eval: Mapped[str] = mapped_column(String(20), nullable=False)
    remark: Mapped[str | None] = mapped_column(Text, nullable=True)

    sample: Mapped["Sample"] = relationship(back_populates="adjustments", lazy="selectin")

    __table_args__ = (
        CheckConstraint(
            "length(trim(adjust_part)) > 0",
            name="ck_adjust_part_not_empty",
        ),
        CheckConstraint(
            "length(trim(adjust_method)) > 0",
            name="ck_adjust_method_not_empty",
        ),
        CheckConstraint(
            "result_eval IN ('成功', '部分成功', '失败')",
            name="ck_result_eval_enum",
        ),
        CheckConstraint(
            "result_eval <> '失败' OR (remark IS NOT NULL AND length(trim(remark)) >= 5)",
            name="ck_failed_requires_remark",
        ),
    )

    EVAL_OPTIONS = ["成功", "部分成功", "失败"]

    @validates("adjust_date")
    def _validate_adjust_date(self, key, value):
        if value is None:
            raise ValueError("调整日期不能为空")
        if isinstance(value, date) and value > date.today():
            raise ValueError("调整日期不能晚于当前日期")
        return value

    @validates("adjust_part")
    def _validate_adjust_part(self, key, value):
        if value is None or not str(value).strip():
            raise ValueError("调整部位不能为空")
        return str(value).strip()

    @validates("adjust_method")
    def _validate_adjust_method(self, key, value):
        if value is None or not str(value).strip():
            raise ValueError("调整方式不能为空")
        return str(value).strip()

    @validates("result_eval")
    def _validate_result_eval(self, key, value):
        if value is None or not str(value).strip():
            raise ValueError("结果评价不能为空")
        if value not in self.EVAL_OPTIONS:
            raise ValueError(f"无效的结果评价: {value}")
        return value

    @validates("remark")
    def _validate_remark(self, key, value):
        if value is not None and str(value).strip() == "":
            return None
        return value.strip() if value else None

    def __repr__(self) -> str:
        return f"<AdjustmentRecord {self.id} for Sample {self.sample_id}>"


@event.listens_for(Sample, "before_insert")
@event.listens_for(Sample, "before_update")
def _sample_before_save(mapper, connection, target: Sample):
    if target.status == "已完成" and not target.final_result:
        raise ValueError('试样状态为"已完成"时，必须填写最终采用结果')


@event.listens_for(AdjustmentRecord, "before_insert")
@event.listens_for(AdjustmentRecord, "before_update")
def _adjustment_before_save(mapper, connection, target: AdjustmentRecord):
    if target.result_eval == "失败":
        if not target.remark or len(target.remark.strip()) < 5:
            raise ValueError('结果评价为"失败"时，备注不能为空且不少于5个字')


@event.listens_for(orm.Session, "before_flush")
def _session_before_flush(session, flush_context, instances):
    from sqlalchemy import inspect

    all_candidates = set()
    all_candidates.update(session.new)
    all_candidates.update(session.dirty)

    for obj in all_candidates:
        if isinstance(obj, Sample):
            if obj.status == "版型定稿":
                try:
                    adjustments_count = len(obj.adjustments)
                except Exception:
                    adjustments_count = 0
                if adjustments_count < 2:
                    raise ValueError(
                        f'试样编号 "{obj.sample_no}" 标记为"版型定稿"前，同一试样至少需要两条调整记录（当前 {adjustments_count} 条）'
                    )

            if obj.status == "已完成" and not obj.final_result:
                raise ValueError(
                    f'试样编号 "{obj.sample_no}" 状态为"已完成"时，必须填写最终采用结果'
                )
