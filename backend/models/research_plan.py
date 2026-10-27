"""研发投入计划及年度支出，金额单位为万元。"""
from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.core.database import Base


class ResearchPlan(Base):
    __tablename__ = "research_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    unit_id: Mapped[int] = mapped_column(ForeignKey("construction_units.id"), index=True)
    project_name: Mapped[str] = mapped_column(String(200))
    content: Mapped[str] = mapped_column(Text)
    start_month: Mapped[str] = mapped_column(String(7))
    end_month: Mapped[str] = mapped_column(String(7))
    nature: Mapped[str] = mapped_column(String(30), index=True)
    remarks: Mapped[str] = mapped_column(Text, default="")
    supplemental_notes: Mapped[str] = mapped_column(Text, default="")
    project_status: Mapped[str] = mapped_column(String(20), default="正常推进", server_default="正常推进")
    version: Mapped[int] = mapped_column(Integer, default=1)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_by: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))
    updated_by: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())
    expenses: Mapped[list["ResearchPlanExpense"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="ResearchPlanExpense.sort_order")


class ResearchPlanExpense(Base):
    __tablename__ = "research_plan_expenses"
    __table_args__ = (UniqueConstraint("plan_id", "year", "category"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("research_plans.id"), index=True)
    year: Mapped[int] = mapped_column(Integer, index=True)
    category: Mapped[str] = mapped_column(String(30))
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    notes: Mapped[str] = mapped_column(String(500), default="")
    sort_order: Mapped[int] = mapped_column(Integer)


class ResearchPlanAudit(Base):
    __tablename__ = "research_plan_audits"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("research_plans.id"), index=True)
    operator_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(20))
    snapshot: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
