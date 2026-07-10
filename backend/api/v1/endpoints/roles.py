"""角色管理 API 路由。"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database import get_db
from backend.core.deps import get_current_user
from backend.core.permissions import require_permission
from backend.crud import role as role_crud
from backend.models.role import Role
from backend.models.user import User
from backend.schemas.role import (
    RoleCreate,
    RolePermissionAssign,
    RoleResponse,
    RoleUpdate,
)

router = APIRouter(prefix="/api/v1/roles", tags=["角色管理"])


@router.get("/", summary="获取角色列表", response_model=list[RoleResponse])
async def get_roles(
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(require_permission("role:manage")),
) -> list[RoleResponse]:
    """获取所有角色列表。"""
    roles = await role_crud.get_all_roles(db)
    result = []
    for role in roles:
        user_count = await role_crud.get_role_user_count(db, role.id)
        result.append(
            RoleResponse(
                id=role.id,
                name=role.name,
                code=role.code,
                description=role.description,
                is_active=role.is_active,
                sort_order=role.sort_order,
                created_at=role.created_at,
                user_count=user_count,
            )
        )
    return result


@router.post("/", summary="创建角色", response_model=RoleResponse, status_code=201)
async def create_role(
    data: RoleCreate,
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(require_permission("role:manage")),
) -> RoleResponse:
    """创建新角色。"""
    # 检查编码唯一性
    existing = await role_crud.get_role_by_code(db, data.code)
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="角色编码已存在",
        )

    role = Role(
        name=data.name,
        code=data.code,
        description=data.description,
        sort_order=data.sort_order,
    )
    role = await role_crud.create_role(db, role)
    return RoleResponse(
        id=role.id,
        name=role.name,
        code=role.code,
        description=role.description,
        is_active=role.is_active,
        sort_order=role.sort_order,
        created_at=role.created_at,
        user_count=0,
    )


@router.put("/{role_id}", summary="更新角色", response_model=RoleResponse)
async def update_role(
    role_id: int,
    data: RoleUpdate,
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(require_permission("role:manage")),
) -> RoleResponse:
    """更新角色信息。

    admin 角色为系统内置超管角色，不允许编辑和禁用。
    """
    role = await role_crud.get_role_by_id(db, role_id)
    if role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="角色不存在")

    # admin 角色不允许编辑
    if role.code == "admin":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="管理员角色为系统内置角色，不允许编辑或禁用",
        )

    if data.name is not None:
        role.name = data.name
    if data.description is not None:
        role.description = data.description
    if data.is_active is not None:
        role.is_active = data.is_active
    if data.sort_order is not None:
        role.sort_order = data.sort_order

    role = await role_crud.update_role(db, role)
    user_count = await role_crud.get_role_user_count(db, role.id)
    return RoleResponse(
        id=role.id,
        name=role.name,
        code=role.code,
        description=role.description,
        is_active=role.is_active,
        sort_order=role.sort_order,
        created_at=role.created_at,
        user_count=user_count,
    )


@router.delete("/{role_id}", summary="删除角色", status_code=204)
async def delete_role(
    role_id: int,
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(require_permission("role:manage")),
) -> None:
    """删除角色（有关联用户时拒绝删除）。

    admin 角色为系统内置超管角色，不允许删除。
    """
    role = await role_crud.get_role_by_id(db, role_id)
    if role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="角色不存在")

    if role.code == "admin":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="管理员角色为系统内置角色，不允许删除",
        )

    try:
        await role_crud.delete_role(db, role_id)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        ) from e


@router.get("/{role_id}/permissions", summary="获取角色权限", response_model=list[int])
async def get_role_permissions(
    role_id: int,
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(require_permission("role:manage")),
) -> list[int]:
    """获取角色已分配的权限 ID 列表。"""
    role = await role_crud.get_role_by_id(db, role_id)
    if role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="角色不存在")
    return await role_crud.get_role_permission_ids(db, role_id)


@router.put("/{role_id}/permissions", summary="分配角色权限", status_code=200)
async def assign_role_permissions(
    role_id: int,
    data: RolePermissionAssign,
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(require_permission("role:assign_permission")),
) -> dict:
    """全量覆盖角色的权限分配。"""
    role = await role_crud.get_role_by_id(db, role_id)
    if role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="角色不存在")

    await role_crud.assign_role_permissions(db, role_id, data.permission_ids)
    return {"success": True, "message": "权限分配成功"}
