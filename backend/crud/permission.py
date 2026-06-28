"""权限 CRUD 操作层。"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.models.permission import Permission
from backend.models.role import Role, role_permissions, user_roles


async def get_all_permissions(db: AsyncSession) -> list[Permission]:
    """获取所有权限（按排序）。

    Args:
        db: 异步数据库会话。

    Returns:
        权限列表。
    """
    result = await db.execute(
        select(Permission).order_by(Permission.sort_order, Permission.id)
    )
    return list(result.scalars().all())


async def get_permission_tree(db: AsyncSession) -> list[Permission]:
    """获取权限树（顶级权限，每个含子权限）。

    Args:
        db: 异步数据库会话。

    Returns:
        顶级权限列表，每个对象已预加载 children 关系。
    """
    result = await db.execute(
        select(Permission)
        .where(Permission.parent_id.is_(None))
        .options(selectinload(Permission.children))
        .order_by(Permission.sort_order, Permission.id)
    )
    return list(result.scalars().all())


async def get_user_permissions(db: AsyncSession, user_id: int) -> list[str]:
    """获取用户的权限编码列表。

    通过 user_roles → role_permissions → permissions 关联查询，
    聚合所有角色的权限 code 并去重。

    Args:
        db: 异步数据库会话。
        user_id: 用户 ID。

    Returns:
        权限编码列表（去重）。
    """
    # 查询用户所有角色 ID
    role_ids_result = await db.execute(
        select(user_roles.c.role_id).where(user_roles.c.user_id == user_id)
    )
    role_ids = list(role_ids_result.scalars().all())

    if not role_ids:
        return []

    # 查询这些角色关联的权限 code
    result = await db.execute(
        select(Permission.code)
        .join(role_permissions, role_permissions.c.permission_id == Permission.id)
        .where(role_permissions.c.role_id.in_(role_ids))
        .distinct()
    )
    return list(result.scalars().all())


async def get_user_role_names(db: AsyncSession, user_id: int) -> list[str]:
    """获取用户的角色名称列表。

    Args:
        db: 异步数据库会话。
        user_id: 用户 ID。

    Returns:
        角色名称列表。
    """
    result = await db.execute(
        select(Role.name)
        .join(user_roles, user_roles.c.role_id == Role.id)
        .where(user_roles.c.user_id == user_id)
    )
    return list(result.scalars().all())


async def user_has_permission(
    db: AsyncSession, user_id: int, code: str
) -> bool:
    """检查用户是否拥有指定权限编码。

    通过 user_roles → role_permissions → permissions 关联查询。

    Args:
        db: 异步数据库会话。
        user_id: 用户 ID。
        code: 权限编码（如 'todo:view_dept'）。

    Returns:
        True 表示用户拥有该权限，False 表示没有。
    """
    result = await db.execute(
        select(Permission.id)
        .join(role_permissions, role_permissions.c.permission_id == Permission.id)
        .join(user_roles, user_roles.c.role_id == role_permissions.c.role_id)
        .where(
            user_roles.c.user_id == user_id,
            Permission.code == code,
        )
        .limit(1)
    )
    return result.scalar_one_or_none() is not None
