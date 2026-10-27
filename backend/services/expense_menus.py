"""菜单访问控制、事务和版本审计。"""
import logging
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import undefer

from backend.models.expense_menu import ExpenseMenu, ExpenseMenuRevision
from backend.models.user import User
from backend.schemas.expense_menu import MenuContent, MenuPage, MenuSummary, MenuUpdate
from backend.services.menu_recognition import MenuError, recognize
from backend.core.config import settings

logger = logging.getLogger(__name__)


def visible(user: User):
    """所有读写及原图访问共用相同数据范围。"""
    return True if user.is_admin else ExpenseMenu.user_id == user.id


async def get_menu(db: AsyncSession, user: User, menu_id: int, source: bool = False) -> ExpenseMenu:
    query = select(ExpenseMenu).where(ExpenseMenu.id == menu_id, visible(user))
    if source:
        query = query.options(undefer(ExpenseMenu.source))
    menu = await db.scalar(query.execution_options(populate_existing=True))
    if menu is None:
        raise MenuError("MENU_NOT_FOUND", "菜单不存在或无权访问", 404)
    return menu


async def list_menus(db: AsyncSession, user: User, offset: int, limit: int) -> MenuPage:
    total = await db.scalar(select(func.count()).select_from(ExpenseMenu).where(visible(user)))
    rows = (await db.execute(select(
        ExpenseMenu.id, ExpenseMenu.filename, ExpenseMenu.status, ExpenseMenu.version, ExpenseMenu.created_at,
    ).where(visible(user)).order_by(ExpenseMenu.id.desc()).offset(offset).limit(limit))).mappings()
    return MenuPage(items=[MenuSummary.model_validate(row) for row in rows], total=total or 0)


async def create_menu(db: AsyncSession, user: User, filename: str, mime: str, source: bytes) -> ExpenseMenu:
    menu = ExpenseMenu(user_id=user.id, filename=filename, mime_type=mime, source=source,
                       content=MenuContent().model_dump(mode="json"), status="uploaded", version=1)
    db.add(menu)
    await db.flush()
    db.add(ExpenseMenuRevision(menu_id=menu.id, actor_id=user.id, version=1, action="uploaded", content=menu.content))
    await db.commit()
    await db.refresh(menu)
    return menu


async def persist(db: AsyncSession, user: User, menu_id: int, version: int, content: MenuContent,
                  action: str, model: str | None = None) -> ExpenseMenu:
    """条件更新避免覆盖其他核对结果；数据和审计记录在同一事务内提交。"""
    result = await db.execute(update(ExpenseMenu).where(
        ExpenseMenu.id == menu_id, visible(user), ExpenseMenu.version == version,
    ).values(content=content.model_dump(mode="json"), version=version + 1, status=action))
    if result.rowcount != 1:
        await db.rollback()
        raise MenuError("MENU_VERSION_CONFLICT", "菜单已被更新，请重新打开后核对，当前修改尚未保存", 409)
    db.add(ExpenseMenuRevision(menu_id=menu_id, actor_id=user.id, version=version + 1,
                              action=action, model=model, content=content.model_dump(mode="json")))
    await db.commit()
    return await get_menu(db, user, menu_id)


async def update_menu(db: AsyncSession, user: User, menu_id: int, payload: MenuUpdate) -> ExpenseMenu:
    await get_menu(db, user, menu_id)
    return await persist(db, user, menu_id, payload.version, payload.content, "confirmed" if payload.confirm else "draft")


async def recognize_menu(db: AsyncSession, user: User, menu_id: int, version: int) -> ExpenseMenu:
    menu = await get_menu(db, user, menu_id, source=True)
    if menu.version != version:
        raise MenuError("MENU_VERSION_CONFLICT", "菜单已被更新，请重新打开", 409)
    source, mime = menu.source, menu.mime_type
    # 远端调用不占用数据库连接；写入时重新校验版本和可见范围。
    await db.commit()
    try:
        content = await recognize(source, mime)
    except MenuError as exc:
        logger.warning("Menu recognition failed menu_id=%s actor_id=%s code=%s", menu_id, user.id, exc.code)
        raise
    return await persist(db, user, menu_id, version, content, "recognized", settings.menu_recognition_model)


async def revisions(db: AsyncSession, user: User, menu_id: int, offset: int, limit: int) -> list[ExpenseMenuRevision]:
    await get_menu(db, user, menu_id)
    return list((await db.scalars(select(ExpenseMenuRevision).where(
        ExpenseMenuRevision.menu_id == menu_id,
    ).order_by(ExpenseMenuRevision.version.desc()).offset(offset).limit(limit))).all())
