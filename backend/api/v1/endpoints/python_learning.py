"""Python learning game API."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database import get_db
from backend.core.deps import get_current_user
from backend.crud import permission as permission_crud
from backend.crud import python_learning as learning_crud
from backend.models.user import User
from backend.schemas.python_learning import (
    CompleteLevelResponse,
    LearningAttemptPayload,
    LearningAttemptResponse,
    LearningChapter,
    LearningExample,
    LearningLevel,
    LearningProgress,
    LearningQuestion,
    LearningRoadmap,
)
from backend.services.python_learning_course import COURSE_CHAPTERS, FIRST_LEVEL_ID, LEVEL_BY_ID, LEVEL_IDS

router = APIRouter(
    prefix="/api/v1/python-learning",
    tags=["Python 学习"],
    dependencies=[Depends(get_current_user)],
)

DbDep = Annotated[AsyncSession, Depends(get_db)]


async def _ensure_can_view(db: AsyncSession, current_user: User) -> None:
    if current_user.is_admin:
        return
    if not await permission_crud.user_has_permission(db, current_user.id, "python_learning:view"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="您没有访问 Python 学习的权限")


def _normalize_progress(progress) -> None:
    """Drop progress values that belonged to an older static course map."""
    completed = learning_crud.parse_completed_levels(progress.completed_level_ids)
    valid_completed = [level_id for level_id in completed if level_id in LEVEL_BY_ID]
    if valid_completed != completed:
        progress.completed_level_ids = learning_crud.dump_completed_levels(valid_completed)
        progress.completed_count = len(valid_completed)
    if progress.current_level_id not in LEVEL_BY_ID:
        progress.current_level_id = FIRST_LEVEL_ID


def _progress_schema(progress) -> LearningProgress:
    completed = learning_crud.parse_completed_levels(progress.completed_level_ids)
    return LearningProgress(
        current_level_id=progress.current_level_id,
        completed_level_ids=completed,
        completed_count=len(completed),
        total_xp=progress.total_xp,
        streak_days=progress.streak_days,
        last_completed_at=progress.last_completed_at,
    )


def _level_status(level_id: str, completed_ids: set[str], current_level_id: str) -> str:
    if level_id in completed_ids:
        return "completed"
    if level_id == current_level_id:
        return "current"
    index = LEVEL_IDS.index(level_id)
    current_index = LEVEL_IDS.index(current_level_id) if current_level_id in LEVEL_IDS else 0
    return "available" if index <= current_index else "locked"


def _build_roadmap(progress) -> LearningRoadmap:
    completed_ids = set(learning_crud.parse_completed_levels(progress.completed_level_ids))
    chapters: list[LearningChapter] = []
    for chapter in COURSE_CHAPTERS:
        levels: list[LearningLevel] = []
        for order, level in enumerate(chapter["levels"], start=1):
            question = LearningQuestion(**level["question"])
            examples = [LearningExample(**example) for example in level.get("examples", [])]
            levels.append(
                LearningLevel(
                    id=level["id"],
                    chapter_id=chapter["id"],
                    title=level["title"],
                    summary=level["summary"],
                    objectives=level.get("objectives", []),
                    tutorial=level["tutorial"],
                    examples=examples,
                    pitfalls=level.get("pitfalls", []),
                    xp=level["xp"],
                    order=order,
                    status=_level_status(level["id"], completed_ids, progress.current_level_id),
                    question=question,
                )
            )
        chapters.append(
            LearningChapter(
                id=chapter["id"],
                title=chapter["title"],
                week=chapter["week"],
                description=chapter["description"],
                levels=levels,
            )
        )
    return LearningRoadmap(chapters=chapters, progress=_progress_schema(progress))


def _next_level_id(level_id: str) -> str | None:
    index = LEVEL_IDS.index(level_id)
    if index + 1 >= len(LEVEL_IDS):
        return None
    return LEVEL_IDS[index + 1]


@router.get("/roadmap", response_model=LearningRoadmap, summary="获取 Python 学习路线")
async def get_roadmap(
    db: DbDep,
    current_user: User = Depends(get_current_user),
) -> LearningRoadmap:
    """Return original course content with the current user's progress state."""
    await _ensure_can_view(db, current_user)
    progress = await learning_crud.get_or_create_progress(db, current_user.id, FIRST_LEVEL_ID)
    _normalize_progress(progress)
    await db.flush()
    return _build_roadmap(progress)


@router.post("/attempts", response_model=LearningAttemptResponse, status_code=status.HTTP_201_CREATED, summary="记录关卡答题")
async def create_attempt(
    payload: LearningAttemptPayload,
    db: DbDep,
    current_user: User = Depends(get_current_user),
) -> LearningAttemptResponse:
    """Store one browser-judged attempt without executing Python on the server."""
    await _ensure_can_view(db, current_user)
    if payload.level_id not in LEVEL_BY_ID:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="关卡不存在")
    attempt = await learning_crud.create_attempt(db, current_user.id, payload)
    await db.flush()
    await db.refresh(attempt)
    return attempt


@router.post("/levels/{level_id}/complete", response_model=CompleteLevelResponse, summary="完成 Python 学习关卡")
async def complete_level(
    level_id: str,
    db: DbDep,
    current_user: User = Depends(get_current_user),
) -> CompleteLevelResponse:
    """Mark a level complete after a correct browser-judged attempt exists."""
    await _ensure_can_view(db, current_user)
    level = LEVEL_BY_ID.get(level_id)
    if level is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="关卡不存在")
    if not await learning_crud.has_correct_attempt(db, current_user.id, level_id):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请先正确完成本关练习")

    progress = await learning_crud.get_or_create_progress(db, current_user.id, FIRST_LEVEL_ID)
    _normalize_progress(progress)
    next_level_id = _next_level_id(level_id)
    learning_crud.complete_progress_level(progress, level_id, next_level_id, int(level["xp"]), datetime.utcnow())
    await db.flush()
    return CompleteLevelResponse(progress=_progress_schema(progress), next_level_id=next_level_id)
