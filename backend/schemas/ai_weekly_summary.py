"""AI 周报总结 Schema 定义。"""

from datetime import datetime

from pydantic import BaseModel, Field


class AIWeeklySummarySave(BaseModel):
    """保存 AI 周报总结的请求体。"""

    week_start: str = Field(..., description="周报起始日期 YYYY-MM-DD")
    week_end: str = Field(..., description="周报结束日期 YYYY-MM-DD")
    title: str = Field(..., max_length=200, description="周报标题")
    summary: str = Field(..., min_length=1, description="AI 生成的周报总结内容")


class AIWeeklySummaryResponse(BaseModel):
    """AI 周报总结响应体。"""

    id: int
    user_id: int
    week_start: str
    week_end: str
    title: str
    summary: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class AIWeeklySummaryBrief(BaseModel):
    """AI 周报总结列表项（不含完整内容）。"""

    id: int
    week_start: str
    week_end: str
    title: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
