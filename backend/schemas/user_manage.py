"""用户管理相关 Pydantic 请求/响应模型。"""

from datetime import datetime

from pydantic import BaseModel, Field


class UserManageCreate(BaseModel):
    """创建用户请求（管理端）。"""

    username: str = Field(..., min_length=2, max_length=50, description="用户名")
    password: str = Field(..., min_length=12, max_length=128, description="密码")
    real_name: str | None = Field(None, max_length=50, description="姓名")
    phone: str | None = Field(None, max_length=20, description="手机号码")
    org_id: int | None = Field(None, description="所属机构ID")
    role_ids: list[int] = Field(default_factory=list, description="角色ID列表")


class UserManageUpdate(BaseModel):
    """更新用户信息请求（管理端）。"""

    username: str | None = Field(None, min_length=2, max_length=50, description="用户名")
    real_name: str | None = Field(None, max_length=50, description="姓名")
    phone: str | None = Field(None, max_length=20, description="手机号码")
    org_id: int | None = Field(None, description="所属机构ID")


class UserStatusUpdate(BaseModel):
    """用户状态更新请求。"""

    is_active: bool = Field(..., description="是否启用")


class ResetPasswordRequest(BaseModel):
    """重置密码请求（管理员重置）。"""

    new_password: str = Field(..., min_length=12, max_length=128, description="新密码")


class UserRoleAssign(BaseModel):
    """用户角色分配请求。"""

    role_ids: list[int] = Field(..., description="角色ID列表（全量覆盖）")


class RoleBrief(BaseModel):
    """角色简要信息。"""

    id: int
    name: str
    code: str

    model_config = {"from_attributes": True}


class UserManageResponse(BaseModel):
    """用户管理响应。"""

    id: int
    username: str
    real_name: str | None
    phone: str | None
    org_id: int | None
    org_name: str | None = Field(None, description="所属机构名称")
    is_active: bool
    is_admin: bool
    roles: list[RoleBrief] = Field(default_factory=list, description="角色列表")
    created_at: datetime

    model_config = {"from_attributes": True}


class PaginatedUsersResponse(BaseModel):
    """分页用户列表响应。"""

    items: list[UserManageResponse]
    total: int
    page: int
    size: int
    pages: int
