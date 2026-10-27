"""个人计划中心的数据访问与审计逻辑。"""

from datetime import date, time

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.models.personal_plan import PersonalPlanItem, PersonalPlanOperationLog
from backend.schemas.personal_plan import PersonalPlanItemCreate, PersonalPlanItemUpdate, PersonalPlanReorderItem


def _summary(item: PersonalPlanItem) -> str:
    time_range = ""
    if item.start_time is not None and item.end_time is not None:
        time_range = f" {item.start_time.strftime('%H:%M')}-{item.end_time.strftime('%H:%M')}"
    status = "｜已完成" if item.is_completed else ""
    return f"{item.plan_date.isoformat()}{time_range}｜{item.content}{status}"


def _validate_time_range(start_time: time | None, end_time: time | None) -> None:
    """确保计划时间段要么为空，要么为合法的同日时间段。"""
    if (start_time is None) != (end_time is None):
        raise ValueError("开始时间和结束时间需同时填写")
    if start_time is not None and end_time is not None and end_time <= start_time:
        raise ValueError("结束时间必须晚于开始时间")


def _log(db: AsyncSession, item: PersonalPlanItem | None, user_id: int, action: str, before: str | None = None, after: str | None = None) -> None:
    db.add(PersonalPlanOperationLog(plan_item_id=item.id if item else None, operator_id=user_id, action=action, before_text=before, after_text=after))


async def list_items(db: AsyncSession, user_id: int, start_date: date, end_date: date) -> list[PersonalPlanItem]:
    result = await db.execute(
        select(PersonalPlanItem)
        .where(PersonalPlanItem.user_id == user_id, PersonalPlanItem.plan_date.between(start_date, end_date))
        .options(selectinload(PersonalPlanItem.todo))
        .order_by(PersonalPlanItem.plan_date, PersonalPlanItem.sort_order, PersonalPlanItem.id)
    )
    return list(result.scalars().all())


async def get_item(db: AsyncSession, item_id: int, user_id: int) -> PersonalPlanItem | None:
    result = await db.execute(
        select(PersonalPlanItem)
        .where(PersonalPlanItem.id == item_id, PersonalPlanItem.user_id == user_id)
        .options(selectinload(PersonalPlanItem.todo))
    )
    return result.scalar_one_or_none()


async def create_item(db: AsyncSession, user_id: int, data: PersonalPlanItemCreate) -> PersonalPlanItem:
    last = await db.execute(
        select(PersonalPlanItem.sort_order)
        .where(PersonalPlanItem.user_id == user_id, PersonalPlanItem.plan_date == data.plan_date)
        .order_by(PersonalPlanItem.sort_order.desc()).limit(1)
    )
    _validate_time_range(data.start_time, data.end_time)
    item = PersonalPlanItem(
        user_id=user_id,
        plan_date=data.plan_date,
        start_time=data.start_time,
        end_time=data.end_time,
        content=data.content.strip(),
        todo_id=data.todo_id,
        sort_order=(last.scalar_one_or_none() or 0) + 1,
    )
    db.add(item)
    await db.flush()
    _log(db, item, user_id, "create", after=_summary(item))
    await db.flush()
    await db.refresh(item, attribute_names=["created_at", "updated_at", "todo"])
    return item


async def update_item(db: AsyncSession, item: PersonalPlanItem, user_id: int, data: PersonalPlanItemUpdate) -> PersonalPlanItem:
    before = _summary(item)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(item, field, value.strip() if field == "content" and isinstance(value, str) else value)
    _validate_time_range(item.start_time, item.end_time)
    await db.flush()
    _log(db, item, user_id, "update", before=before, after=_summary(item))
    await db.flush()
    await db.refresh(item, attribute_names=["created_at", "updated_at", "todo"])
    return item


async def delete_item(db: AsyncSession, item: PersonalPlanItem, user_id: int) -> None:
    _log(db, item, user_id, "delete", before=_summary(item))
    await db.delete(item)
    await db.flush()


async def reorder_items(db: AsyncSession, user_id: int, items: list[PersonalPlanReorderItem]) -> None:
    ids = [item.id for item in items]
    result = await db.execute(select(PersonalPlanItem).where(PersonalPlanItem.id.in_(ids), PersonalPlanItem.user_id == user_id))
    owned = {item.id: item for item in result.scalars().all()}
    if len(owned) != len(ids):
        raise LookupError("计划项不存在")
    for value in items:
        item = owned[value.id]
        before = _summary(item)
        item.plan_date = value.plan_date
        item.sort_order = value.sort_order
        _log(db, item, user_id, "move", before=before, after=_summary(item))
    await db.flush()
