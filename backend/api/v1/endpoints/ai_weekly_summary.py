"""AI 周报总结 API 路由。"""

import math

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database import get_db
from backend.core.deps import get_current_user
from backend.crud import ai_weekly_summary as summary_crud
from backend.models.user import User
from backend.schemas.ai_weekly_summary import (
    AIWeeklySummaryBrief,
    AIWeeklySummaryResponse,
    AIWeeklySummarySave,
)

router = APIRouter(
    prefix="/api/v1/ai-summaries",
    tags=["AI周报"],
    dependencies=[Depends(get_current_user)],
)


@router.post("", response_model=AIWeeklySummaryResponse, summary="保存 AI 周报总结")
async def save_summary(
    body: AIWeeklySummarySave,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AIWeeklySummaryResponse:
    """保存用户通过 AI 生成的周报总结。

    每次生成都新增一条记录，可在历史中查看每次生成的内容。
    """
    record = await summary_crud.create_summary(
        db,
        user_id=current_user.id,
        week_start=body.week_start,
        week_end=body.week_end,
        title=body.title,
        summary=body.summary,
    )
    return AIWeeklySummaryResponse.model_validate(record)


@router.get("", summary="查询 AI 周报总结列表", description="分页查询当前用户的 AI 周报总结列表")
async def list_summaries(
    page: int = Query(1, ge=1, description="页码"),
    size: int = Query(20, ge=1, le=100, description="每页条数"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """分页查询当前用户的 AI 周报总结列表。"""
    summaries, total = await summary_crud.get_summaries_by_user(
        db, current_user.id, page, size
    )
    return {
        "items": [AIWeeklySummaryBrief.model_validate(s).model_dump() for s in summaries],
        "total": total,
        "page": page,
        "size": size,
        "pages": math.ceil(total / size) if size > 0 else 0,
    }


@router.get("/{summary_id}", response_model=AIWeeklySummaryResponse, summary="查看 AI 周报总结详情")
async def get_summary(
    summary_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AIWeeklySummaryResponse:
    """查看单条 AI 周报总结的完整内容。"""
    record = await summary_crud.get_summary_by_id(db, summary_id, current_user.id)
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="周报总结不存在")
    return AIWeeklySummaryResponse.model_validate(record)


@router.delete("/{summary_id}", summary="删除 AI 周报总结")
async def delete_summary(
    summary_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """删除指定的 AI 周报总结。"""
    deleted = await summary_crud.delete_summary(db, summary_id, current_user.id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="周报总结不存在")
    return {"success": True, "message": "删除成功"}
