"""角色 CRUD 操作层。"""

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.role import Role, role_permissions, user_roles


async def get_all_roles(db: AsyncSession) -> list[Role]:
    """获取所有角色。

    Args:
        db: 异步数据库会话。

    Returns:
        角色列表。
    """
    result = await db.execute(
        select(Role).order_by(Role.sort_order, Role.id)
    )
    return list(result.scalars().all())


async def get_role_by_id(db: AsyncSession, role_id: int) -> Role | None:
    """根据 ID 查询角色。

    Args:
        db: 异步数据库会话。
        role_id: 角色 ID。

    Returns:
        角色对象，不存在则返回 None。
    """
    result = await db.execute(select(Role).where(Role.id == role_id))
    return result.scalar_one_or_none()


async def get_role_by_code(db: AsyncSession, code: str) -> Role | None:
    """根据编码查询角色。

    Args:
        db: 异步数据库会话。
        code: 角色编码。

    Returns:
        角色对象，不存在则返回 None。
    """
    result = await db.execute(select(Role).where(Role.code == code))
    return result.scalar_one_or_none()


async def create_role(db: AsyncSession, role: Role) -> Role:
    """创建角色。

    Args:
        db: 异步数据库会话。
        role: 角色对象。

    Returns:
        创建后的角色对象。
    """
    db.add(role)
    await db.flush()
    await db.refresh(role)
    return role


async def update_role(db: AsyncSession, role: Role) -> Role:
    """更新角色。

    Args:
        db: 异步数据库会话。
        role: 已修改的角色对象。

    Returns:
        更新后的角色对象。
    """
    db.add(role)
    await db.flush()
    await db.refresh(role)
    return role


async def delete_role(db: AsyncSession, role_id: int) -> bool:
    """删除角色。

    删除前检查是否有关联用户。

    Args:
        db: 异步数据库会话。
        role_id: 角色 ID。

    Returns:
        是否删除成功。

    Raises:
        ValueError: 有关联用户时拒绝删除。
    """
    # 检查关联用户
    user_count_result = await db.execute(
        select(func.count()).where(user_roles.c.role_id == role_id)
    )
    if user_count_result.scalar() > 0:
        raise ValueError("该角色已分配给用户，无法删除")

    await db.execute(delete(Role).where(Role.id == role_id))
    await db.flush()
    return True


async def get_role_permission_ids(db: AsyncSession, role_id: int) -> list[int]:
    """获取角色已分配的权限 ID 列表。

    Args:
        db: 异步数据库会话。
        role_id: 角色 ID。

    Returns:
        权限 ID 列表。
    """
    result = await db.execute(
        select(role_permissions.c.permission_id).where(role_permissions.c.role_id == role_id)
    )
    return list(result.scalars().all())


async def assign_role_permissions(db: AsyncSession, role_id: int, permission_ids: list[int]) -> None:
    """全量覆盖角色的权限分配。

    Args:
        db: 异步数据库会话。
        role_id: 角色 ID。
        permission_ids: 权限 ID 列表（全量覆盖）。
    """
    # 先删除旧关联
    await db.execute(
        delete(role_permissions).where(role_permissions.c.role_id == role_id)
    )
    # 再批量插入新关联
    if permission_ids:
        await db.execute(
            role_permissions.insert(),
            [{"role_id": role_id, "permission_id": pid} for pid in permission_ids],
        )
    await db.flush()


async def get_role_user_count(db: AsyncSession, role_id: int) -> int:
    """获取角色关联的用户数。

    Args:
        db: 异步数据库会话。
        role_id: 角色 ID。

    Returns:
        关联用户数。
    """
    result = await db.execute(
        select(func.count()).where(user_roles.c.role_id == role_id)
    )
    return result.scalar() or 0
