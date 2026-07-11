"""用户管理 API 路由。"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database import get_db
from backend.core.deps import get_current_user
from backend.core.permissions import require_permission
from backend.core.security import hash_password
from backend.crud import user_manage as user_crud
from backend.crud import organization as org_crud
from backend.models.organization import Organization
from backend.models.user import User
from backend.schemas.user_manage import (
    PaginatedUsersResponse,
    ResetPasswordRequest,
    RoleBrief,
    UserRoleAssign,
    UserManageCreate,
    UserManageResponse,
    UserManageUpdate,
    UserStatusUpdate,
)
import math

router = APIRouter(prefix="/api/v1/users", tags=["用户管理"])


def _build_user_response(user: User) -> UserManageResponse:
    """构建用户管理响应对象。"""
    # 拼接机构名称：部门显示为 "公司 / 部门"
    org_name = None
    if user.org:
        if user.org.type == "department" and user.org.parent:
            org_name = f"{user.org.parent.name} / {user.org.name}"
        else:
            org_name = user.org.name
    return UserManageResponse(
        id=user.id,
        username=user.username,
        real_name=user.real_name,
        phone=user.phone,
        org_id=user.org_id,
        org_name=org_name,
        is_active=user.is_active,
        is_admin=user.is_admin,
        roles=[
            RoleBrief(id=r.id, name=r.name, code=r.code) for r in user.roles
        ],
        created_at=user.created_at,
    )


@router.get("/", summary="获取用户列表（分页）", response_model=PaginatedUsersResponse)
async def get_users(
    page: int = Query(1, ge=1, description="页码"),
    size: int = Query(20, ge=1, le=100, description="每页条数"),
    keyword: str | None = Query(None, description="搜索关键词"),
    org_id: int | None = Query(None, description="机构筛选"),
    is_active: bool | None = Query(None, description="状态筛选"),
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(require_permission("user:manage")),
) -> PaginatedUsersResponse:
    """分页查询用户列表。"""
    users, total = await user_crud.get_users_paginated(
        db, page=page, size=size, keyword=keyword, org_id=org_id, is_active=is_active
    )
    pages = math.ceil(total / size) if total > 0 else 0
    return PaginatedUsersResponse(
        items=[_build_user_response(u) for u in users],
        total=total,
        page=page,
        size=size,
        pages=pages,
    )


@router.post("/", summary="创建用户", response_model=UserManageResponse, status_code=201)
async def create_user(
    data: UserManageCreate,
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(require_permission("user:create")),
) -> UserManageResponse:
    """创建新用户。"""
    # 检查用户名唯一性
    existing = await user_crud.get_user_by_username(db, data.username)
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="用户名已存在",
        )

    # 校验机构是否存在
    if data.org_id is not None:
        org = await org_crud.get_organization_by_id(db, data.org_id)
        if org is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="所属机构不存在",
            )

    user = await user_crud.create_user(
        db,
        username=data.username,
        password_hash=hash_password(data.password),
        real_name=data.real_name,
        phone=data.phone,
        org_id=data.org_id,
        role_ids=data.role_ids,
    )

    # 重新查询以加载关系
    user = await user_crud.get_user_by_id_with_relations(db, user.id)
    return _build_user_response(user)


@router.put("/{user_id}", summary="更新用户信息", response_model=UserManageResponse)
async def update_user(
    user_id: int,
    data: UserManageUpdate,
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(require_permission("user:manage")),
) -> UserManageResponse:
    """更新用户信息（姓名、手机、机构）。"""
    user = await user_crud.get_user_by_id_with_relations(db, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="用户不存在")

    # 校验用户名是否重复
    new_username = data.username.strip() if data.username is not None else None
    if new_username and new_username != user.username:
        existing = await user_crud.get_user_by_username(db, new_username)
        if existing is not None and existing.id != user_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="用户名已存在",
            )

    # 校验机构是否存在
    if data.org_id is not None:
        org = await org_crud.get_organization_by_id(db, data.org_id)
        if org is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="所属机构不存在",
            )

    user = await user_crud.update_user_info(
        db,
        user,
        username=new_username,
        real_name=data.real_name,
        phone=data.phone,
        org_id=data.org_id,
    )
    # 重新加载关系
    user = await user_crud.get_user_by_id_with_relations(db, user_id)
    return _build_user_response(user)


@router.put("/{user_id}/status", summary="启用/封存用户", response_model=UserManageResponse)
async def update_user_status(
    user_id: int,
    data: UserStatusUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("user:manage")),
) -> UserManageResponse:
    """更新用户账号状态（启用/封存）。"""
    user = await user_crud.get_user_by_id_with_relations(db, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="用户不存在")

    # 不允许封存自己
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="不能修改自己的账号状态",
        )

    # 不允许禁用管理员
    if user.is_admin and not data.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="不允许禁用管理员账号",
        )

    user = await user_crud.update_user_status(db, user, data.is_active)
    if not data.is_active:
        await revoke_user_sessions(db, user.id)
        await db.commit()
    return _build_user_response(user)


@router.put("/{user_id}/reset-password", summary="重置密码", response_model=dict)
async def reset_password(
    user_id: int,
    data: ResetPasswordRequest,
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(require_permission("user:reset_password")),
) -> dict:
    """管理员重置用户密码。"""
    user = await user_crud.get_user_by_id_with_relations(db, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="用户不存在")

    await user_crud.update_user_password(db, user, hash_password(data.new_password))
    await revoke_user_sessions(db, user.id)
    await db.commit()
    return {"success": True, "message": "密码重置成功"}


@router.put("/{user_id}/roles", summary="分配用户角色", response_model=UserManageResponse)
async def assign_user_roles(
    user_id: int,
    data: UserRoleAssign,
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(require_permission("user:assign_role")),
) -> UserManageResponse:
    """全量覆盖用户的角色分配。

    admin 用户为系统内置管理员，默认拥有管理员角色，不允许重新分配。
    """
    user = await user_crud.get_user_by_id_with_relations(db, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="用户不存在")

    if user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="管理员用户默认拥有管理员角色，不允许重新分配",
        )

    await user_crud.assign_user_roles(db, user_id, data.role_ids)
    # 重新加载关系
    user = await user_crud.get_user_by_id_with_relations(db, user_id)
    return _build_user_response(user)


@router.delete("/{user_id}", summary="删除用户", status_code=204)
async def delete_user(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("user:manage")),
) -> None:
    """删除用户。"""
    # 不允许删除自己
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="不能删除自己的账号",
        )

    user = await user_crud.get_user_by_id_with_relations(db, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="用户不存在")

    await revoke_user_sessions(db, user_id)
    await user_crud.delete_user(db, user_id)
