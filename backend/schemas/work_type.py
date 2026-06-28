from __future__ import annotations

from pydantic import BaseModel, Field


class WorkTypeCreate(BaseModel):
    """创建工作类型。"""

    name: str = Field(..., min_length=1, max_length=100, description="工作类型名称")
    sort_order: int = Field(0, ge=0, description="排序序号")
    is_active: bool = Field(True, description="是否启用")


class WorkTypeUpdate(BaseModel):
    """更新工作类型。"""

    name: str | None = Field(None, min_length=1, max_length=100, description="工作类型名称")
    sort_order: int | None = Field(None, ge=0, description="排序序号")
    is_active: bool | None = Field(None, description="是否启用")


class WorkTypeResponse(BaseModel):
    """工作类型响应体。"""

    id: int
    name: str
    sort_order: int
    is_active: bool

    model_config = {"from_attributes": True}