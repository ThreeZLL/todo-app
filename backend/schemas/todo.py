"""Pydantic 请求/响应数据模型（Schema）。"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from backend.schemas.work_type import WorkTypeResponse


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
    parent_id: int | None = Field(None, ge=1, description="父进度日志 ID；空表示主日志")


class ProgressLogUpdate(BaseModel):
    """更新进度日志的请求体。"""
    content: str = Field(..., min_length=1, max_length=10000, description="进度内容")


class ProgressLogReminderUpdate(BaseModel):
    """切换进度日志的提醒标记。"""
    is_reminded: bool = Field(..., description="是否标记为提醒")



class OperationLogResponse(BaseModel):
    """任务操作记录响应。"""
    id: int
    todo_id: int
    action: str
    action_label: str
    before_text: str | None = None
    after_text: str | None = None
    created_at: datetime
    operator: UserBrief | None = None

    model_config = {"from_attributes": True}


class ProgressLogChildResponse(ProgressLogBase):
    """子进度日志响应体。

    进度日志只支持两层。子日志不声明 ``children``，以免响应序列化时
    触发 ORM 对不存在的孙级日志进行异步懒加载。
    """
    id: int
    todo_id: int
    parent_id: int | None = None
    is_completed: bool = False
    completed_at: datetime | None = None
    is_reminded: bool = False
    created_at: datetime
    updated_at: datetime | None = None
    attachments: list[AttachmentResponse] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class ProgressLogResponse(ProgressLogChildResponse):
    """主进度日志响应体，包含一层子进度日志。"""
    children: list[ProgressLogChildResponse] = Field(default_factory=list)


# ===== Todo Schemas =====

class UserBrief(BaseModel):
    """用户简要信息（用于负责人列表）。"""
    id: int
    username: str
    real_name: str | None = None

    model_config = {"from_attributes": True}


class AssigneeUpdate(BaseModel):
    """修改任务负责人的请求体。"""
    user_ids: list[int] = Field(..., description="负责人用户ID列表")


class TodoCreate(BaseModel):
    """创建待办事项的请求体。"""
    text: str = Field(..., min_length=1, max_length=500, description="任务内容")
    work_type_id: int | None = Field(None, ge=1, description="工作类型ID，空表示未分类")


class TodoUpdate(BaseModel):
    """更新待办事项的请求体（所有字段均可选）。"""
    text: str | None = Field(None, min_length=1, max_length=500, description="任务内容")
    completed: bool | None = Field(None, description="是否完成")
    week_day: int | None = Field(None, ge=1, le=12, description="排期分类（1=港口发展，7=供应链，8=持续跟进，9=偶尔关注，10=网络安全，11=创新，12=自主开发）")
    hidden: bool | None = Field(None, description="是否隐藏")
    status: str | None = Field(None, pattern="^(pending|active)$", description="任务状态")
    priority: int | None = Field(None, ge=1, description="优先级")
    work_type_id: int | None = Field(None, ge=1, description="工作类型ID，空表示未分类")
    expected_version: int | None = Field(None, ge=1, description="客户端持有的版本号，用于乐观锁校验")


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
    # 新增字段：部门归属、创建人、乐观锁版本号、负责人
    version: int = 1
    org_id: int | None = None
    created_by: int | None = None
    creator: UserBrief | None = None
    assignees: list[UserBrief] = []
    work_type_id: int | None = None
    work_type: WorkTypeResponse | None = None
    progress_logs: list[ProgressLogResponse] = []

    model_config = {"from_attributes": True}


class TodoRestoreResponse(BaseModel):
    success: bool
    message: str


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
    work_type_name: str | None = None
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
