"""Pydantic 请求/响应数据模型（Schema）。"""

from datetime import datetime

from pydantic import BaseModel, Field


# ===== ProgressLog Schemas =====

class AttachmentResponse(BaseModel):
    """附件响应体。"""
    id: int
    log_id: int
    file_name: str
    file_type: str
    sort_order: int = 0
    created_at: datetime

    model_config = {"from_attributes": True}


class ProgressLogBase(BaseModel):
    """进度日志基础字段。"""
    content: str = Field(..., min_length=1, max_length=10000, description="进度内容")


class ProgressLogCreate(ProgressLogBase):
    """创建进度日志的请求体。"""
    pass


class ProgressLogUpdate(BaseModel):
    """更新进度日志的请求体。"""
    content: str = Field(..., min_length=1, max_length=10000, description="进度内容")


class ProgressLogResponse(ProgressLogBase):
    """进度日志响应体。"""
    id: int
    todo_id: int
    created_at: datetime
    updated_at: datetime | None = None
    attachments: list[AttachmentResponse] = []

    model_config = {"from_attributes": True}


# ===== Todo Schemas =====

class TodoCreate(BaseModel):
    """创建待办事项的请求体。"""
    text: str = Field(..., min_length=1, max_length=500, description="任务内容")


class TodoUpdate(BaseModel):
    """更新待办事项的请求体（所有字段均可选）。"""
    text: str | None = Field(None, min_length=1, max_length=500, description="任务内容")
    completed: bool | None = Field(None, description="是否完成")
    week_day: int | None = Field(None, ge=1, le=8, description="分配星期（1=周一，7=周日，8=持续跟进）")
    hidden: bool | None = Field(None, description="是否隐藏")
    status: str | None = Field(None, pattern="^(pending|active)$", description="任务状态")
    priority: int | None = Field(None, ge=1, description="优先级")


class TodoResponse(BaseModel):
    """待办事项响应体。"""
    id: int
    text: str
    completed: bool
    week_day: int | None
    completed_at: datetime | None
    hidden: bool
    status: str
    started_at: datetime | None
    priority: int
    progress_logs: list[ProgressLogResponse] = []

    model_config = {"from_attributes": True}


# ===== Reorder Schema =====

class ReorderItem(BaseModel):
    """单个排序项。"""
    id: int
    priority: int = Field(..., ge=1)


class AttachmentReorderItem(BaseModel):
    """附件排序项。"""
    id: int
    sort_order: int = Field(..., ge=0)


# ===== Weekly Report Schemas =====

class WeeklyTodoItem(BaseModel):
    """周报中的任务条目。"""
    id: int
    text: str
    week_day: int | None
    week_day_label: str
    started_at: datetime | None
    completed_at: datetime | None = None
    progress_logs: list[ProgressLogResponse] = []

    model_config = {"from_attributes": True}


class WeeklyReportResponse(BaseModel):
    """周报响应体。"""
    week_start: str
    week_end: str
    active: list[WeeklyTodoItem]
    completed: list[WeeklyTodoItem]


class WeeklySummaryRequest(BaseModel):
    """AI 生成周报总结的请求体。"""
    report_text: str = Field(..., min_length=1, description="周报文本内容")
    custom_prompt: str | None = Field(None, max_length=2000, description="自定义 AI 提示词，为空则使用默认提示词")


class WeeklySummaryResponse(BaseModel):
    """AI 生成周报总结的响应体。"""
    summary: str


# ===== 统一响应格式 =====

class APIResponse(BaseModel):
    """统一 API 响应包装体。"""
    success: bool
    message: str
    data: dict | list | None = None
    error: str | None = None
