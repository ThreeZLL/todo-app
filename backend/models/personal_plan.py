"""个人计划中心的 ORM 模型。"""

from __future__ import annotations

from datetime import date, datetime, time
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, Date, DateTime, ForeignKey, Integer, String, Text, Time, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.core.database import Base

if TYPE_CHECKING:
    from backend.models.todo import Todo
    from backend.models.user import User


class PersonalPlanItem(Base):
    """用户在某一具体日期安排的一条计划。"""

    __tablename__ = "personal_plan_items"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    plan_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    start_time: Mapped[time | None] = mapped_column(Time, nullable=True, comment="计划开始时间")
    end_time: Mapped[time | None] = mapped_column(Time, nullable=True, comment="计划结束时间")
    content: Mapped[str] = mapped_column(Text, nullable=False)
    todo_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("todos.id", ondelete="SET NULL"), nullable=True, index=True)
    is_completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)

    user: Mapped["User"] = relationship("User", lazy="selectin")
    todo: Mapped["Todo | None"] = relationship("Todo", lazy="selectin")
    operation_logs: Mapped[list["PersonalPlanOperationLog"]] = relationship(
        "PersonalPlanOperationLog", back_populates="plan_item", cascade="all, delete-orphan", lazy="selectin"
    )


class PersonalPlanOperationLog(Base):
    """个人计划关键操作的审计记录。"""

    __tablename__ = "personal_plan_operation_logs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    plan_item_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("personal_plan_items.id", ondelete="SET NULL"), nullable=True, index=True)
    operator_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    before_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    after_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)

    plan_item: Mapped["PersonalPlanItem | None"] = relationship("PersonalPlanItem", back_populates="operation_logs")
