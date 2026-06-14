from datetime import date

from sqlalchemy import ForeignKey, String, Date, Text, Integer
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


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
        back_populates="sample", cascade="all, delete-orphan", order_by="AdjustmentRecord.adjust_date"
    )

    STATUS_OPTIONS = ["进行中", "版型定稿", "已完成", "已废弃"]
    RESULT_OPTIONS = ["采用", "部分采用", "未采用"]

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

    sample: Mapped["Sample"] = relationship(back_populates="adjustments")

    EVAL_OPTIONS = ["成功", "部分成功", "失败"]

    def __repr__(self) -> str:
        return f"<AdjustmentRecord {self.id} for Sample {self.sample_id}>"
