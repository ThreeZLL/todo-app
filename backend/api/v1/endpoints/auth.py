"""认证 API 路由，提供登录、验证码、刷新令牌、当前用户信息。"""

import time

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import settings
from backend.core.database import get_db
from backend.core.deps import get_current_user
from backend.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from backend.crud import permission as permission_crud
from backend.crud import user as user_crud
from backend.models.user import User
from backend.schemas.auth import (
    CaptchaResponse,
    ChangePasswordRequest,
    LoginRequest,
    RefreshRequest,
    TokenResponse,
    UserCreate,
    UserResponse,
)
from backend.services.captcha import generate_captcha, verify_captcha


async def _build_user_response(db, user: User) -> tuple[UserResponse, list[str]]:
    """构建包含权限信息的用户响应。

    Args:
        db: 异步数据库会话。
        user: 用户对象。

    Returns:
        (UserResponse, 权限编码列表) 元组。
    """
    permissions = await permission_crud.get_user_permissions(db, user.id)
    role_names = await permission_crud.get_user_role_names(db, user.id)
    # 拼接机构名称：部门显示为 "公司 / 部门"
    org_name = None
    if user.org:
        if user.org.type == "department" and user.org.parent:
            org_name = f"{user.org.parent.name} / {user.org.name}"
        else:
            org_name = user.org.name
    user_response = UserResponse(
        id=user.id,
        username=user.username,
        is_active=user.is_active,
        is_admin=user.is_admin,
        real_name=user.real_name,
        phone=user.phone,
        org_id=user.org_id,
        org_name=org_name,
        role_names=role_names,
        permissions=permissions,
        created_at=user.created_at,
    )
    return user_response, permissions

router = APIRouter(prefix="/api/v1/auth", tags=["认证"])

_RATE_BUCKETS: dict[str, list[float]] = {}


def _set_refresh_cookie(response: Response, refresh_token: str) -> None:
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=refresh_token,
        max_age=settings.refresh_token_expire_days * 24 * 60 * 60,
        httponly=True,
        secure=settings.auth_cookie_secure or not settings.debug,
        samesite="lax",
        path="/api/v1/auth",
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(key=settings.refresh_cookie_name, path="/api/v1/auth")


def _client_key(request: Request, scope: str) -> str:
    host = request.client.host if request.client else "unknown"
    return f"{scope}:{host}"


def _check_rate_limit(key: str, max_attempts: int, window_seconds: int) -> None:
    now = time.time()
    attempts = [ts for ts in _RATE_BUCKETS.get(key, []) if now - ts < window_seconds]
    if len(attempts) >= max_attempts:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="请求过于频繁，请稍后再试",
        )
    attempts.append(now)
    _RATE_BUCKETS[key] = attempts


@router.get("/captcha", response_model=CaptchaResponse, summary="获取验证码")
async def get_captcha(request: Request) -> CaptchaResponse:
    """生成并返回图片验证码。

    Returns:
        包含 captcha_id 和 base64 图片的响应。
    """
    _check_rate_limit(_client_key(request, "captcha"), max_attempts=60, window_seconds=60)
    captcha_id, image = generate_captcha()
    return CaptchaResponse(captcha_id=captcha_id, image=image)


@router.post("/login", response_model=TokenResponse, summary="用户登录")
async def login(
    login_data: LoginRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """用户登录，校验验证码和密码后返回 JWT 令牌。

    Args:
        login_data: 登录请求（用户名、密码、验证码）。
        db: 异步数据库会话。

    Returns:
        包含 access_token、refresh_token 和用户信息的响应。

    Raises:
        HTTPException: 400 验证码错误、401 用户名或密码错误。
    """
    _check_rate_limit(_client_key(request, "login"), max_attempts=10, window_seconds=300)

    # 1. 校验验证码
    if not verify_captcha(login_data.captcha_id, login_data.captcha_text):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="验证码错误或已过期",
        )

    # 2. 查询用户
    user = await user_crud.get_user_by_username(db, login_data.username)
    if user is None or not verify_password(login_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="账号已被禁用",
        )

    # 3. 生成令牌
    access_token = create_access_token(user.id, user.username)
    refresh_token = create_refresh_token(user.id, user.username)
    _set_refresh_cookie(response, refresh_token)

    # 4. 构建包含权限的用户响应
    user_response, permissions = await _build_user_response(db, user)

    return TokenResponse(
        access_token=access_token,
        refresh_token="",
        user=user_response,
        permissions=permissions,
    )


@router.post("/refresh", response_model=TokenResponse, summary="刷新令牌")
async def refresh_token(
    response: Response,
    refresh_data: RefreshRequest | None = None,
    refresh_cookie: str | None = Cookie(default=None, alias=settings.refresh_cookie_name),
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """使用 HttpOnly refresh cookie 或兼容旧请求体刷新 access token。"""
    token = refresh_data.refresh_token if refresh_data else None
    token = token or refresh_cookie
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="刷新令牌缺失")

    payload = decode_token(token)
    if payload is None or payload.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="刷新令牌无效或已过期")

    user_id_str = payload.get("sub")
    if not user_id_str:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="刷新令牌载荷无效")

    user = await user_crud.get_user_by_id(db, int(user_id_str))
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户不存在或已禁用")

    new_access_token = create_access_token(user.id, user.username)
    new_refresh_token = create_refresh_token(user.id, user.username)
    _set_refresh_cookie(response, new_refresh_token)

    user_response, permissions = await _build_user_response(db, user)
    return TokenResponse(
        access_token=new_access_token,
        refresh_token="",
        user=user_response,
        permissions=permissions,
    )


@router.post("/logout", summary="退出登录")
async def logout(response: Response) -> dict:
    """清理 HttpOnly refresh cookie。"""
    _clear_refresh_cookie(response)
    return {"success": True}


@router.get("/me", response_model=UserResponse, summary="获取当前用户信息")
async def get_me(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    """返回当前登录用户的信息（含权限）。

    Args:
        current_user: 通过 JWT 鉴权获取的当前用户。
        db: 异步数据库会话。

    Returns:
        当前用户信息（含权限编码列表）。
    """
    user_response, _ = await _build_user_response(db, current_user)
    return user_response


@router.post("/register", response_model=UserResponse, summary="注册新用户（管理员）")
async def register(
    user_data: UserCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> UserResponse:
    """注册新用户，仅管理员可调用。

    Args:
        user_data: 用户注册数据。
        db: 异步数据库会话。
        current_user: 当前登录用户（需管理员权限）。

    Returns:
        新创建的用户信息。

    Raises:
        HTTPException: 403 非管理员、409 用户名已存在。
    """
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="仅管理员可注册新用户",
        )

    existing = await user_crud.get_user_by_username(db, user_data.username)
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="用户名已存在",
        )

    user = await user_crud.create_user(
        db,
        username=user_data.username,
        password_hash=hash_password(user_data.password),
    )
    return UserResponse.model_validate(user)


@router.put("/change-password", summary="修改密码")
async def change_password(
    password_data: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """修改当前用户密码，需验证原密码。"""
    # 校验原密码
    if not verify_password(password_data.old_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="原密码错误",
        )

    # 新密码不能与原密码相同
    if password_data.old_password == password_data.new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="新密码不能与原密码相同",
        )

    # 更新密码
    current_user.password_hash = hash_password(password_data.new_password)
    db.add(current_user)
    await db.flush()

    return {"success": True, "message": "密码修改成功"}
