"""用户 ORM 模型，对应数据库 users 表。"""

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.core.database import Base


class User(Base):
    """用户 ORM 模型，对应数据库 users 表。"""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, comment="用户名")
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False, comment="bcrypt哈希")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, comment="是否启用")
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False, comment="是否管理员")
    real_name: Mapped[str | None] = mapped_column(String(50), nullable=True, comment="姓名")
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True, comment="手机号码")
    org_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True, comment="所属机构ID"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), comment="创建时间"
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), comment="更新时间"
    )

    # 关系
    org: Mapped["Organization | None"] = relationship("Organization", lazy="selectin")
    roles: Mapped[list["Role"]] = relationship(
        "Role", secondary="user_roles", backref="users", lazy="selectin"
    )
