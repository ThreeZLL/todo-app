"""权限相关 Pydantic 请求/响应模型。"""


from pydantic import BaseModel, Field


class PermissionResponse(BaseModel):
    """权限响应。"""

    id: int
    name: str
    code: str
    type: str
    parent_id: int | None
    sort_order: int

    model_config = {"from_attributes": True}


class PermissionTreeNode(BaseModel):
    """权限树节点。"""

    id: int
    name: str
    code: str
    type: str
    parent_id: int | None
    sort_order: int
    children: list["PermissionTreeNode"] = Field(default_factory=list)

    model_config = {"from_attributes": True}
