"""Persistence and debt-ledger rules for Python focus sessions."""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.python_focus import PythonFocusSession, PythonFocusSettings
from backend.schemas.python_focus import PythonFocusDaySummary

SHANGHAI = ZoneInfo("Asia/Shanghai")
DAILY_TARGET_SECONDS = 3600


def utc_now() -> datetime:
    return datetime.utcnow()


def shanghai_date(now: datetime | None = None) -> date:
    return (now or utc_now()).replace(tzinfo=ZoneInfo("UTC")).astimezone(SHANGHAI).date()


async def get_or_create_settings(db: AsyncSession, user_id: int) -> PythonFocusSettings:
    result = await db.execute(select(PythonFocusSettings).where(PythonFocusSettings.user_id == user_id))
    settings = result.scalar_one_or_none()
    if settings is None:
        settings = PythonFocusSettings(user_id=user_id, started_on=shanghai_date())
        db.add(settings)
        await db.flush()
    return settings


def effective_seconds(session: PythonFocusSession, now: datetime) -> int:
    if session.status != "active" or session.active_started_at is None:
        return session.accumulated_seconds
    elapsed = max(0, int((now - session.active_started_at).total_seconds()))
    return min(session.planned_seconds, session.accumulated_seconds + elapsed)


async def get_current_session(db: AsyncSession, user_id: int) -> PythonFocusSession | None:
    result = await db.execute(select(PythonFocusSession).where(PythonFocusSession.user_id == user_id, PythonFocusSession.status.in_(["active", "paused"])).order_by(PythonFocusSession.created_at.desc()).limit(1))
    return result.scalar_one_or_none()


async def get_completed_by_date(db: AsyncSession, user_id: int, start: date, end: date) -> dict[date, int]:
    rows = await db.execute(select(PythonFocusSession.study_date, func.coalesce(func.sum(PythonFocusSession.accumulated_seconds), 0)).where(PythonFocusSession.user_id == user_id, PythonFocusSession.status == "completed", PythonFocusSession.study_date.between(start, end)).group_by(PythonFocusSession.study_date))
    return {day: int(seconds) for day, seconds in rows.all()}


async def get_completed_topic_breakdown(db: AsyncSession, user_id: int, start: date, end: date) -> list[tuple[str, int, int]]:
    """Group completed sessions by their saved topic text for chart statistics."""
    rows = await db.execute(select(func.coalesce(PythonFocusSession.topic, "Uncategorized"), func.coalesce(func.sum(PythonFocusSession.accumulated_seconds), 0), func.count(PythonFocusSession.id)).where(PythonFocusSession.user_id == user_id, PythonFocusSession.status == "completed", PythonFocusSession.study_date.between(start, end)).group_by(PythonFocusSession.topic).order_by(func.sum(PythonFocusSession.accumulated_seconds).desc()))
    return [(str(topic), int(seconds), int(session_count)) for topic, seconds, session_count in rows.all()]


def build_ledger(start: date, end: date, studied_by_date: dict[date, int]) -> list[PythonFocusDaySummary]:
    debt = 0
    result: list[PythonFocusDaySummary] = []
    current = start
    while current <= end:
        studied = studied_by_date.get(current, 0)
        opening_debt = debt
        required = DAILY_TARGET_SECONDS + opening_debt
        debt = max(0, required - studied)
        result.append(PythonFocusDaySummary(date=current, studied_seconds=studied, opening_debt_seconds=opening_debt, debt_seconds=debt, extra_seconds=max(0, studied - required)))
        current += timedelta(days=1)
    return result