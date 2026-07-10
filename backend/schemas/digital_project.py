from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator, model_validator


class DictionaryItemBase(BaseModel):
    """通用字典项基础字段。"""

    name: str = Field(..., min_length=1, max_length=100, description="字典名称")
    sort_order: int = Field(0, ge=0, description="排序序号")
    is_active: bool = Field(True, description="是否启用")

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        name = value.strip()
        if not name:
            raise ValueError("名称不能为空")
        return name


class DictionaryItemUpdate(BaseModel):
    """通用字典项更新字段。"""

    name: str | None = Field(None, min_length=1, max_length=100, description="字典名称")
    sort_order: int | None = Field(None, ge=0, description="排序序号")
    is_active: bool | None = Field(None, description="是否启用")

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        name = value.strip()
        if not name:
            raise ValueError("名称不能为空")
        return name


class ConstructionUnitCreate(DictionaryItemBase):
    """创建建设单位字典。"""


class ConstructionUnitUpdate(DictionaryItemUpdate):
    """更新建设单位字典。"""


class ProjectProgressTypeCreate(DictionaryItemBase):
    """创建项目进度字典。"""


class ProjectProgressTypeUpdate(DictionaryItemUpdate):
    """更新项目进度字典。"""


class ProjectTypeCreate(DictionaryItemBase):
    """创建项目类型字典。"""


class ProjectTypeUpdate(DictionaryItemUpdate):
    """更新项目类型字典。"""


class ConstructionUnitResponse(BaseModel):
    """建设单位字典响应体。"""

    id: int
    name: str
    sort_order: int
    is_active: bool

    model_config = {"from_attributes": True}


class ProjectProgressTypeResponse(BaseModel):
    """项目进度字典响应体。"""

    id: int
    name: str
    sort_order: int
    is_active: bool

    model_config = {"from_attributes": True}


class ProjectTypeResponse(BaseModel):
    """项目类型字典响应体。"""

    id: int
    name: str
    sort_order: int
    is_active: bool

    model_config = {"from_attributes": True}


class DigitalProjectAttachmentResponse(BaseModel):
    """数字化转型项目附件响应体。"""

    id: int
    project_id: int
    file_name: str
    file_type: str
    file_size: int
    sort_order: int
    created_at: datetime

    model_config = {"from_attributes": True}


class DigitalProjectBase(BaseModel):
    """项目建设情况基础字段。"""

    construction_unit_id: int = Field(..., gt=0, description="建设单位ID")
    project_name: str = Field(..., min_length=1, max_length=200, description="项目名称")
    project_type_id: int | None = Field(None, gt=0, description="项目类型ID")
    system_intro: str | None = Field(None, max_length=5000, description="系统介绍")
    vendor: str | None = Field(None, max_length=200, description="厂家")
    project_progress_id: int | None = Field(None, gt=0, description="项目进度ID")
    project_progress: str | None = Field(None, max_length=100, description="项目进度兼容文本")
    start_date: date | None = Field(None, description="项目开始时间")
    end_date: date | None = Field(None, description="项目结束时间")
    budget_amount: Decimal | None = Field(None, ge=0, max_digits=12, decimal_places=2, description="预算（万元）")
    contract_amount: Decimal | None = Field(None, ge=0, max_digits=12, decimal_places=2, description="合同（万元）")
    sort_order: int = Field(0, ge=0, description="排序序号")

    @field_validator("project_name")
    @classmethod
    def strip_project_name(cls, value: str) -> str:
        name = value.strip()
        if not name:
            raise ValueError("项目名称不能为空")
        return name

    @field_validator("system_intro", "vendor", "project_progress")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None

    @model_validator(mode="after")
    def validate_dates(self):
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("项目结束时间不能早于开始时间")
        return self


class DigitalProjectCreate(DigitalProjectBase):
    """创建项目建设情况。"""


