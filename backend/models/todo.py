"""Todo 及进度日志的 SQLAlchemy ORM 模型（对应现有数据库表结构）。"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.core.database import Base

if TYPE_CHECKING:
    from backend.models.organization import Organization
    from backend.models.user import User
    from backend.models.work_type import WorkType


# 负责人多对多关联表（独立 Table，供 relationship secondary 引用）
class TodoAssignee(Base):
    """待办事项负责人关联表（多对多）。"""

    __tablename__ = "todo_assignees"

    todo_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("todos.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), comment="分配时间"
    )


class Todo(Base):
    """待办事项 ORM 模型，对应数据库 todos 表。"""

    __tablename__ = "todos"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    task_no: Mapped[str | None] = mapped_column(String(32), nullable=True, unique=True, comment="任务编号")
    text: Mapped[str] = mapped_column(String(500), nullable=False, comment="任务内容")
    completed: Mapped[bool] = mapped_column(Boolean, default=False, comment="是否已完成")
    week_day: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="分配的星期（1-7）")
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="完成时间")
    hidden: Mapped[bool] = mapped_column(Boolean, default=False, comment="是否隐藏")
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="删除时间")
    deleted_by: Mapped[int | None] = mapped_column(BigInteger, nullable=True, comment="删除人ID")
    status: Mapped[str] = mapped_column(String(20), default="pending", comment="状态: pending/active")
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="开始执行时间")
    priority: Mapped[int] = mapped_column(Integer, default=1, comment="优先级")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), comment="创建时间"
    )
    # 新增：部门归属、创建人、乐观锁版本号
    org_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("organizations.id", ondelete="SET NULL"),
        nullable=True, index=True, comment="所属部门ID（null=全局可见）"
    )
    created_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True, comment="创建人ID（不可变）"
    )
    version: Mapped[int] = mapped_column(
        Integer, default=1, server_default="1", comment="乐观锁版本号"
    )
    work_type_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("work_types.id", ondelete="SET NULL"),
        nullable=True, index=True, comment="工作类型ID（null=未分类）"
    )

    # 工作类型
    work_type: Mapped["WorkType | None"] = relationship("WorkType", lazy="selectin")

    # 关联进度日志
    progress_logs: Mapped[list["ProgressLog"]] = relationship(
        "ProgressLog",
        back_populates="todo",
        cascade="all, delete-orphan",
        order_by="ProgressLog.created_at",
        primaryjoin="and_(Todo.id == ProgressLog.todo_id, ProgressLog.parent_id == None)",
    )

    # 所属部门
    org: Mapped["Organization | None"] = relationship(
        "Organization", foreign_keys=[org_id], lazy="selectin"
    )

    # 创建人
    creator: Mapped["User | None"] = relationship(
        "User", foreign_keys=[created_by], lazy="selectin"
    )

    # 关联负责人（多对多）
    assignees: Mapped[list["User"]] = relationship(
        "User", secondary="todo_assignees", backref="assigned_todos", lazy="selectin"
    )

    # 操作日志
    operation_logs: Mapped[list["TodoOperationLog"]] = relationship(
        "TodoOperationLog",
        back_populates="todo",
        cascade="all, delete-orphan",
        order_by="TodoOperationLog.created_at.desc()",
        lazy="selectin",
    )


class TodoOperationLog(Base):
    """任务操作日志 ORM 模型，对应 todo_operation_logs 表。"""

    __tablename__ = "todo_operation_logs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    todo_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("todos.id", ondelete="CASCADE"), nullable=False, index=True
    )
    operator_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    action: Mapped[str] = mapped_column(String(50), nullable=False, comment="操作类型")
    action_label: Mapped[str] = mapped_column(String(100), nullable=False, comment="操作名称")
    before_text: Mapped[str | None] = mapped_column(Text, nullable=True, comment="操作前摘要")
    after_text: Mapped[str | None] = mapped_column(Text, nullable=True, comment="操作后摘要")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), comment="操作时间"
    )

    todo: Mapped["Todo"] = relationship("Todo", back_populates="operation_logs")
    operator: Mapped["User | None"] = relationship("User", foreign_keys=[operator_id], lazy="selectin")


class ProgressLog(Base):
    """任务进度日志 ORM 模型，对应数据库 progress_logs 表。"""

    __tablename__ = "progress_logs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    todo_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("todos.id", ondelete="CASCADE"), nullable=False
    )
    parent_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("progress_logs.id", ondelete="CASCADE"), nullable=True, index=True,
        comment="父进度日志 ID；空表示主日志",
    )
    content: Mapped[str] = mapped_column(Text, nullable=False, comment="进度内容")
    is_completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0", index=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="完成时间")
    is_reminded: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="0", index=True,
        comment="是否标记为提醒",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), comment="记录时间"
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True, comment="最后更新时间"
    )

    todo: Mapped["Todo"] = relationship("Todo", back_populates="progress_logs")
    parent: Mapped["ProgressLog | None"] = relationship(
        "ProgressLog", remote_side="ProgressLog.id", back_populates="children", foreign_keys=[parent_id]
    )
    children: Mapped[list["ProgressLog"]] = relationship(
        "ProgressLog", back_populates="parent", cascade="all, delete-orphan",
        order_by="ProgressLog.created_at", foreign_keys="ProgressLog.parent_id",
    )
    attachments: Mapped[list["ProgressLogAttachment"]] = relationship(
        "ProgressLogAttachment",
        back_populates="progress_log",
        cascade="all, delete-orphan",
        order_by="ProgressLogAttachment.sort_order, ProgressLogAttachment.created_at",
        primaryjoin="and_(ProgressLog.id == ProgressLogAttachment.log_id, "
                    "ProgressLogAttachment.is_deleted == False)",
    )


class ProgressLogAttachment(Base):
    """进度日志附件 ORM 模型，对应数据库 progress_log_attachments 表。"""

    __tablename__ = "progress_log_attachments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    log_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("progress_logs.id", ondelete="CASCADE"), nullable=False
    )
    file_name: Mapped[str] = mapped_column(String(255), nullable=False, comment="原始文件名")
    file_path: Mapped[str] = mapped_column(String(500), nullable=False, comment="存储路径")
    file_type: Mapped[str] = mapped_column(String(20), nullable=False, comment="文件扩展名")
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, comment="是否已删除（软删除）")
    sort_order: Mapped[int] = mapped_column(Integer, default=0, comment="排序序号（同日志内从小到大）")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), comment="上传时间"
    )

    progress_log: Mapped["ProgressLog"] = relationship("ProgressLog", back_populates="attachments")
