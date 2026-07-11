"""认证相关 Pydantic 请求/响应模型。"""

from datetime import datetime

from pydantic import BaseModel, Field


class UserCreate(BaseModel):
    """用户注册请求。"""

    username: str = Field(..., min_length=2, max_length=50, description="用户名", examples=["admin"])
    password: str = Field(..., min_length=12, max_length=128, description="密码", examples=["123456"])


class LoginRequest(BaseModel):
    """登录请求。"""

    username: str = Field(..., description="用户名")
    password: str = Field(..., description="密码")
    captcha_id: str = Field(..., description="验证码 ID")
    captcha_text: str = Field(..., description="用户输入的验证码文本")


class UserResponse(BaseModel):
    """用户信息响应。"""

    id: int
    username: str
    is_active: bool
    is_admin: bool
    real_name: str | None = None
    phone: str | None = None
    org_id: int | None = None
    org_name: str | None = None
    role_names: list[str] = []
    permissions: list[str] = []
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    """登录成功返回的 Token 响应。"""

    access_token: str = Field(..., description="访问令牌")
    refresh_token: str | None = Field(default=None, description="刷新令牌")
    token_type: str = Field(default="bearer", description="令牌类型")
    user: UserResponse = Field(..., description="用户信息")
    permissions: list[str] = Field(default_factory=list, description="权限编码列表")


class RefreshRequest(BaseModel):
    """刷新令牌请求。"""

    refresh_token: str | None = Field(default=None, description="刷新令牌")


class CaptchaResponse(BaseModel):
    """验证码响应。"""

    captcha_id: str = Field(..., description="验证码 ID")
    image: str = Field(..., description="Base64 编码的验证码图片")


class ChangePasswordRequest(BaseModel):
    """修改密码请求。"""

    old_password: str = Field(..., min_length=12, description="原密码")
    new_password: str = Field(..., min_length=12, description="新密码")
