"""个人计划中心的请求与响应 Schema。"""

from datetime import date, datetime, time

from pydantic import BaseModel, Field, model_validator


class PersonalPlanItemCreate(BaseModel):
    plan_date: date
    start_time: time | None = None
    end_time: time | None = None
    content: str = Field(..., min_length=1, max_length=11000)
    todo_id: int | None = Field(None, ge=1)

    @model_validator(mode="after")
    def validate_time_range(self) -> "PersonalPlanItemCreate":
        if (self.start_time is None) != (self.end_time is None):
            raise ValueError("开始时间和结束时间需同时填写")
        if self.start_time is not None and self.end_time is not None and self.end_time <= self.start_time:
            raise ValueError("结束时间必须晚于开始时间")
        return self


class PersonalPlanItemUpdate(BaseModel):
    plan_date: date | None = None
    start_time: time | None = None
    end_time: time | None = None
    content: str | None = Field(None, min_length=1, max_length=11000)
    is_completed: bool | None = None


class PersonalPlanItemResponse(BaseModel):
    id: int
    plan_date: date
    start_time: time | None = None
    end_time: time | None = None
    content: str
    todo_id: int | None
    todo_completed: bool | None = None
    is_completed: bool
    sort_order: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class PersonalPlanReorderItem(BaseModel):
    id: int = Field(..., ge=1)
    plan_date: date
    sort_order: int = Field(..., ge=0)


class PersonalPlanReorderRequest(BaseModel):
    items: list[PersonalPlanReorderItem] = Field(..., min_length=1, max_length=200)

    @model_validator(mode="after")
    def validate_unique_ids(self) -> "PersonalPlanReorderRequest":
        if len({item.id for item in self.items}) != len(self.items):
            raise ValueError("计划项不能重复")
        return self
