from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.todo import Todo
from backend.models.work_type import WorkType
from backend.schemas.work_type import WorkTypeCreate, WorkTypeUpdate


async def get_work_types(db: AsyncSession, include_inactive: bool = True) -> list[WorkType]:
    """查询工作类型列表。"""
    query = select(WorkType)
    if not include_inactive:
        query = query.where(WorkType.is_active == True)  # noqa: E712
    query = query.order_by(WorkType.sort_order.asc(), WorkType.id.asc())
    result = await db.execute(query)
    return list(result.scalars().all())


async def get_work_type(db: AsyncSession, work_type_id: int) -> WorkType | None:
    """按 ID 查询工作类型。"""
    result = await db.execute(select(WorkType).where(WorkType.id == work_type_id))
    return result.scalar_one_or_none()


async def get_work_type_by_name(db: AsyncSession, name: str) -> WorkType | None:
    """按名称查询工作类型。"""
    result = await db.execute(select(WorkType).where(WorkType.name == name.strip()))
    return result.scalar_one_or_none()


async def create_work_type(db: AsyncSession, data: WorkTypeCreate) -> WorkType:
    """创建工作类型。"""
    work_type = WorkType(
        name=data.name.strip(),
        sort_order=data.sort_order,
        is_active=data.is_active,
    )
    db.add(work_type)
    await db.flush()
    return work_type


async def update_work_type(db: AsyncSession, work_type: WorkType, data: WorkTypeUpdate) -> WorkType:
    """更新工作类型。"""
    if data.name is not None:
        work_type.name = data.name.strip()
    if data.sort_order is not None:
        work_type.sort_order = data.sort_order
    if data.is_active is not None:
        work_type.is_active = data.is_active
    await db.flush()
    return work_type


async def is_work_type_used(db: AsyncSession, work_type_id: int) -> bool:
    """判断工作类型是否已被待办引用。"""
    result = await db.execute(select(func.count()).select_from(Todo).where(Todo.work_type_id == work_type_id))
    return (result.scalar() or 0) > 0


async def delete_work_type(db: AsyncSession, work_type: WorkType) -> None:
    """删除未被引用的工作类型。"""
    await db.delete(work_type)
    await db.flush()