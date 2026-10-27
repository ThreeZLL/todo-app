from __future__ import annotations

import uuid
from datetime import date
from pathlib import Path

from sqlalchemy import case, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.core.config import settings
from backend.core.uploads import get_upload_dir
from backend.models.digital_project import ConstructionUnit, DigitalProject, DigitalProjectAttachment, ProjectProgressType, ProjectType
from backend.schemas.digital_project import (
    ConstructionUnitCreate,
    ConstructionUnitUpdate,
    DigitalProjectCreate,
    DigitalProjectReorderItem,
    DigitalProjectUpdate,
    ProjectProgressTypeCreate,
    ProjectProgressTypeUpdate,
    ProjectTypeCreate,
    ProjectTypeUpdate,
)

ALLOWED_ATTACHMENT_EXTENSIONS = {
    "pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx",
    "png", "jpg", "jpeg", "gif", "webp", "txt", "csv",
}


def _ensure_upload_dir() -> Path:
    """确保数字化项目附件目录存在。"""
    return get_upload_dir("digital-projects")


def _save_attachment_file(file_bytes: bytes, original_name: str) -> tuple[str, str, str, int]:
    """保存附件并返回原始名、存储路径、扩展名和文件大小。"""
    suffix = Path(original_name).suffix.lstrip(".").lower()
    if suffix not in ALLOWED_ATTACHMENT_EXTENSIONS:
        raise ValueError(f"不支持的文件类型：{suffix}")

    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    if len(file_bytes) > max_bytes:
        raise ValueError(f"文件大小超过限制（最大 {settings.max_upload_size_mb} MB）")

    upload_dir = _ensure_upload_dir()
    stored_name = f"{uuid.uuid4().hex}.{suffix}"
    stored_path = upload_dir / stored_name
    stored_path.write_bytes(file_bytes)
    return original_name, str(stored_path), suffix, len(file_bytes)


async def get_construction_units(db: AsyncSession, include_inactive: bool = False) -> list[ConstructionUnit]:
    """查询建设单位字典。"""
    query = select(ConstructionUnit)
    if not include_inactive:
        query = query.where(ConstructionUnit.is_active == True)  # noqa: E712
    query = query.order_by(ConstructionUnit.sort_order.asc(), ConstructionUnit.id.asc())
    result = await db.execute(query)
    return list(result.scalars().all())


async def get_construction_unit(db: AsyncSession, unit_id: int) -> ConstructionUnit | None:
    """查询单个建设单位。"""
    result = await db.execute(select(ConstructionUnit).where(ConstructionUnit.id == unit_id))
    return result.scalar_one_or_none()


async def get_construction_unit_by_name(db: AsyncSession, name: str) -> ConstructionUnit | None:
    """按名称查询建设单位。"""
    result = await db.execute(select(ConstructionUnit).where(ConstructionUnit.name == name.strip()))
    return result.scalar_one_or_none()


async def create_construction_unit(db: AsyncSession, data: ConstructionUnitCreate) -> ConstructionUnit:
    """创建或更新字典项。"""
    item = ConstructionUnit(**data.model_dump())
    db.add(item)
    await db.flush()
    return item


async def update_construction_unit(
    db: AsyncSession, item: ConstructionUnit, data: ConstructionUnitUpdate
) -> ConstructionUnit:
    """创建或更新字典项。"""
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(item, key, value)
    await db.flush()
    return item


async def is_construction_unit_used(db: AsyncSession, unit_id: int) -> bool:
    """判断字典项是否已被业务引用。"""
    result = await db.execute(
        select(func.count()).select_from(DigitalProject).where(
            DigitalProject.construction_unit_id == unit_id,
            DigitalProject.is_deleted == False,  # noqa: E712
        )
    )
    return int(result.scalar_one() or 0) > 0


async def delete_construction_unit(db: AsyncSession, item: ConstructionUnit) -> None:
    """删除未被引用的字典项。"""
    await db.delete(item)
    await db.flush()


async def get_project_progress_types(db: AsyncSession, include_inactive: bool = False) -> list[ProjectProgressType]:
    """创建或更新字典项。"""
    query = select(ProjectProgressType)
    if not include_inactive:
        query = query.where(ProjectProgressType.is_active == True)  # noqa: E712
    query = query.order_by(ProjectProgressType.sort_order.asc(), ProjectProgressType.id.asc())
    result = await db.execute(query)
    return list(result.scalars().all())


