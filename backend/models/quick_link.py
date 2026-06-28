from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.core.database import Base


class QuickLink(Base):
    """用户个人快捷入口。"""

    __tablename__ = "quick_links"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, comment="入口名称")
    description: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="说明")
    url: Mapped[str] = mapped_column(String(500), nullable=False, comment="网址")
    icon: Mapped[str | None] = mapped_column(String(10), nullable=True, comment="图标文字")
    theme: Mapped[str | None] = mapped_column(String(30), nullable=True, comment="主题")
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0", comment="排序序号")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1", comment="是否启用")
    created_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True, comment="创建人ID"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), comment="创建时间")
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), comment="更新时间"
    )

    creator = relationship("User", lazy="selectin")