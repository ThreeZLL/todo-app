"""机构 ORM 模型，对应数据库 organizations 表。"""

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.core.database import Base


class Organization(Base):
    """机构 ORM 模型，对应数据库 organizations 表。

    支持两级结构：公司（type=company）和部门（type=department）。
    部门的 parent_id 指向所属公司。
    """

    __tablename__ = "organizations"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, comment="机构名称")
    type: Mapped[str] = mapped_column(String(20), nullable=False, comment="类型：company/department")
    parent_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=True, comment="上级机构ID"
    )
    sort_order: Mapped[int] = mapped_column(Integer, default=0, comment="排序")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, comment="是否启用")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), comment="创建时间"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), comment="更新时间"
    )

    # 关系：子部门列表（仅部门级别）
    children: Mapped[list["Organization"]] = relationship(
        "Organization",
        back_populates="parent",
        cascade="all, delete-orphan",
    )
    parent: Mapped["Organization | None"] = relationship(
        "Organization", back_populates="children", remote_side=[id]
    )
