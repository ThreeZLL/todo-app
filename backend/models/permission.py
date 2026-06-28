"""权限 ORM 模型，对应数据库 permissions 表。"""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.core.database import Base


class Permission(Base):
    """权限 ORM 模型，对应数据库 permissions 表。

    权限分两类：
    - menu: 菜单（页面）权限，控制侧边栏菜单显示
    - button: 按钮权限，控制页面内操作按钮显示

    通过 parent_id 构建权限树形结构。
    """

    __tablename__ = "permissions"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, comment="权限名称")
    code: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, comment="权限编码")
    type: Mapped[str] = mapped_column(String(20), nullable=False, comment="类型：menu/button")
    parent_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("permissions.id", ondelete="CASCADE"), nullable=True, comment="父权限ID"
    )
    sort_order: Mapped[int] = mapped_column(Integer, default=0, comment="排序")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), comment="创建时间"
    )

    # 关系
    children: Mapped[list["Permission"]] = relationship(
        "Permission", back_populates="parent", cascade="all, delete-orphan"
    )
    parent: Mapped["Permission | None"] = relationship(
        "Permission", back_populates="children", remote_side=[id]
    )
    roles: Mapped[list["Role"]] = relationship(
        "Role", secondary="role_permissions", back_populates="permissions"
    )
