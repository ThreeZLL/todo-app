"""API schemas for the Python focus timer and shared learning topics."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

SessionStatus = Literal["active", "paused", "completed", "cancelled"]


class PythonFocusSettingsUpdate(BaseModel):
    reminder_time: str = Field(..., pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    notifications_enabled: bool


class PythonFocusSettingsResponse(PythonFocusSettingsUpdate):
    started_on: date


class PythonLearningTopicCreate(BaseModel):
    name: str


class PythonLearningTopicUpdate(BaseModel):
    name: str


class PythonLearningTopicResponse(BaseModel):
    id: int
    name: str
    created_at: datetime
    updated_at: datetime | None

    model_config = {"from_attributes": True}


class PythonFocusSessionCreate(BaseModel):
    planned_seconds: int = Field(..., ge=60, le=6000)
    topic_id: int = Field(..., ge=1)


class PythonFocusSessionComplete(BaseModel):
    reflection: str | None = None
    allow_early_completion: bool = False


class PythonFocusSessionResponse(BaseModel):
    id: int
    study_date: date
    planned_seconds: int
    accumulated_seconds: int
    status: SessionStatus
    active_started_at: datetime | None
    topic: str | None
    reflection: str | None
    completed_at: datetime | None


class PythonFocusDaySummary(BaseModel):
    date: date
    studied_seconds: int
    target_seconds: int = 3600
    opening_debt_seconds: int
    debt_seconds: int
    extra_seconds: int


class PythonFocusMonthSummary(BaseModel):
    month: int
    studied_seconds: int
    session_count: int


class PythonFocusTopicSummary(BaseModel):
    topic: str
    studied_seconds: int
    session_count: int


class PythonFocusStatistics(BaseModel):
    year: int
    selected_month: int | None = None
    yearly_studied_seconds: int
    monthly: list[PythonFocusMonthSummary]
    daily: list[PythonFocusDaySummary]
    topic_breakdown: list[PythonFocusTopicSummary]


class PythonFocusDashboard(BaseModel):
    settings: PythonFocusSettingsResponse
    today: PythonFocusDaySummary
    historical_debt_seconds: int
    total_studied_seconds: int
    no_debt_streak_days: int
    recent_days: list[PythonFocusDaySummary]
    current_session: PythonFocusSessionResponse | None = None