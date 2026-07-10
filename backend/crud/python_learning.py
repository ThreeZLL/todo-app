"""Data access helpers for Python learning progress."""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.python_learning import PythonLearningAttempt, PythonLearningProgress
from backend.schemas.python_learning import LearningAttemptPayload


def parse_completed_levels(raw_value: str | None) -> list[str]:
    """Convert the stored comma-separated level list to stable IDs."""
    if not raw_value:
        return []
    return [item for item in raw_value.split(",") if item]


def dump_completed_levels(level_ids: list[str]) -> str:
    """Store completed levels in completion order without duplicates."""
    unique_ids = list(dict.fromkeys(level_ids))
    return ",".join(unique_ids)


async def get_or_create_progress(db: AsyncSession, user_id: int, first_level_id: str) -> PythonLearningProgress:
    """Return a user's progress row, creating it on first use."""
    result = await db.execute(select(PythonLearningProgress).where(PythonLearningProgress.user_id == user_id))
    progress = result.scalar_one_or_none()
    if progress is not None:
        return progress

    progress = PythonLearningProgress(user_id=user_id, current_level_id=first_level_id)
    db.add(progress)
    await db.flush()
    return progress


async def create_attempt(
    db: AsyncSession,
    user_id: int,
    payload: LearningAttemptPayload,
) -> PythonLearningAttempt:
    """Persist one browser-judged attempt."""
    attempt = PythonLearningAttempt(
        user_id=user_id,
        level_id=payload.level_id,
        submitted_answer=payload.submitted_answer,
        is_correct=payload.is_correct,
        score=payload.score,
        duration_seconds=payload.duration_seconds,
    )
    db.add(attempt)
    await db.flush()
    return attempt


async def has_correct_attempt(db: AsyncSession, user_id: int, level_id: str) -> bool:
    """Check whether the user has passed the level in the browser judge."""
    result = await db.execute(
        select(PythonLearningAttempt.id)
        .where(
            PythonLearningAttempt.user_id == user_id,
            PythonLearningAttempt.level_id == level_id,
            PythonLearningAttempt.is_correct == True,  # noqa: E712
        )
        .order_by(desc(PythonLearningAttempt.created_at))
        .limit(1)
    )
    return result.scalar_one_or_none() is not None


def complete_progress_level(
    progress: PythonLearningProgress,
    level_id: str,
    next_level_id: str | None,
    xp: int,
    now: datetime,
) -> PythonLearningProgress:
    """Mark a level complete and unlock the next level."""
    completed = parse_completed_levels(progress.completed_level_ids)
    if level_id not in completed:
        completed.append(level_id)
        progress.completed_level_ids = dump_completed_levels(completed)
        progress.completed_count = len(completed)
        progress.total_xp += xp

        if progress.last_completed_at is None:
            progress.streak_days = 1
        else:
            previous_day = progress.last_completed_at.date()
            today = now.date()
            if previous_day == today:
                progress.streak_days = max(progress.streak_days, 1)
            elif previous_day == today - timedelta(days=1):
                progress.streak_days += 1
            else:
                progress.streak_days = 1
        progress.last_completed_at = now

    if next_level_id is not None:
        progress.current_level_id = next_level_id
    else:
        progress.current_level_id = level_id
    return progress
