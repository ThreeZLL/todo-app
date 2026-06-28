"""机构 CRUD 操作层。"""

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.models.organization import Organization
from backend.models.user import User


async def get_organization_tree(db: AsyncSession) -> list[Organization]:
    """获取机构树（公司列表，每个公司含子部门）。

    Args:
        db: 异步数据库会话。

    Returns:
        公司列表，每个公司对象已预加载 children 关系。
    """
    result = await db.execute(
        select(Organization)
        .where(Organization.type == "company")
        .options(selectinload(Organization.children))
        .order_by(Organization.sort_order, Organization.id)
    )
    return list(result.scalars().all())


async def get_all_organizations(db: AsyncSession) -> list[Organization]:
    """获取所有机构（扁平列表）。

    Args:
        db: 异步数据库会话。

    Returns:
        所有机构列表。
    """
    result = await db.execute(
        select(Organization).order_by(Organization.type, Organization.sort_order, Organization.id)
    )
    return list(result.scalars().all())


async def get_organization_by_id(db: AsyncSession, org_id: int) -> Organization | None:
    """根据 ID 查询机构。

    Args:
        db: 异步数据库会话。
        org_id: 机构 ID。

    Returns:
        机构对象，不存在则返回 None。
    """
    result = await db.execute(select(Organization).where(Organization.id == org_id))
    return result.scalar_one_or_none()


async def create_organization(db: AsyncSession, org: Organization) -> Organization:
    """创建机构。

    Args:
        db: 异步数据库会话。
        org: 机构对象。

    Returns:
        创建后的机构对象。
    """
    db.add(org)
    await db.flush()
    await db.refresh(org)
    return org


async def update_organization(db: AsyncSession, org: Organization) -> Organization:
    """更新机构。

    Args:
        db: 异步数据库会话。
        org: 已修改的机构对象。

    Returns:
        更新后的机构对象。
    """
    db.add(org)
    await db.flush()
    await db.refresh(org)
    return org


async def delete_organization(db: AsyncSession, org_id: int) -> bool:
    """删除机构。

    删除前检查：
    - 如果是公司，检查是否有子部门
    - 检查是否有关联用户

    Args:
        db: 异步数据库会话。
        org_id: 机构 ID。

    Returns:
        是否删除成功。

    Raises:
        ValueError: 有子部门或关联用户时拒绝删除。
    """
    org = await get_organization_by_id(db, org_id)
    if org is None:
        raise ValueError("机构不存在")

    # 检查子部门
    if org.type == "company":
        children_result = await db.execute(
            select(func.count()).where(Organization.parent_id == org_id)
        )
        if children_result.scalar() > 0:
            raise ValueError("该机构下还有部门，无法删除")

    # 检查关联用户
    user_count_result = await db.execute(
        select(func.count()).where(User.org_id == org_id)
    )
    if user_count_result.scalar() > 0:
        raise ValueError("该机构下还有用户，无法删除")

    await db.execute(delete(Organization).where(Organization.id == org_id))
    await db.flush()
    return True


async def get_companies(db: AsyncSession) -> list[Organization]:
    """获取所有公司（用于下拉选择）。

    Args:
        db: 异步数据库会话。

    Returns:
        公司列表。
    """
    result = await db.execute(
        select(Organization)
        .where(Organization.type == "company", Organization.is_active == True)  # noqa: E712
        .order_by(Organization.sort_order, Organization.id)
    )
    return list(result.scalars().all())


async def get_departments_by_company(db: AsyncSession, company_id: int) -> list[Organization]:
    """获取指定公司下的所有部门。

    Args:
        db: 异步数据库会话。
        company_id: 公司 ID。

    Returns:
        部门列表。
    """
    result = await db.execute(
        select(Organization)
        .where(Organization.parent_id == company_id, Organization.type == "department")
        .order_by(Organization.sort_order, Organization.id)
    )
    return list(result.scalars().all())
