from datetime import date

import pytest
from pydantic import ValidationError

from backend.schemas.personal_plan import PersonalPlanItemCreate, PersonalPlanItemUpdate, PersonalPlanReorderRequest


def test_personal_plan_item_requires_nonempty_content() -> None:
    item = PersonalPlanItemCreate.model_validate({"plan_date": date(2026, 8, 17), "content": "安排需求评审"})
    assert item.todo_id is None
    with pytest.raises(ValidationError):
        PersonalPlanItemCreate.model_validate({"plan_date": date(2026, 8, 17), "content": ""})


def test_personal_plan_reorder_rejects_duplicate_items() -> None:
    with pytest.raises(ValidationError):
        PersonalPlanReorderRequest.model_validate({"items": [
            {"id": 1, "plan_date": "2026-08-17", "sort_order": 1},
            {"id": 1, "plan_date": "2026-08-18", "sort_order": 1},
        ]})


def test_personal_plan_update_accepts_completion_toggle() -> None:
    payload = PersonalPlanItemUpdate.model_validate({"is_completed": True})
    assert payload.model_dump(exclude_unset=True) == {"is_completed": True}
    assert PersonalPlanItemUpdate.model_validate({"is_completed": False}).is_completed is False