class DigitalProjectUpdate(BaseModel):
    """更新项目建设情况。"""

    construction_unit_id: int | None = Field(None, gt=0, description="建设单位ID")
    project_name: str | None = Field(None, min_length=1, max_length=200, description="项目名称")
    project_type_id: int | None = Field(None, gt=0, description="项目类型ID")
    system_intro: str | None = Field(None, max_length=5000, description="系统介绍")
    vendor: str | None = Field(None, max_length=200, description="厂家")
    project_progress_id: int | None = Field(None, gt=0, description="项目进度ID")
    project_progress: str | None = Field(None, max_length=100, description="项目进度兼容文本")
    start_date: date | None = Field(None, description="项目开始时间")
    end_date: date | None = Field(None, description="项目结束时间")
    budget_amount: Decimal | None = Field(None, ge=0, max_digits=12, decimal_places=2, description="预算（万元）")
    contract_amount: Decimal | None = Field(None, ge=0, max_digits=12, decimal_places=2, description="合同（万元）")
    sort_order: int | None = Field(None, ge=0, description="排序序号")

    @field_validator("project_name")
    @classmethod
    def strip_project_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("项目名称不能为空")
        return value

    @field_validator("system_intro", "vendor", "project_progress")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None

    @model_validator(mode="after")
    def validate_dates(self):
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("项目结束时间不能早于开始时间")
        return self


class DigitalProjectReorderItem(BaseModel):
    """项目排序项。"""

    id: int = Field(..., gt=0, description="项目ID")
    sort_order: int = Field(..., ge=0, description="排序序号")


class DigitalProjectResponse(BaseModel):
    """项目建设情况响应体。"""

    id: int
    construction_unit_id: int
    construction_unit: ConstructionUnitResponse | None = None
    project_name: str
    project_type_id: int | None = None
    project_type: ProjectTypeResponse | None = None
    system_intro: str | None = None
    vendor: str | None = None
    project_progress_id: int | None = None
    project_progress_type: ProjectProgressTypeResponse | None = None
    project_progress: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    budget_amount: Decimal | None = None
    contract_amount: Decimal | None = None
    sort_order: int
    created_by: int | None = None
    created_at: datetime
    updated_at: datetime | None = None
    attachments: list[DigitalProjectAttachmentResponse] = Field(default_factory=list)

    model_config = {"from_attributes": True}

class DigitalProjectStatisticsYear(BaseModel):
    """年度项目统计明细。"""

    year: int
    started_count: int = 0
    completed_count: int = 0
    budget_amount: Decimal = Decimal("0.00")
    contract_amount: Decimal = Decimal("0.00")
    saving_amount: Decimal = Decimal("0.00")
    saving_rate: Decimal | None = None


class DigitalProjectStatisticsTotal(BaseModel):
    """项目统计汇总。"""

    start_year: int
    end_year: int
    started_count: int = 0
    completed_count: int = 0
    budget_amount: Decimal = Decimal("0.00")
    contract_amount: Decimal = Decimal("0.00")
    saving_amount: Decimal = Decimal("0.00")
    saving_rate: Decimal | None = None


class DigitalProjectStatisticsCompany(BaseModel):
    """建设单位项目统计汇总。"""

    construction_unit_id: int
    construction_unit_name: str
    started_count: int = 0
    completed_count: int = 0
    budget_amount: Decimal = Decimal("0.00")
    contract_amount: Decimal = Decimal("0.00")
    saving_amount: Decimal = Decimal("0.00")
    saving_rate: Decimal | None = None


class DigitalProjectStatisticsResponse(BaseModel):
    """项目统计响应体。"""

    total: DigitalProjectStatisticsTotal
    years: list[DigitalProjectStatisticsYear]
    companies: list[DigitalProjectStatisticsCompany] = Field(default_factory=list)


class DigitalProjectStatisticsSummaryRequest(BaseModel):
    """AI 生成项目统计汇报文案请求体。"""

    statistics: DigitalProjectStatisticsResponse
    custom_prompt: str | None = Field(None, max_length=2000, description="自定义 AI 提示词")


class DigitalProjectStatisticsSummaryResponse(BaseModel):
    """AI 生成项目统计汇报文案响应体。"""

    summary: str
