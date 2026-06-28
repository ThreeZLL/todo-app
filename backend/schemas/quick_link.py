from __future__ import annotations

from pydantic import BaseModel, Field, field_validator


def _normalize_url(value: str) -> str:
    url = value.strip()
    if not url:
        raise ValueError("网址不能为空")
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    if not url.startswith(("http://", "https://")):
        raise ValueError("仅支持 http 或 https 网址")
    return url


class QuickLinkCreate(BaseModel):
    """创建个人快捷入口。"""

    name: str = Field(..., min_length=1, max_length=100, description="入口名称")
    description: str | None = Field(None, max_length=255, description="说明")
    url: str = Field(..., min_length=1, max_length=500, description="网址")
    icon: str | None = Field(None, max_length=10, description="图标文字")
    theme: str | None = Field(None, max_length=30, description="主题")
    sort_order: int = Field(0, ge=0, description="排序序号")
    is_active: bool = Field(True, description="是否启用")

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        name = value.strip()
        if not name:
            raise ValueError("名称不能为空")
        return name

    @field_validator("description", "icon", "theme")
    @classmethod
    def strip_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None

    @field_validator("url")
    @classmethod
    def normalize_url(cls, value: str) -> str:
        return _normalize_url(value)


class QuickLinkUpdate(BaseModel):
    """更新个人快捷入口。"""

    name: str | None = Field(None, min_length=1, max_length=100, description="入口名称")
    description: str | None = Field(None, max_length=255, description="说明")
    url: str | None = Field(None, min_length=1, max_length=500, description="网址")
    icon: str | None = Field(None, max_length=10, description="图标文字")
    theme: str | None = Field(None, max_length=30, description="主题")
    sort_order: int | None = Field(None, ge=0, description="排序序号")
    is_active: bool | None = Field(None, description="是否启用")

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        name = value.strip()
        if not name:
            raise ValueError("名称不能为空")
        return name

    @field_validator("description", "icon", "theme")
    @classmethod
    def strip_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None

    @field_validator("url")
    @classmethod
    def normalize_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _normalize_url(value)


class QuickLinkResponse(BaseModel):
    """个人快捷入口响应体。"""

    id: int
    name: str
    description: str | None = None
    url: str
    icon: str | None = None
    theme: str | None = None
    sort_order: int
    is_active: bool
    created_by: int | None = None

    model_config = {"from_attributes": True}