async def get_project_progress_type(db: AsyncSession, progress_id: int) -> ProjectProgressType | None:
    """查询单个项目进度字典。"""
    result = await db.execute(select(ProjectProgressType).where(ProjectProgressType.id == progress_id))
    return result.scalar_one_or_none()


async def get_project_progress_type_by_name(db: AsyncSession, name: str) -> ProjectProgressType | None:
    """删除未被引用的字典项。"""
    result = await db.execute(select(ProjectProgressType).where(ProjectProgressType.name == name.strip()))
    return result.scalar_one_or_none()


async def create_project_progress_type(db: AsyncSession, data: ProjectProgressTypeCreate) -> ProjectProgressType:
    """创建或更新字典项。"""
    item = ProjectProgressType(**data.model_dump())
    db.add(item)
    await db.flush()
    return item


async def update_project_progress_type(
    db: AsyncSession, item: ProjectProgressType, data: ProjectProgressTypeUpdate
) -> ProjectProgressType:
    """创建或更新字典项。"""
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(item, key, value)
    await db.flush()
    return item


async def is_project_progress_type_used(db: AsyncSession, progress_id: int) -> bool:
    """判断字典项是否已被业务引用。"""
    result = await db.execute(
        select(func.count()).select_from(DigitalProject).where(
            DigitalProject.project_progress_id == progress_id,
            DigitalProject.is_deleted == False,  # noqa: E712
        )
    )
    return int(result.scalar_one() or 0) > 0


async def delete_project_progress_type(db: AsyncSession, item: ProjectProgressType) -> None:
    """删除未被引用的字典项。"""
    await db.delete(item)
    await db.flush()


async def get_project_types(db: AsyncSession, include_inactive: bool = False) -> list[ProjectType]:
    """查询项目类型字典。"""
    query = select(ProjectType)
    if not include_inactive:
        query = query.where(ProjectType.is_active == True)  # noqa: E712
    query = query.order_by(ProjectType.sort_order.asc(), ProjectType.id.asc())
    result = await db.execute(query)
    return list(result.scalars().all())


async def get_project_type(db: AsyncSession, type_id: int) -> ProjectType | None:
    """查询单个项目类型字典。"""
    result = await db.execute(select(ProjectType).where(ProjectType.id == type_id))
    return result.scalar_one_or_none()


async def get_project_type_by_name(db: AsyncSession, name: str) -> ProjectType | None:
    """按名称查询项目类型字典。"""
    result = await db.execute(select(ProjectType).where(ProjectType.name == name.strip()))
    return result.scalar_one_or_none()


async def create_project_type(db: AsyncSession, data: ProjectTypeCreate) -> ProjectType:
    """创建项目类型字典项。"""
    item = ProjectType(**data.model_dump())
    db.add(item)
    await db.flush()
    return item


async def update_project_type(db: AsyncSession, item: ProjectType, data: ProjectTypeUpdate) -> ProjectType:
    """更新项目类型字典项。"""
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(item, key, value)
    await db.flush()
    return item


async def is_project_type_used(db: AsyncSession, type_id: int) -> bool:
    """判断项目类型是否已被业务引用。"""
    result = await db.execute(
        select(func.count()).select_from(DigitalProject).where(
            DigitalProject.project_type_id == type_id,
            DigitalProject.is_deleted == False,  # noqa: E712
        )
    )
    return int(result.scalar_one() or 0) > 0


async def delete_project_type(db: AsyncSession, item: ProjectType) -> None:
    """删除未被引用的项目类型字典项。"""
    await db.delete(item)
    await db.flush()


