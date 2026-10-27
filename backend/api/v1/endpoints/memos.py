"""个人备忘录 API。"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database import get_db
from backend.core.deps import get_current_user
from backend.core.permissions import require_permission
from backend.crud import memo as memo_crud
from backend.models.memo import Memo
from backend.models.user import User
from backend.schemas.memo import MemoCreate, MemoResponse, MemoUpdate

router = APIRouter(prefix="/api/v1/memos", tags=["备忘录"], dependencies=[Depends(get_current_user)])
DbDep = Annotated[AsyncSession, Depends(get_db)]


async def _owned_memo_or_404(db: AsyncSession, memo_id: int, user_id: int) -> Memo:
    memo = await memo_crud.get_memo(db, memo_id, user_id)
    if memo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="备忘录不存在")
    return memo


@router.get("", response_model=list[MemoResponse], summary="查询个人备忘录")
async def list_user_memos(db: DbDep, current_user: User = Depends(require_permission("memo:view"))) -> list[Memo]:
    return await memo_crud.list_memos(db, current_user.id)


@router.post("", response_model=MemoResponse, status_code=status.HTTP_201_CREATED, summary="新增个人备忘录")
async def create_user_memo(data: MemoCreate, db: DbDep, current_user: User = Depends(require_permission("memo:manage"))) -> Memo:
    memo = await memo_crud.create_memo(db, current_user.id, data)
    await db.commit()
    await db.refresh(memo)
    return memo


@router.patch("/{memo_id}", response_model=MemoResponse, summary="修改个人备忘录")
async def update_user_memo(memo_id: int, data: MemoUpdate, db: DbDep, current_user: User = Depends(require_permission("memo:manage"))) -> Memo:
    memo = await _owned_memo_or_404(db, memo_id, current_user.id)
    memo = await memo_crud.update_memo(db, memo, data)
    await db.commit()
    await db.refresh(memo)
    return memo


@router.delete("/{memo_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除个人备忘录")
async def delete_user_memo(memo_id: int, db: DbDep, current_user: User = Depends(require_permission("memo:manage"))) -> None:
    memo = await _owned_memo_or_404(db, memo_id, current_user.id)
    await memo_crud.delete_memo(db, memo)
    await db.commit()
