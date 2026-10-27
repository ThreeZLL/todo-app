"""备忘录请求与响应 Schema。"""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator


def _clean_content(value: str) -> str:
    content = value.strip()
    if not content:
        raise ValueError("备忘录内容不能为空")
    return content


class MemoCreate(BaseModel):
    content: str = Field(..., min_length=1, max_length=1000, description="备忘录内容")
    is_pinned: bool = Field(False, description="是否置顶")
    is_completed: bool = Field(False, description="是否完成")

    @field_validator("content")
    @classmethod
    def clean_content(cls, value: str) -> str:
        return _clean_content(value)


class MemoUpdate(BaseModel):
    content: str | None = Field(None, min_length=1, max_length=1000, description="备忘录内容")
    is_pinned: bool | None = Field(None, description="是否置顶")
    is_completed: bool | None = Field(None, description="是否完成")

    @field_validator("content")
    @classmethod
    def clean_content(cls, value: str | None) -> str | None:
        return _clean_content(value) if value is not None else None


class MemoResponse(BaseModel):
    id: int
    content: str
    is_pinned: bool
    is_completed: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
