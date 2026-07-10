"""权限管理 API 路由。"""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database import get_db
from backend.core.permissions import require_permission
from backend.crud import permission as permission_crud
from backend.models.user import User
from backend.schemas.permission import PermissionTreeNode

router = APIRouter(prefix="/api/v1/permissions", tags=["权限管理"])


@router.get("/tree", summary="获取权限树", response_model=list[PermissionTreeNode])
async def get_permission_tree(
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(require_permission("role:assign_permission")),
) -> list[PermissionTreeNode]:
    """获取权限树（按菜单分组，每个菜单含子按钮权限）。"""
    top_permissions = await permission_crud.get_permission_tree(db)
    result = []
    for perm in top_permissions:
        node = PermissionTreeNode(
            id=perm.id,
            name=perm.name,
            code=perm.code,
            type=perm.type,
            parent_id=perm.parent_id,
            sort_order=perm.sort_order,
            children=[
                PermissionTreeNode(
                    id=child.id,
                    name=child.name,
                    code=child.code,
                    type=child.type,
                    parent_id=child.parent_id,
                    sort_order=child.sort_order,
                )
                for child in sorted(perm.children, key=lambda c: (c.sort_order, c.id))
            ],
        )
        result.append(node)
    return result


@router.get("/all", summary="获取所有权限（扁平列表）", response_model=list[PermissionTreeNode])
async def get_all_permissions(
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(require_permission("role:assign_permission")),
) -> list[PermissionTreeNode]:
    """获取所有权限（扁平列表）。"""
    permissions = await permission_crud.get_all_permissions(db)
    return [
        PermissionTreeNode(
            id=p.id,
            name=p.name,
            code=p.code,
            type=p.type,
            parent_id=p.parent_id,
            sort_order=p.sort_order,
        )
        for p in permissions
    ]
