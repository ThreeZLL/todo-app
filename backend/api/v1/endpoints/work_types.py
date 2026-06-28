from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database import get_db
from backend.core.deps import get_current_user
from backend.core.permissions import require_permission
from backend.crud import work_type as work_type_crud
from backend.models.user import User
from backend.schemas.work_type import WorkTypeCreate, WorkTypeResponse, WorkTypeUpdate

router = APIRouter(prefix="/api/v1/work-types", tags=["工作类型"])


@router.get("", summary="获取工作类型列表", response_model=list[WorkTypeResponse])
async def list_work_types(
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(get_current_user),
    include_inactive: bool = Query(False, description="是否包含停用项"),
) -> list[WorkTypeResponse]:
    """获取工作类型列表。普通用户默认只看到启用项。"""
    return await work_type_crud.get_work_types(db, include_inactive=include_inactive)


@router.post("", summary="创建工作类型", response_model=WorkTypeResponse, status_code=status.HTTP_201_CREATED)
async def create_work_type(
    data: WorkTypeCreate,
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(require_permission("work_type:manage")),
) -> WorkTypeResponse:
    """创建工作类型。"""
    name = data.name.strip()
    if not name:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="工作类型名称不能为空")
    exists = await work_type_crud.get_work_type_by_name(db, name)
    if exists is not None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="工作类型名称已存在")
    item = await work_type_crud.create_work_type(db, data)
    await db.commit()
    await db.refresh(item)
    return item


@router.put("/{work_type_id}", summary="更新工作类型", response_model=WorkTypeResponse)
async def update_work_type(
    work_type_id: int,
    data: WorkTypeUpdate,
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(require_permission("work_type:manage")),
) -> WorkTypeResponse:
    """更新工作类型。"""
    item = await work_type_crud.get_work_type(db, work_type_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="工作类型不存在")
    if data.name is not None:
        name = data.name.strip()
        if not name:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="工作类型名称不能为空")
        exists = await work_type_crud.get_work_type_by_name(db, name)
        if exists is not None and exists.id != work_type_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="工作类型名称已存在")
    item = await work_type_crud.update_work_type(db, item, data)
    await db.commit()
    await db.refresh(item)
    return item


@router.delete("/{work_type_id}", summary="删除工作类型", status_code=status.HTTP_204_NO_CONTENT)
async def delete_work_type(
    work_type_id: int,
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(require_permission("work_type:manage")),
) -> None:
    """删除未被待办引用的工作类型；已引用时请停用。"""
    item = await work_type_crud.get_work_type(db, work_type_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="工作类型不存在")
    if await work_type_crud.is_work_type_used(db, work_type_id):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="该工作类型已被待办引用，请停用而不是删除")
    await work_type_crud.delete_work_type(db, item)
    await db.commit()