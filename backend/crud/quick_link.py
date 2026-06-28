from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.quick_link import QuickLink
from backend.schemas.quick_link import QuickLinkCreate, QuickLinkUpdate


async def get_quick_links(db: AsyncSession, include_inactive: bool = False) -> list[QuickLink]:
    """查询全局快捷入口。"""
    query = select(QuickLink)
    if not include_inactive:
        query = query.where(QuickLink.is_active == True)  # noqa: E712
    query = query.order_by(QuickLink.sort_order.asc(), QuickLink.id.asc())
    result = await db.execute(query)
    return list(result.scalars().all())


async def get_quick_link(db: AsyncSession, link_id: int) -> QuickLink | None:
    """查询单个快捷入口。"""
    result = await db.execute(select(QuickLink).where(QuickLink.id == link_id))
    return result.scalar_one_or_none()


async def create_quick_link(db: AsyncSession, data: QuickLinkCreate, user_id: int | None) -> QuickLink:
    """创建全局快捷入口。"""
    link = QuickLink(
        name=data.name,
        description=data.description,
        url=data.url,
        icon=data.icon,
        theme=data.theme,
        sort_order=data.sort_order,
        is_active=data.is_active,
        created_by=user_id,
    )
    db.add(link)
    await db.flush()
    return link


async def update_quick_link(db: AsyncSession, link: QuickLink, data: QuickLinkUpdate) -> QuickLink:
    """更新快捷入口。"""
    update_data = data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(link, key, value)
    await db.flush()
    return link


async def delete_quick_link(db: AsyncSession, link: QuickLink) -> None:
    """删除快捷入口。"""
    await db.delete(link)
    await db.flush()