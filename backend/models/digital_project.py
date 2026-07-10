from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.core.database import Base

if TYPE_CHECKING:
    from backend.models.user import User


class ConstructionUnit(Base):
    """数字化转型项目建设单位字典。"""

    __tablename__ = "construction_units"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, comment="建设单位名称")
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0", comment="排序序号")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1", comment="是否启用")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), comment="创建时间")
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), comment="更新时间"
    )


class ProjectProgressType(Base):
    """数字化转型项目进度字典。"""

    __tablename__ = "project_progress_types"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, comment="项目进度名称")
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0", comment="排序序号")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1", comment="是否启用")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), comment="创建时间")
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), comment="更新时间"
    )


class ProjectType(Base):
    """数字化转型项目类型字典。"""

    __tablename__ = "project_types"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, comment="项目类型名称")
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0", comment="排序序号")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1", comment="是否启用")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), comment="创建时间")
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), comment="更新时间"
    )


class DigitalProject(Base):
    """数字化转型项目建设情况。"""

    __tablename__ = "digital_projects"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    construction_unit_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("construction_units.id", ondelete="RESTRICT"), nullable=False, index=True,
        comment="建设单位ID",
    )
    project_name: Mapped[str] = mapped_column(String(200), nullable=False, comment="项目名称")
    project_type_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("project_types.id", ondelete="SET NULL"), nullable=True, index=True,
        comment="项目类型ID",
    )
    system_intro: Mapped[str | None] = mapped_column(Text, nullable=True, comment="系统介绍")
    vendor: Mapped[str | None] = mapped_column(String(200), nullable=True, comment="厂家")
    project_progress_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("project_progress_types.id", ondelete="SET NULL"), nullable=True, index=True,
        comment="项目进度ID",
    )
    project_progress: Mapped[str | None] = mapped_column(String(100), nullable=True, comment="项目进度（兼容历史文本）")
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="项目开始时间")
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="项目结束时间")
    budget_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True, comment="预算（万元）")
    contract_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True, comment="合同（万元）")
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0", index=True, comment="排序序号")
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0", index=True, comment="是否删除")
    created_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, comment="创建人ID"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), comment="创建时间")
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), comment="更新时间"
    )

    construction_unit: Mapped[ConstructionUnit] = relationship("ConstructionUnit", lazy="selectin")
    project_type: Mapped[ProjectType | None] = relationship("ProjectType", lazy="selectin")
    project_progress_type: Mapped[ProjectProgressType | None] = relationship("ProjectProgressType", lazy="selectin")
    creator: Mapped["User | None"] = relationship("User", foreign_keys=[created_by], lazy="selectin")
    attachments: Mapped[list["DigitalProjectAttachment"]] = relationship(
        "DigitalProjectAttachment",
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="DigitalProjectAttachment.sort_order, DigitalProjectAttachment.created_at",
        primaryjoin="and_(DigitalProject.id == DigitalProjectAttachment.project_id, "
                    "DigitalProjectAttachment.is_deleted == False)",
        lazy="selectin",
    )


class DigitalProjectAttachment(Base):
    """数字化转型项目附件。"""

    __tablename__ = "digital_project_attachments"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("digital_projects.id", ondelete="CASCADE"), nullable=False, index=True,
        comment="项目ID",
    )
    file_name: Mapped[str] = mapped_column(String(255), nullable=False, comment="原始文件名")
    file_path: Mapped[str] = mapped_column(String(500), nullable=False, comment="存储路径")
    file_type: Mapped[str] = mapped_column(String(20), nullable=False, comment="文件扩展名")
    file_size: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0", comment="文件大小")
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0", comment="排序序号")
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0", index=True, comment="是否删除")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), comment="上传时间")

    project: Mapped[DigitalProject] = relationship("DigitalProject", back_populates="attachments")

class DigitalProjectOutcome(Base):
    """数字化转型项目建设成效。"""

    __tablename__ = "digital_project_outcomes"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    construction_unit_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("construction_units.id", ondelete="RESTRICT"), nullable=False, index=True,
        comment="建设单位ID",
    )
    project_name: Mapped[str] = mapped_column(String(200), nullable=False, comment="项目名称")
    construction_outcome: Mapped[str | None] = mapped_column(Text, nullable=True, comment="建设成效")
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0", index=True, comment="排序序号")
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0", index=True, comment="是否删除")
    created_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, comment="创建人ID"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), comment="创建时间")
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), comment="更新时间"
    )

    construction_unit: Mapped[ConstructionUnit] = relationship("ConstructionUnit", lazy="selectin")
    creator: Mapped["User | None"] = relationship("User", foreign_keys=[created_by], lazy="selectin")
    attachments: Mapped[list["DigitalProjectOutcomeAttachment"]] = relationship(
        "DigitalProjectOutcomeAttachment",
        back_populates="outcome",
        cascade="all, delete-orphan",
        order_by="DigitalProjectOutcomeAttachment.sort_order, DigitalProjectOutcomeAttachment.created_at",
        primaryjoin="and_(DigitalProjectOutcome.id == DigitalProjectOutcomeAttachment.outcome_id, "
                    "DigitalProjectOutcomeAttachment.is_deleted == False)",
        lazy="selectin",
    )


class DigitalProjectOutcomeAttachment(Base):
    """数字化转型项目建设成效附件。"""

    __tablename__ = "digital_project_outcome_attachments"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    outcome_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("digital_project_outcomes.id", ondelete="CASCADE"), nullable=False, index=True,
        comment="建设成效ID",
    )
    file_name: Mapped[str] = mapped_column(String(255), nullable=False, comment="原始文件名")
    file_path: Mapped[str] = mapped_column(String(500), nullable=False, comment="存储路径")
    file_type: Mapped[str] = mapped_column(String(20), nullable=False, comment="文件扩展名")
    file_size: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0", comment="文件大小")
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0", comment="排序序号")
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0", index=True, comment="是否删除")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), comment="上传时间")

    outcome: Mapped[DigitalProjectOutcome] = relationship("DigitalProjectOutcome", back_populates="attachments")
