"""AI 周报总结 CRUD 操作层。"""

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.ai_weekly_summary import AIWeeklySummary


async def create_summary(
    db: AsyncSession,
    user_id: int,
    week_start: str,
    week_end: str,
    title: str,
    summary: str,
) -> AIWeeklySummary:
    """保存 AI 周报总结（每次生成都新增一条记录）。

    Args:
        db: 异步数据库会话。
        user_id: 用户 ID。
        week_start: 周报起始日期。
        week_end: 周报结束日期。
        title: 周报标题。
        summary: AI 生成的总结内容。

    Returns:
        创建后的 AI 周报总结对象。
    """
    record = AIWeeklySummary(
        user_id=user_id,
        week_start=week_start,
        week_end=week_end,
        title=title,
        summary=summary,
    )
    db.add(record)
    await db.flush()
    await db.refresh(record)
    return record


async def get_summaries_by_user(
    db: AsyncSession,
    user_id: int,
    page: int = 1,
    size: int = 20,
) -> tuple[list[AIWeeklySummary], int]:
    """分页查询用户的 AI 周报总结列表。

    Args:
        db: 异步数据库会话。
        user_id: 用户 ID。
        page: 页码（从 1 开始）。
        size: 每页条数。

    Returns:
        (总结列表, 总数) 元组。
    """
    # 查询总数
    count_result = await db.execute(
        select(func.count()).select_from(AIWeeklySummary).where(
            AIWeeklySummary.user_id == user_id
        )
    )
    total = count_result.scalar() or 0

    # 查询分页数据（按创建时间降序）
    result = await db.execute(
        select(AIWeeklySummary)
        .where(AIWeeklySummary.user_id == user_id)
        .order_by(AIWeeklySummary.created_at.desc())
        .offset((page - 1) * size)
        .limit(size)
    )
    summaries = list(result.scalars().all())
    return summaries, total


async def get_summary_by_id(
    db: AsyncSession,
    summary_id: int,
    user_id: int,
) -> AIWeeklySummary | None:
    """根据 ID 查询单条 AI 周报总结（限当前用户）。

    Args:
        db: 异步数据库会话。
        summary_id: 总结记录 ID。
        user_id: 用户 ID（用于权限校验）。

    Returns:
        AI 周报总结对象，不存在则返回 None。
    """
    result = await db.execute(
        select(AIWeeklySummary).where(
            AIWeeklySummary.id == summary_id,
            AIWeeklySummary.user_id == user_id,
        )
    )
    return result.scalar_one_or_none()


async def delete_summary(db: AsyncSession, summary_id: int, user_id: int) -> bool:
    """删除 AI 周报总结（限当前用户）。

    Args:
        db: 异步数据库会话。
        summary_id: 总结记录 ID。
        user_id: 用户 ID（用于权限校验）。

    Returns:
        是否删除成功。
    """
    result = await db.execute(
        delete(AIWeeklySummary).where(
            AIWeeklySummary.id == summary_id,
            AIWeeklySummary.user_id == user_id,
        )
    )
    return result.rowcount > 0
