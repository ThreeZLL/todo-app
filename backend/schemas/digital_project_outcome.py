from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from backend.schemas.digital_project import ConstructionUnitResponse


class DigitalProjectOutcomeAttachmentResponse(BaseModel):
    """项目建设成效附件响应体。"""

    id: int
    outcome_id: int
    file_name: str
    file_type: str
    file_size: int
    sort_order: int
    created_at: datetime

    model_config = {"from_attributes": True}


class DigitalProjectOutcomeBase(BaseModel):
    """项目建设成效基础字段。"""

    construction_unit_id: int = Field(..., gt=0, description="建设单位ID")
    project_name: str = Field(..., min_length=1, max_length=200, description="项目名称")
    construction_outcome: str | None = Field(None, max_length=10000, description="建设成效")
    sort_order: int = Field(0, ge=0, description="排序序号")

    @field_validator("project_name")
    @classmethod
    def strip_project_name(cls, value: str) -> str:
        name = value.strip()
        if not name:
            raise ValueError("项目名称不能为空")
        return name

    @field_validator("construction_outcome")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class DigitalProjectOutcomeCreate(DigitalProjectOutcomeBase):
    """创建项目建设成效。"""


class DigitalProjectOutcomeUpdate(BaseModel):
    """更新项目建设成效。"""

    construction_unit_id: int | None = Field(None, gt=0, description="建设单位ID")
    project_name: str | None = Field(None, min_length=1, max_length=200, description="项目名称")
    construction_outcome: str | None = Field(None, max_length=10000, description="建设成效")
    sort_order: int | None = Field(None, ge=0, description="排序序号")

    @field_validator("project_name")
    @classmethod
    def strip_project_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        name = value.strip()
        if not name:
            raise ValueError("项目名称不能为空")
        return name

    @field_validator("construction_outcome")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class DigitalProjectOutcomeReorderItem(BaseModel):
    """项目建设成效排序项。"""

    id: int = Field(..., gt=0, description="建设成效ID")
    sort_order: int = Field(..., ge=0, description="排序序号")


class DigitalProjectOutcomeResponse(BaseModel):
    """项目建设成效响应体。"""

    id: int
    construction_unit_id: int
    construction_unit: ConstructionUnitResponse | None = None
    project_name: str
    construction_outcome: str | None = None
    sort_order: int
    created_by: int | None = None
    created_at: datetime
    updated_at: datetime | None = None
    attachments: list[DigitalProjectOutcomeAttachmentResponse] = Field(default_factory=list)

    model_config = {"from_attributes": True}
