"""填报校验：研发周期与支付年度独立；同年度同类别仅一条。"""
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Nature = Literal["联合研发（信息化）", "联合研发（智能化）", "信息化", "智能化"]
JOINT_NATURES = {"联合研发", "联合研发（信息化）", "联合研发（智能化）"}
Category = Literal["资本性支出", "人员薪酬及材料"]


class ExpenseInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, from_attributes=True)
    year: int = Field(ge=2000, le=2100)
    category: Category
    amount: Decimal = Field(ge=0, max_digits=14, decimal_places=2, allow_inf_nan=False)
    notes: str = Field(default="", max_length=500)


class PlanInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    unit_id: int = Field(gt=0)
    project_name: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1, max_length=10000)
    start_month: str = Field(pattern=r"^(20\d{2}|2100)-(0[1-9]|1[0-2])$")
    end_month: str = Field(pattern=r"^(20\d{2}|2100)-(0[1-9]|1[0-2])$")
    nature: Nature
    remarks: str = Field(default="", max_length=5000)
    supplemental_notes: str = Field(default="", max_length=5000)
    project_status: Literal["正常推进", "暂缓", "取消"] = Field(default="正常推进", description="项目状态")
    expenses: list[ExpenseInput] = Field(min_length=1, max_length=202)

    @model_validator(mode="after")
    def validate_plan(self) -> "PlanInput":
        if self.start_month > self.end_month:
            raise ValueError("研发结束月份不能早于开始月份")
        keys = {(e.year, e.category) for e in self.expenses}
        if len(keys) != len(self.expenses):
            raise ValueError("同一年度的支出类别不能重复")
        return self


class PlanUpdate(PlanInput):
    version: int = Field(ge=1)


class PlanResponse(PlanInput):
    model_config = ConfigDict(from_attributes=True)
    # 旧记录可读，保存时必须明确选择新的四类之一。
    nature: Nature | Literal["联合研发"]
    id: int
    unit_name: str
    version: int
    total_amount: Decimal
    created_at: datetime
    updated_at: datetime


class PlanPage(BaseModel):
    items: list[PlanResponse]
    total: int
    total_amount: Decimal = Field(description="全部查询结果的计划投入合计，单位万元")
    capital_amount: Decimal = Field(description="全部查询结果的计划资本性支出合计，单位万元")


class UnitOption(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    is_active: bool
