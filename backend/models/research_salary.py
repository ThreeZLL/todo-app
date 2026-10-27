"""建设单位每月人员工资预估，金额单位万元。"""
from datetime import datetime
from decimal import Decimal
from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, Numeric, Text, func
from sqlalchemy.orm import Mapped, mapped_column
from backend.core.database import Base


class ResearchSalary(Base):
    __tablename__ = 'research_salaries'
    unit_id: Mapped[int] = mapped_column(ForeignKey('construction_units.id'), primary_key=True)
    amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    updated_by: Mapped[int] = mapped_column(BigInteger, ForeignKey('users.id'))
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class ResearchSalaryAudit(Base):
    __tablename__ = 'research_salary_audits'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    unit_id: Mapped[int] = mapped_column(ForeignKey('construction_units.id'), index=True)
    operator_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('users.id'))
    snapshot: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
