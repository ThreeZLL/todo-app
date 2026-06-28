"""机构相关 Pydantic 请求/响应模型。"""

from datetime import datetime

from pydantic import BaseModel, Field, model_validator


class OrganizationCreate(BaseModel):
    """创建机构请求。"""

    name: str = Field(..., max_length=100, description="机构名称")
    type: str = Field(..., description="类型：company/department")
    parent_id: int | None = Field(None, description="上级机构ID（部门必填）")
    sort_order: int = Field(0, description="排序")

    @model_validator(mode="after")
    def validate_type_and_parent(self) -> "OrganizationCreate":
        """校验类型与上级机构的关系。"""
        if self.type not in ("company", "department"):
            raise ValueError("类型必须为 company 或 department")
        if self.type == "department" and self.parent_id is None:
            raise ValueError("部门类型必须指定上级公司")
        if self.type == "company" and self.parent_id is not None:
            raise ValueError("公司类型不能有上级机构")
        return self


class OrganizationUpdate(BaseModel):
    """更新机构请求。"""

    name: str | None = Field(None, max_length=100, description="机构名称")
    sort_order: int | None = Field(None, description="排序")
    is_active: bool | None = Field(None, description="是否启用")


class DepartmentBrief(BaseModel):
    """部门简要信息（用于机构树中的子节点）。"""

    id: int
    name: str
    sort_order: int
    is_active: bool

    model_config = {"from_attributes": True}


class OrganizationResponse(BaseModel):
    """机构响应（含子部门列表）。"""

    id: int
    name: str
    type: str
    parent_id: int | None
    sort_order: int
    is_active: bool
    created_at: datetime
    children: list[DepartmentBrief] = Field(default_factory=list, description="子部门列表")

    model_config = {"from_attributes": True}


class OrganizationTreeItem(BaseModel):
    """机构树节点。"""

    id: int
    name: str
    type: str
    parent_id: int | None
    sort_order: int
    is_active: bool
    children: list[DepartmentBrief] = Field(default_factory=list)

    model_config = {"from_attributes": True}
