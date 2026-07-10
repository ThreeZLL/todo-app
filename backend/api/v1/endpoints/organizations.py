"""机构管理 API 路由。"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database import get_db
from backend.core.deps import get_current_user
from backend.core.permissions import require_permission
from backend.crud import organization as org_crud
from backend.models.organization import Organization
from backend.models.user import User
from backend.schemas.organization import (
    DepartmentBrief,
    OrganizationCreate,
    OrganizationTreeItem,
    OrganizationUpdate,
)

router = APIRouter(prefix="/api/v1/organizations", tags=["机构管理"])


@router.get("/", summary="获取机构树", response_model=list[OrganizationTreeItem])
async def get_organization_tree(
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(require_permission("org:manage")),
) -> list[OrganizationTreeItem]:
    """获取机构树（公司列表，每个公司下挂部门）。"""
    companies = await org_crud.get_organization_tree(db)
    result = []
    for company in companies:
        item = OrganizationTreeItem(
            id=company.id,
            name=company.name,
            type=company.type,
            parent_id=company.parent_id,
            sort_order=company.sort_order,
            is_active=company.is_active,
            children=[
                DepartmentBrief(
                    id=dept.id,
                    name=dept.name,
                    sort_order=dept.sort_order,
                    is_active=dept.is_active,
                )
                for dept in sorted(company.children, key=lambda d: (d.sort_order, d.id))
            ],
        )
        result.append(item)
    return result


@router.get("/all", summary="获取所有机构（扁平列表）", response_model=list[OrganizationTreeItem])
async def get_all_organizations(
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(require_permission("org:manage")),
) -> list[OrganizationTreeItem]:
    """获取所有机构（扁平列表，用于下拉选择）。"""
    orgs = await org_crud.get_all_organizations(db)
    return [
        OrganizationTreeItem(
            id=o.id,
            name=o.name,
            type=o.type,
            parent_id=o.parent_id,
            sort_order=o.sort_order,
            is_active=o.is_active,
        )
        for o in orgs
    ]


@router.post("/", summary="创建机构", response_model=OrganizationTreeItem, status_code=201)
async def create_organization(
    data: OrganizationCreate,
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(require_permission("org:manage")),
) -> OrganizationTreeItem:
    """创建机构（公司或部门）。"""
    # 如果是部门，校验上级公司是否存在
    if data.type == "department":
        parent = await org_crud.get_organization_by_id(db, data.parent_id)
        if parent is None or parent.type != "company":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="上级公司不存在",
            )

    org = Organization(
        name=data.name,
        type=data.type,
        parent_id=data.parent_id,
        sort_order=data.sort_order,
    )
    org = await org_crud.create_organization(db, org)
    return OrganizationTreeItem(
        id=org.id,
        name=org.name,
        type=org.type,
        parent_id=org.parent_id,
        sort_order=org.sort_order,
        is_active=org.is_active,
    )


@router.put("/{org_id}", summary="更新机构", response_model=OrganizationTreeItem)
async def update_organization(
    org_id: int,
    data: OrganizationUpdate,
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(require_permission("org:manage")),
) -> OrganizationTreeItem:
    """更新机构信息。"""
    org = await org_crud.get_organization_by_id(db, org_id)
    if org is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="机构不存在")

    if data.name is not None:
        org.name = data.name
    if data.sort_order is not None:
        org.sort_order = data.sort_order
    if data.is_active is not None:
        org.is_active = data.is_active

    org = await org_crud.update_organization(db, org)
    return OrganizationTreeItem(
        id=org.id,
        name=org.name,
        type=org.type,
        parent_id=org.parent_id,
        sort_order=org.sort_order,
        is_active=org.is_active,
    )


@router.delete("/{org_id}", summary="删除机构", status_code=204)
async def delete_organization(
    org_id: int,
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(require_permission("org:manage")),
) -> None:
    """删除机构（有子部门或关联用户时拒绝删除）。"""
    try:
        await org_crud.delete_organization(db, org_id)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        ) from e