async def list_digital_projects(
    db: AsyncSession,
    construction_unit_id: int | None = None,
    progress: int | None = None,
    keyword: str | None = None,
    include_deleted: bool = False,
    project_type_id: int | None = None,
    start_year: int | None = None,
    end_year: int | None = None,
) -> list[DigitalProject]:
    """按筛选条件查询项目建设情况。"""
    query = select(DigitalProject).options(
        selectinload(DigitalProject.construction_unit),
        selectinload(DigitalProject.project_type),
        selectinload(DigitalProject.project_progress_type),
        selectinload(DigitalProject.attachments),
    )
    if not include_deleted:
        query = query.where(DigitalProject.is_deleted == False)  # noqa: E712
    if construction_unit_id is not None:
        query = query.where(DigitalProject.construction_unit_id == construction_unit_id)
    if project_type_id is not None:
        query = query.where(DigitalProject.project_type_id == project_type_id)
    if progress:
        query = query.where(DigitalProject.project_progress_id == progress)
    for column, year in ((DigitalProject.start_date, start_year), (DigitalProject.end_date, end_year)):
        if year is not None:
            query = query.where(column >= date(year, 1, 1), column <= date(year, 12, 31))
    normalized_keyword = (keyword or "").strip()
    if normalized_keyword:
        like = f"%{normalized_keyword}%"
        query = query.where(
            DigitalProject.project_name.like(like)
            | DigitalProject.vendor.like(like)
        )
    query = query.order_by(DigitalProject.sort_order.asc(), DigitalProject.id.asc())
    result = await db.execute(query)
    return list(result.scalars().unique().all())


async def get_digital_project(db: AsyncSession, project_id: int) -> DigitalProject | None:
    """查询单个项目建设情况。"""
    result = await db.execute(
        select(DigitalProject)
        .where(DigitalProject.id == project_id)
        .options(
            selectinload(DigitalProject.construction_unit),
            selectinload(DigitalProject.project_type),
            selectinload(DigitalProject.project_progress_type),
            selectinload(DigitalProject.attachments),
        )
    )
    return result.scalar_one_or_none()


async def create_digital_project(
    db: AsyncSession,
    data: DigitalProjectCreate,
    user_id: int | None,
) -> DigitalProject:
    """创建项目建设情况。"""
    item = DigitalProject(**data.model_dump(), created_by=user_id)
    db.add(item)
    await db.flush()
    return item


async def update_digital_project(db: AsyncSession, item: DigitalProject, data: DigitalProjectUpdate) -> DigitalProject:
    """更新项目建设情况。"""
    update_data = data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(item, key, value)
    await db.flush()
    return item


async def soft_delete_digital_project(db: AsyncSession, item: DigitalProject) -> None:
    """软删除项目建设情况。"""
    item.is_deleted = True
    await db.flush()


async def reorder_digital_projects(db: AsyncSession, items: list[DigitalProjectReorderItem]) -> None:
    """批量更新项目手动排序。"""
    if not items:
        return
    await db.execute(
        update(DigitalProject)
        .where(DigitalProject.id.in_([item.id for item in items]))
        .values(sort_order=case({item.id: item.sort_order for item in items}, value=DigitalProject.id))
    )
    await db.flush()


async def add_project_attachment(
    db: AsyncSession,
    project_id: int,
    file_bytes: bytes,
    original_name: str,
) -> DigitalProjectAttachment:
    """保存并新增项目附件。"""
    file_name, file_path, file_type, file_size = _save_attachment_file(file_bytes, original_name)
    result = await db.execute(
        select(DigitalProjectAttachment.sort_order)
        .where(
            DigitalProjectAttachment.project_id == project_id,
            DigitalProjectAttachment.is_deleted == False,  # noqa: E712
        )
        .order_by(DigitalProjectAttachment.sort_order.desc())
        .limit(1)
    )
    max_order = result.scalar_one_or_none() or 0
    attachment = DigitalProjectAttachment(
        project_id=project_id,
        file_name=file_name,
        file_path=file_path,
        file_type=file_type,
        file_size=file_size,
        sort_order=max_order + 1,
    )
    db.add(attachment)
    await db.flush()
    return attachment


async def get_project_attachment(db: AsyncSession, attachment_id: int) -> DigitalProjectAttachment | None:
    """查询未删除附件。"""
    result = await db.execute(
        select(DigitalProjectAttachment).where(
            DigitalProjectAttachment.id == attachment_id,
            DigitalProjectAttachment.is_deleted == False,  # noqa: E712
        )
    )
    return result.scalar_one_or_none()


async def soft_delete_project_attachment(db: AsyncSession, attachment: DigitalProjectAttachment) -> None:
    """软删除项目附件。"""
    attachment.is_deleted = True
    await db.flush()


