from decimal import Decimal
from pydantic import BaseModel, Field, model_validator


class SalaryInput(BaseModel):
    unit_id: int = Field(gt=0)
    amount: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2, allow_inf_nan=False)
    version: int = Field(ge=0)


class SalaryRow(SalaryInput):
    unit_name: str
    is_active: bool


class SalaryUpdate(BaseModel):
    items: list[SalaryInput] = Field(min_length=1, max_length=1000)

    @model_validator(mode='after')
    def unique_units(self) -> 'SalaryUpdate':
        if len({i.unit_id for i in self.items}) != len(self.items):
            raise ValueError('建设单位不能重复')
        return self
