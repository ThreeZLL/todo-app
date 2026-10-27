"""菜单金额使用 Decimal 校验，JSON 中保留十进制字符串。"""
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Money = Annotated[Decimal, Field(ge=0, le=99999999, max_digits=10, decimal_places=2)]


class MenuItem(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    name: str = Field(min_length=1, max_length=200)
    unit_price: Money | None = None
    quantity: Annotated[Decimal, Field(gt=0, le=99999, decimal_places=3)] | None = None
    unit: str = Field(default="", max_length=30)
    amount: Money | None = None
    needs_review: bool = True
    notes: str = Field(default="", max_length=500)


class MenuContent(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    restaurant: str = Field(default="", max_length=200)
    dining_date: str = Field(default="", max_length=50)
    currency: str = Field(default="CNY", pattern=r"^[A-Z]{3}$")
    total: Money | None = None
    notes: str = Field(default="", max_length=4000)
    raw_text: str = Field(default="", max_length=30000)
    items: list[MenuItem] = Field(default_factory=list, max_length=300)


class MenuUpdate(BaseModel):
    version: int = Field(ge=1)
    content: MenuContent
    confirm: bool = False

    @model_validator(mode="after")
    def validate_confirmation(self) -> "MenuUpdate":
        if self.confirm and (not self.content.items or any(
            item.needs_review or (item.unit_price is None and item.amount is None)
            for item in self.content.items
        )):
            raise ValueError("确认前请补全每道菜的单价或金额，并逐项取消待核对标记")
        return self


class RecognizeRequest(BaseModel):
    version: int = Field(ge=1)


class MenuResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    filename: str
    status: Literal["uploaded", "recognized", "draft", "confirmed"]
    version: int
    content: MenuContent
    created_at: datetime
    updated_at: datetime


class MenuSummary(BaseModel):
    id: int
    filename: str
    status: str
    version: int
    created_at: datetime


class MenuPage(BaseModel):
    items: list[MenuSummary]
    total: int


class MenuRevisionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    actor_id: int
    version: int
    action: str
    model: str | None
    content: MenuContent
    created_at: datetime
