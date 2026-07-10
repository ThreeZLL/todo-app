"""Schemas for the Python learning game."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

QuestionType = Literal["choice", "output", "fill_blank", "order", "debug", "function"]
LevelStatus = Literal["locked", "available", "completed", "current"]


class LearningExample(BaseModel):
    """A runnable or readable example shown before the challenge."""

    title: str
    code: str
    explanation: str


class LearningQuestion(BaseModel):
    """Browser-judged question definition."""

    type: QuestionType
    prompt: str = Field(..., min_length=1)
    code: str | None = None
    options: list[str] = Field(default_factory=list)
    answer: str | list[str]
    explanation: str
    test_cases: list[str] = Field(default_factory=list)


class LearningLevel(BaseModel):
    """One playable learning level."""

    id: str
    chapter_id: str
    title: str
    summary: str
    objectives: list[str] = Field(default_factory=list)
    tutorial: str
    examples: list[LearningExample] = Field(default_factory=list)
    pitfalls: list[str] = Field(default_factory=list)
    xp: int = Field(..., ge=0)
    order: int = Field(..., ge=1)
    status: LevelStatus = "locked"
    question: LearningQuestion


class LearningChapter(BaseModel):
    """A chapter in the Python learning roadmap."""

    id: str
    title: str
    week: int = Field(..., ge=1)
    description: str
    levels: list[LearningLevel]


class LearningProgress(BaseModel):
    """Current user's learning progress."""

    current_level_id: str
    completed_level_ids: list[str]
    completed_count: int
    total_xp: int
    streak_days: int
    last_completed_at: datetime | None = None


class LearningRoadmap(BaseModel):
    """Roadmap plus per-user progress."""

    chapters: list[LearningChapter]
    progress: LearningProgress


class LearningAttemptPayload(BaseModel):
    """A browser-judged answer submission."""

    level_id: str = Field(..., min_length=1, max_length=80)
    submitted_answer: str = Field(..., max_length=5000)
    is_correct: bool
    score: int = Field(..., ge=0, le=100)
    duration_seconds: int = Field(0, ge=0, le=86400)

    @field_validator("level_id", "submitted_answer")
    @classmethod
    def strip_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("value cannot be empty")
        return value


class LearningAttemptResponse(BaseModel):
    """Stored attempt response."""

    id: int
    level_id: str
    is_correct: bool
    score: int
    duration_seconds: int
    created_at: datetime

    model_config = {"from_attributes": True}


class CompleteLevelResponse(BaseModel):
    """Progress after completing a level."""

    progress: LearningProgress
    next_level_id: str | None = None


