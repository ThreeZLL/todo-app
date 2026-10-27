"""备忘录数据访问逻辑。"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.memo import Memo
from backend.schemas.memo import MemoCreate, MemoUpdate


async def list_memos(db: AsyncSession, user_id: int) -> list[Memo]:
    result = await db.execute(
        select(Memo)
        .where(Memo.user_id == user_id)
        .order_by(Memo.is_completed.asc(), Memo.is_pinned.desc(), Memo.updated_at.desc(), Memo.id.desc())
    )
    return list(result.scalars().all())


async def get_memo(db: AsyncSession, memo_id: int, user_id: int) -> Memo | None:
    result = await db.execute(select(Memo).where(Memo.id == memo_id, Memo.user_id == user_id))
    return result.scalar_one_or_none()


async def create_memo(db: AsyncSession, user_id: int, data: MemoCreate) -> Memo:
    memo = Memo(user_id=user_id, content=data.content, is_pinned=data.is_pinned)
    db.add(memo)
    await db.flush()
    return memo


async def update_memo(db: AsyncSession, memo: Memo, data: MemoUpdate) -> Memo:
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(memo, field, value)
    await db.flush()
    return memo


async def delete_memo(db: AsyncSession, memo: Memo) -> None:
    await db.delete(memo)
    await db.flush()
