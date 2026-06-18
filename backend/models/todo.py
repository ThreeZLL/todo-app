"""Todo 及进度日志的 SQLAlchemy ORM 模型（对应现有数据库表结构）。"""

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.core.database import Base


class Todo(Base):
    """待办事项 ORM 模型，对应数据库 todos 表。"""

    __tablename__ = "todos"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    text: Mapped[str] = mapped_column(String(500), nullable=False, comment="任务内容")
    completed: Mapped[bool] = mapped_column(Boolean, default=False, comment="是否已完成")
    week_day: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="分配的星期（1-7）")
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="完成时间")
    hidden: Mapped[bool] = mapped_column(Boolean, default=False, comment="是否隐藏")
    status: Mapped[str] = mapped_column(String(20), default="pending", comment="状态: pending/active")
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="开始执行时间")
    priority: Mapped[int] = mapped_column(Integer, default=1, comment="优先级")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), comment="创建时间"
    )

    # 关联进度日志
    progress_logs: Mapped[list["ProgressLog"]] = relationship(
        "ProgressLog",
        back_populates="todo",
        cascade="all, delete-orphan",
        order_by="ProgressLog.created_at",
    )


class ProgressLog(Base):
    """任务进度日志 ORM 模型，对应数据库 progress_logs 表。"""

    __tablename__ = "progress_logs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    todo_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("todos.id", ondelete="CASCADE"), nullable=False
    )
    content: Mapped[str] = mapped_column(Text, nullable=False, comment="进度内容")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), comment="记录时间"
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True, comment="最后更新时间"
    )

    todo: Mapped["Todo"] = relationship("Todo", back_populates="progress_logs")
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
        Integer, ForeignKey("progress_logs.id", ondelete="CASCADE"), nullable=False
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
