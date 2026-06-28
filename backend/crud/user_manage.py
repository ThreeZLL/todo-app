"""用户管理 CRUD 操作层。"""

from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.models.organization import Organization
from backend.models.role import Role, user_roles
from backend.models.user import User


async def get_users_paginated(
    db: AsyncSession,
    page: int = 1,
    size: int = 20,
    keyword: str | None = None,
    org_id: int | None = None,
    is_active: bool | None = None,
) -> tuple[list[User], int]:
    """分页查询用户列表。

    Args:
        db: 异步数据库会话。
        page: 页码（从 1 开始）。
        size: 每页条数。
        keyword: 搜索关键词（匹配 username/real_name/phone）。
        org_id: 机构筛选。
        is_active: 状态筛选。

    Returns:
        (用户列表, 总数) 元组。
    """
    # 构建查询条件
    conditions = []
    if keyword:
        conditions.append(
            or_(
                User.username.contains(keyword),
                User.real_name.contains(keyword),
                User.phone.contains(keyword),
            )
        )
    if org_id is not None:
        conditions.append(User.org_id == org_id)
    if is_active is not None:
        conditions.append(User.is_active == is_active)

    # 查询总数
    count_query = select(func.count()).select_from(User)
    for cond in conditions:
        count_query = count_query.where(cond)
    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    # 查询分页数据
    query = (
        select(User)
        .options(
            selectinload(User.roles),
            selectinload(User.org).selectinload(Organization.parent),
        )
        .order_by(User.id)
        .offset((page - 1) * size)
        .limit(size)
    )
    for cond in conditions:
        query = query.where(cond)

    result = await db.execute(query)
    users = list(result.scalars().all())

    return users, total


async def get_user_by_id_with_relations(db: AsyncSession, user_id: int) -> User | None:
    """根据 ID 查询用户（含角色和机构关系）。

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


async def get_user_by_username(db: AsyncSession, username: str) -> User | None:
    """根据用户名查询用户。

    Args:
        db: 异步数据库会话。
        username: 用户名。

    Returns:
        用户对象，不存在则返回 None。
    """
    result = await db.execute(select(User).where(User.username == username))
    return result.scalar_one_or_none()


async def create_user(
    db: AsyncSession,
    username: str,
    password_hash: str,
    real_name: str | None = None,
    phone: str | None = None,
    org_id: int | None = None,
    role_ids: list[int] | None = None,
) -> User:
    """创建用户。

    Args:
        db: 异步数据库会话。
        username: 用户名。
        password_hash: 密码哈希。
        real_name: 姓名。
        phone: 手机号。
        org_id: 机构 ID。
        role_ids: 角色 ID 列表。

    Returns:
        创建后的用户对象。
    """
    user = User(
        username=username,
        password_hash=password_hash,
        real_name=real_name,
        phone=phone,
        org_id=org_id,
    )
    db.add(user)
    await db.flush()

    # 分配角色
    if role_ids:
        await db.execute(
            user_roles.insert(),
            [{"user_id": user.id, "role_id": rid} for rid in role_ids],
        )
        await db.flush()

    await db.refresh(user)
    return user


async def update_user_info(
    db: AsyncSession,
    user: User,
    username: str | None = None,
    real_name: str | None = None,
    phone: str | None = None,
    org_id: int | None = None,
) -> User:
    """更新用户信息。

    Args:
        db: 异步数据库会话。
        user: 用户对象。
        username: 用户名。
        real_name: 姓名。
        phone: 手机号。
        org_id: 机构 ID。

    Returns:
        更新后的用户对象。
    """
    if username is not None:
        user.username = username
    if real_name is not None:
        user.real_name = real_name
    if phone is not None:
        user.phone = phone
    if org_id is not None:
        user.org_id = org_id
    db.add(user)
    await db.flush()
    await db.refresh(user)
    return user


async def update_user_status(db: AsyncSession, user: User, is_active: bool) -> User:
    """更新用户状态。

    Args:
        db: 异步数据库会话。
        user: 用户对象。
        is_active: 是否启用。

    Returns:
        更新后的用户对象。
    """
    user.is_active = is_active
    db.add(user)
    await db.flush()
    await db.refresh(user)
    return user


async def update_user_password(db: AsyncSession, user: User, password_hash: str) -> None:
    """更新用户密码。

    Args:
        db: 异步数据库会话。
        user: 用户对象。
        password_hash: 新密码哈希。
    """
    user.password_hash = password_hash
    db.add(user)
    await db.flush()


async def assign_user_roles(db: AsyncSession, user_id: int, role_ids: list[int]) -> None:
    """全量覆盖用户的角色分配。

    Args:
        db: 异步数据库会话。
        user_id: 用户 ID。
        role_ids: 角色 ID 列表（全量覆盖）。
    """
    # 先删除旧关联
    await db.execute(delete(user_roles).where(user_roles.c.user_id == user_id))
    # 再批量插入新关联
    if role_ids:
        await db.execute(
            user_roles.insert(),
            [{"user_id": user_id, "role_id": rid} for rid in role_ids],
        )
    await db.flush()


async def delete_user(db: AsyncSession, user_id: int) -> bool:
    """删除用户。

    Args:
        db: 异步数据库会话。
        user_id: 用户 ID。

    Returns:
        是否删除成功。
    """
    await db.execute(delete(User).where(User.id == user_id))
    await db.flush()
    return True


async def get_user_role_ids(db: AsyncSession, user_id: int) -> list[int]:
    """获取用户的角色 ID 列表。

    Args:
        db: 异步数据库会话。
        user_id: 用户 ID。

    Returns:
        角色 ID 列表。
    """
    result = await db.execute(
        select(user_roles.c.role_id).where(user_roles.c.user_id == user_id)
    )
    return list(result.scalars().all())
