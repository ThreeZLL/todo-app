from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database import get_db
from backend.core.deps import get_current_user
from backend.crud import quick_link as quick_link_crud
from backend.models.user import User
from backend.schemas.quick_link import QuickLinkCreate, QuickLinkResponse, QuickLinkUpdate

router = APIRouter(prefix="/api/v1/quick-links", tags=["快捷入口"])


def _ensure_admin(current_user: User) -> None:
    if not current_user.is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="仅管理员可维护快捷入口")


@router.get("", summary="获取快捷入口", response_model=list[QuickLinkResponse])
async def list_quick_links(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    include_inactive: bool = Query(False, description="是否包含停用项"),
) -> list[QuickLinkResponse]:
    """获取全局快捷入口；管理员可查看停用项。"""
    return await quick_link_crud.get_quick_links(
        db,
        include_inactive=include_inactive and current_user.is_admin,
    )


@router.post("", summary="新增快捷入口", response_model=QuickLinkResponse, status_code=status.HTTP_201_CREATED)
async def create_quick_link(
    data: QuickLinkCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> QuickLinkResponse:
    """管理员创建全局快捷入口。"""
    _ensure_admin(current_user)
    link = await quick_link_crud.create_quick_link(db, data, current_user.id)
    await db.commit()
    await db.refresh(link)
    return link


@router.put("/{link_id}", summary="更新快捷入口", response_model=QuickLinkResponse)
async def update_quick_link(
    link_id: int,
    data: QuickLinkUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> QuickLinkResponse:
    """管理员更新全局快捷入口。"""
    _ensure_admin(current_user)
    link = await quick_link_crud.get_quick_link(db, link_id)
    if link is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="快捷入口不存在")
    link = await quick_link_crud.update_quick_link(db, link, data)
    await db.commit()
    await db.refresh(link)
    return link


@router.delete("/{link_id}", summary="删除快捷入口", status_code=status.HTTP_204_NO_CONTENT)
async def delete_quick_link(
    link_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    """管理员删除全局快捷入口。"""
    _ensure_admin(current_user)
    link = await quick_link_crud.get_quick_link(db, link_id)
    if link is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="快捷入口不存在")
    await quick_link_crud.delete_quick_link(db, link)
    await db.commit()