"""Authenticated Python focus timer and learning-topic endpoints."""

from datetime import date, datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database import get_db
from backend.core.deps import get_current_user
from backend.crud import permission as permission_crud
from backend.crud import python_focus as focus_crud
from backend.models.python_focus import PythonFocusSession, PythonLearningTopic
from backend.models.user import User
from backend.schemas.python_focus import (
    PythonFocusDashboard, PythonFocusMonthSummary, PythonFocusSessionComplete,
    PythonFocusSessionCreate, PythonFocusSessionResponse, PythonFocusSettingsResponse,
    PythonFocusSettingsUpdate, PythonFocusStatistics, PythonFocusTopicSummary,
    PythonLearningTopicCreate, PythonLearningTopicResponse, PythonLearningTopicUpdate,
)

router = APIRouter(prefix="/api/v1/python-focus", tags=["Python focus"], dependencies=[Depends(get_current_user)])
DbDep = Annotated[AsyncSession, Depends(get_db)]


async def ensure_access(db: AsyncSession, user: User) -> None:
    if not user.is_admin and not await permission_crud.user_has_permission(db, user.id, "python_learning:view"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access to Python learning is denied.")


def settings_response(settings: object) -> PythonFocusSettingsResponse:
    return PythonFocusSettingsResponse(
        started_on=settings.started_on,
        reminder_time=settings.reminder_time,
        notifications_enabled=settings.notifications_enabled,
    )


def session_response(session: PythonFocusSession | None, now: datetime | None = None) -> PythonFocusSessionResponse | None:
    if session is None:
        return None
    return PythonFocusSessionResponse(
        id=session.id, study_date=session.study_date, planned_seconds=session.planned_seconds,
        accumulated_seconds=focus_crud.effective_seconds(session, now or focus_crud.utc_now()), status=session.status,
        active_started_at=session.active_started_at.replace(tzinfo=timezone.utc) if session.active_started_at else None,
        topic=session.topic, reflection=session.reflection,
        completed_at=session.completed_at.replace(tzinfo=timezone.utc) if session.completed_at else None,
    )


async def owned_session(db: AsyncSession, user_id: int, session_id: int) -> PythonFocusSession:
    session = await db.get(PythonFocusSession, session_id)
    if session is None or session.user_id != user_id:
        raise HTTPException(status_code=404, detail="Focus session was not found.")
    return session


async def active_topic(db: AsyncSession, topic_id: int) -> PythonLearningTopic:
    topic = await db.get(PythonLearningTopic, topic_id)
    if topic is None or topic.is_deleted:
        raise HTTPException(status_code=404, detail="Learning topic was not found.")
    return topic


@router.get("/topics", response_model=list[PythonLearningTopicResponse], summary="List learning topics")
async def list_topics(db: DbDep, current_user: User = Depends(get_current_user)) -> list[PythonLearningTopic]:
    await ensure_access(db, current_user)
    result = await db.execute(select(PythonLearningTopic).where(PythonLearningTopic.is_deleted.is_(False)).order_by(PythonLearningTopic.id))
    return list(result.scalars())


@router.post("/topics", response_model=PythonLearningTopicResponse, status_code=status.HTTP_201_CREATED, summary="Create learning topic")
async def create_topic(payload: PythonLearningTopicCreate, db: DbDep, current_user: User = Depends(get_current_user)) -> PythonLearningTopic:
    await ensure_access(db, current_user)
    if not payload.name.strip():
        raise HTTPException(status_code=400, detail="Learning topic cannot be empty.")
    topic = PythonLearningTopic(name=payload.name.strip())
    db.add(topic)
    await db.flush()
    await db.refresh(topic)
    return topic


@router.put("/topics/{topic_id}", response_model=PythonLearningTopicResponse, summary="Update learning topic")
async def update_topic(topic_id: int, payload: PythonLearningTopicUpdate, db: DbDep, current_user: User = Depends(get_current_user)) -> PythonLearningTopic:
    await ensure_access(db, current_user)
    topic = await active_topic(db, topic_id)
    if not payload.name.strip():
        raise HTTPException(status_code=400, detail="Learning topic cannot be empty.")
    topic.name = payload.name.strip()
    await db.flush()
    await db.refresh(topic)
    return topic


@router.delete("/topics/{topic_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete learning topic")
async def delete_topic(topic_id: int, db: DbDep, current_user: User = Depends(get_current_user)) -> None:
    await ensure_access(db, current_user)
    topic = await active_topic(db, topic_id)
    result = await db.execute(select(PythonLearningTopic.id).where(PythonLearningTopic.is_deleted.is_(False)))
    if len(result.scalars().all()) <= 1:
        raise HTTPException(status_code=400, detail="Keep at least one active learning topic.")
    topic.is_deleted = True
    await db.flush()


@router.get("/dashboard", response_model=PythonFocusDashboard, summary="Get focus dashboard")
async def dashboard(db: DbDep, current_user: User = Depends(get_current_user)) -> PythonFocusDashboard:
    await ensure_access(db, current_user)
    settings = await focus_crud.get_or_create_settings(db, current_user.id)
    today = focus_crud.shanghai_date()
    ledger = focus_crud.build_ledger(settings.started_on, today, await focus_crud.get_completed_by_date(db, current_user.id, settings.started_on, today))
    streak = 0
    for item in reversed(ledger):
        if item.debt_seconds:
            break
        streak += 1
    return PythonFocusDashboard(settings=settings_response(settings), today=ledger[-1], historical_debt_seconds=ledger[-2].debt_seconds if len(ledger) > 1 else 0, total_studied_seconds=sum(item.studied_seconds for item in ledger), no_debt_streak_days=streak, recent_days=ledger[-7:], current_session=session_response(await focus_crud.get_current_session(db, current_user.id)))


@router.get("/statistics", response_model=PythonFocusStatistics, summary="Get yearly, monthly and topic statistics")
async def statistics(year: int, db: DbDep, month: int | None = None, current_user: User = Depends(get_current_user)) -> PythonFocusStatistics:
    await ensure_access(db, current_user)
    if not 2000 <= year <= 2100:
        raise HTTPException(status_code=400, detail="Year is out of range.")
    if month is not None and not 1 <= month <= 12:
        raise HTTPException(status_code=400, detail="Month is out of range.")
    year_start, year_end = date(year, 1, 1), date(year, 12, 31)
    studied = await focus_crud.get_completed_by_date(db, current_user.id, year_start, year_end)
    monthly = [PythonFocusMonthSummary(month=number, studied_seconds=sum(seconds for day, seconds in studied.items() if day.month == number), session_count=sum(1 for day in studied if day.month == number)) for number in range(1, 13)]
    breakdown_start = date(year, month, 1) if month else year_start
    breakdown_end = date(year, month + 1, 1) - timedelta(days=1) if month and month < 12 else year_end
    topic_breakdown = [PythonFocusTopicSummary(topic=topic, studied_seconds=seconds, session_count=session_count) for topic, seconds, session_count in await focus_crud.get_completed_topic_breakdown(db, current_user.id, breakdown_start, breakdown_end)]
    daily = [{"date": day, "studied_seconds": seconds, "opening_debt_seconds": 0, "debt_seconds": 0, "extra_seconds": 0} for day, seconds in sorted(studied.items())]
    return PythonFocusStatistics(year=year, selected_month=month, yearly_studied_seconds=sum(studied.values()), monthly=monthly, daily=daily, topic_breakdown=topic_breakdown)


@router.patch("/settings", response_model=PythonFocusSettingsResponse, summary="Update focus reminder settings")
async def update_settings(payload: PythonFocusSettingsUpdate, db: DbDep, current_user: User = Depends(get_current_user)) -> PythonFocusSettingsResponse:
    await ensure_access(db, current_user)
    settings = await focus_crud.get_or_create_settings(db, current_user.id)
    settings.reminder_time, settings.notifications_enabled = payload.reminder_time, payload.notifications_enabled
    await db.flush()
    return settings_response(settings)


@router.post("/sessions", response_model=PythonFocusSessionResponse, status_code=status.HTTP_201_CREATED, summary="Start focus session")
async def start_session(payload: PythonFocusSessionCreate, db: DbDep, current_user: User = Depends(get_current_user)) -> PythonFocusSessionResponse:
    await ensure_access(db, current_user)
    if await focus_crud.get_current_session(db, current_user.id):
        raise HTTPException(status_code=409, detail="A focus session is already in progress.")
    topic = await active_topic(db, payload.topic_id)
    now = focus_crud.utc_now()
    session = PythonFocusSession(user_id=current_user.id, study_date=focus_crud.shanghai_date(now), planned_seconds=payload.planned_seconds, active_started_at=now, topic=topic.name)
    db.add(session)
    await db.flush()
    return session_response(session, now)


@router.post("/sessions/{session_id}/pause", response_model=PythonFocusSessionResponse, summary="Pause focus session")
async def pause_session(session_id: int, db: DbDep, current_user: User = Depends(get_current_user)) -> PythonFocusSessionResponse:
    await ensure_access(db, current_user)
    session, now = await owned_session(db, current_user.id, session_id), focus_crud.utc_now()
    if session.status != "active":
        raise HTTPException(status_code=400, detail="The current session cannot be paused.")
    session.accumulated_seconds, session.active_started_at, session.status = focus_crud.effective_seconds(session, now), None, "paused"
    await db.flush()
    return session_response(session, now)


@router.post("/sessions/{session_id}/resume", response_model=PythonFocusSessionResponse, summary="Resume focus session")
async def resume_session(session_id: int, db: DbDep, current_user: User = Depends(get_current_user)) -> PythonFocusSessionResponse:
    await ensure_access(db, current_user)
    session = await owned_session(db, current_user.id, session_id)
    if session.status != "paused":
        raise HTTPException(status_code=400, detail="The current session cannot be resumed.")
    session.status, session.active_started_at = "active", focus_crud.utc_now()
    await db.flush()
    return session_response(session)


@router.post("/sessions/{session_id}/complete", response_model=PythonFocusSessionResponse, summary="Complete focus session")
async def complete_session(session_id: int, payload: PythonFocusSessionComplete, db: DbDep, current_user: User = Depends(get_current_user)) -> PythonFocusSessionResponse:
    await ensure_access(db, current_user)
    session, now = await owned_session(db, current_user.id, session_id), focus_crud.utc_now()
    actual_seconds = focus_crud.effective_seconds(session, now)
    if session.status not in {"active", "paused"}:
        raise HTTPException(status_code=400, detail="The current session cannot be completed.")
    if actual_seconds <= 0:
        raise HTTPException(status_code=400, detail="Focus for at least one minute before completing early.")
    if actual_seconds < session.planned_seconds and not payload.allow_early_completion:
        raise HTTPException(status_code=400, detail="Early completion requires confirmation.")
    session.accumulated_seconds, session.status, session.active_started_at = actual_seconds, "completed", None
    session.completed_at, session.reflection = now, (payload.reflection or "").strip() or None
    await db.flush()
    return session_response(session, now)


@router.post("/sessions/{session_id}/cancel", response_model=PythonFocusSessionResponse, summary="Cancel focus session")
async def cancel_session(session_id: int, db: DbDep, current_user: User = Depends(get_current_user)) -> PythonFocusSessionResponse:
    await ensure_access(db, current_user)
    session, now = await owned_session(db, current_user.id, session_id), focus_crud.utc_now()
    if session.status not in {"active", "paused"}:
        raise HTTPException(status_code=400, detail="The current session cannot be cancelled.")
    session.accumulated_seconds, session.status, session.active_started_at = focus_crud.effective_seconds(session, now), "cancelled", None
    await db.flush()
    return session_response(session, now)