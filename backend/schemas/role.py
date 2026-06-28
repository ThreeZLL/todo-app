"""角色相关 Pydantic 请求/响应模型。"""

from datetime import datetime

from pydantic import BaseModel, Field


class RoleCreate(BaseModel):
    """创建角色请求。"""

    name: str = Field(..., max_length=50, description="角色名称")
    code: str = Field(..., max_length=50, description="角色编码")
    description: str | None = Field(None, max_length=200, description="描述")
    sort_order: int = Field(0, description="排序")


class RoleUpdate(BaseModel):
    """更新角色请求。"""

    name: str | None = Field(None, max_length=50, description="角色名称")
    description: str | None = Field(None, max_length=200, description="描述")
    is_active: bool | None = Field(None, description="是否启用")
    sort_order: int | None = Field(None, description="排序")


class RoleResponse(BaseModel):
    """角色响应。"""

    id: int
    name: str
    code: str
    description: str | None
    is_active: bool
    sort_order: int
    created_at: datetime
    user_count: int = Field(0, description="关联用户数")

    model_config = {"from_attributes": True}


class RolePermissionAssign(BaseModel):
    """角色权限分配请求。"""

    permission_ids: list[int] = Field(..., description="权限ID列表（全量覆盖）")
