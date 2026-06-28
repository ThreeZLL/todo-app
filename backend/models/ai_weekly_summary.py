"""AI 周报总结 ORM 模型，对应数据库 ai_weekly_summaries 表。"""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from backend.core.database import Base


class AIWeeklySummary(Base):
    """AI 周报总结 ORM 模型。

    存储用户通过 AI 生成的周报总结，支持后续查看和管理。
    """

    __tablename__ = "ai_weekly_summaries"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, comment="用户ID"
    )
    week_start: Mapped[str] = mapped_column(String(10), nullable=False, comment="周报起始日期 YYYY-MM-DD")
    week_end: Mapped[str] = mapped_column(String(10), nullable=False, comment="周报结束日期 YYYY-MM-DD")
    title: Mapped[str] = mapped_column(String(200), nullable=False, comment="周报标题")
    summary: Mapped[str] = mapped_column(Text, nullable=False, comment="AI 生成的周报总结内容")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), comment="创建时间"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), comment="更新时间"
    )
