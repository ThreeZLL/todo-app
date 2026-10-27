from datetime import datetime
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from pydantic import ValidationError

from backend.schemas.personal_plan import PersonalPlanItemCreate
from backend.schemas.todo import ProgressLogCreate, ProgressLogReminderUpdate, ProgressLogResponse
from backend.crud.todo import complete_progress_log
from backend.models import organization, permission, role, work_type  # noqa: F401 -- register related mappers


@pytest.mark.parametrize("parent_id", [None, 10])
def test_completing_progress_log_resets_reminder(parent_id: int | None) -> None:
    log = SimpleNamespace(id=12, parent_id=parent_id, is_completed=False, is_reminded=True, completed_at=None)
    result = Mock()
    result.scalar_one_or_none.return_value = log
    result.scalar_one.return_value = log
    db = AsyncMock()
    db.execute.return_value = result
    db.scalar.return_value = 0

    completed = asyncio.run(complete_progress_log(db, 1, log.id))

    assert completed.is_completed is True
    assert completed.is_reminded is False
    assert completed.completed_at is not None
    db.commit.assert_awaited_once()


def test_blocked_parent_completion_preserves_reminder() -> None:
    log = SimpleNamespace(id=12, parent_id=None, is_completed=False, is_reminded=True, completed_at=None)
    result = Mock()
    result.scalar_one_or_none.return_value = log
    db = AsyncMock()
    db.execute.return_value = result
    db.scalar.return_value = 1

    with pytest.raises(ValueError, match="请先完成全部子进度日志"):
        asyncio.run(complete_progress_log(db, 1, log.id))

    assert log.is_completed is False
    assert log.is_reminded is True
    db.commit.assert_not_awaited()


def test_progress_log_accepts_optional_parent_id() -> None:
    assert ProgressLogCreate.model_validate({"content": "主日志"}).parent_id is None
    assert ProgressLogCreate.model_validate({"content": "子日志", "parent_id": 12}).parent_id == 12
    with pytest.raises(ValidationError):
        ProgressLogCreate.model_validate({"content": "子日志", "parent_id": 0})


def test_progress_log_response_contains_children_and_completion_state() -> None:
    now = datetime(2026, 8, 20, 10, 0)
    child = SimpleNamespace(id=2, todo_id=1, parent_id=1, content="子日志", is_completed=True, completed_at=now, created_at=now, updated_at=None, attachments=[], children=[])
    parent = SimpleNamespace(id=1, todo_id=1, parent_id=None, content="主日志", is_completed=False, completed_at=None, created_at=now, updated_at=None, attachments=[], children=[child])
    response = ProgressLogResponse.model_validate(parent)
    assert response.children[0].parent_id == 1
    assert response.children[0].is_completed is True


def test_progress_log_reminder_state_is_validated_and_returned() -> None:
    now = datetime(2026, 8, 20, 10, 0)
    log = SimpleNamespace(id=1, todo_id=1, parent_id=None, content="需要跟进", is_completed=False, completed_at=None, is_reminded=True, created_at=now, updated_at=None, attachments=[], children=[])
    assert ProgressLogReminderUpdate(is_reminded=True).is_reminded is True
    assert ProgressLogResponse.model_validate(log).is_reminded is True


def test_personal_plan_accepts_full_progress_log_content() -> None:
    item = PersonalPlanItemCreate.model_validate({"plan_date": "2026-08-20", "content": "x" * 11000})
    assert len(item.content) == 11000
    with pytest.raises(ValidationError):
        PersonalPlanItemCreate.model_validate({"plan_date": "2026-08-20", "content": "x" * 11001})
