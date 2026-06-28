"""用户 CRUD 操作层。"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.models.organization import Organization
from backend.models.user import User


async def get_user_by_username(db: AsyncSession, username: str) -> User | None:
    """根据用户名查询用户（含角色、机构及机构父级关系）。

    Args:
        db: 异步数据库会话。
        username: 用户名。

    Returns:
        用户对象，不存在则返回 None。
    """
    result = await db.execute(
        select(User)
        .options(
            selectinload(User.roles),
            selectinload(User.org).selectinload(Organization.parent),
        )
        .where(User.username == username)
    )
    return result.scalar_one_or_none()


async def get_user_by_id(db: AsyncSession, user_id: int) -> User | None:
    """根据 ID 查询用户（含角色、机构及机构父级关系）。

    Args:
        db: 异步数据库会话。
        user_id: 用户 ID。

    Returns:
        用户对象，不存在则返回 None。
    """
    result = await db.execute(
        select(User)
        .options(
            selectinload(User.roles),
            selectinload(User.org).selectinload(Organization.parent),
        )
        .where(User.id == user_id)
    )
    return result.scalar_one_or_none()


async def create_user(db: AsyncSession, username: str, password_hash: str, is_admin: bool = False) -> User:
    """创建新用户。

    Args:
        db: 异步数据库会话。
        username: 用户名。
        password_hash: bcrypt 哈希后的密码。
        is_admin: 是否为管理员。

    Returns:
        创建的用户对象。
    """
    user = User(
        username=username,
        password_hash=password_hash,
        is_admin=is_admin,
    )
    db.add(user)
    await db.flush()
    await db.refresh(user)
    return user
