"""认证安全模块：密码哈希、JWT 令牌生成与校验。"""

from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from jwt import InvalidTokenError
from passlib.context import CryptContext

from backend.core.config import settings

# 密码哈希上下文（bcrypt）
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """对明文密码进行 bcrypt 哈希。

    Args:
        password: 明文密码。

    Returns:
        哈希后的密码字符串。
    """
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """校验明文密码与哈希是否匹配。

    Args:
        plain_password: 明文密码。
        hashed_password: 哈希密码。

    Returns:
        匹配返回 True，否则 False。
    """
    return pwd_context.verify(plain_password, hashed_password)


def _create_token(data: dict[str, Any], expires_delta: timedelta) -> str:
    """生成 JWT 令牌的内部方法。

    Args:
        data: 令牌载荷数据。
        expires_delta: 过期时间增量。

    Returns:
        编码后的 JWT 字符串。
    """
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + expires_delta
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.secret_key, algorithm="HS256")


def create_access_token(user_id: int, username: str) -> str:
    """生成访问令牌（短期）。

    Args:
        user_id: 用户 ID。
        username: 用户名。

    Returns:
        access_token 字符串。
    """
    return _create_token(
        {"sub": str(user_id), "username": username, "type": "access"},
        timedelta(minutes=settings.access_token_expire_minutes),
    )


def create_refresh_token(user_id: int, username: str, session_id: str | None = None, family_id: str | None = None) -> str:
    """生成刷新令牌（长期）。

    Args:
        user_id: 用户 ID。
        username: 用户名。

    Returns:
        refresh_token 字符串。
    """
    claims = {"sub": str(user_id), "username": username, "type": "refresh"}
    if session_id:
        claims["jti"] = session_id
    if family_id:
        claims["family_id"] = family_id
    return _create_token(claims, timedelta(days=settings.refresh_token_expire_days))
def decode_token(token: str) -> dict[str, Any] | None:
    """解码并验证 JWT 令牌。

    Args:
        token: JWT 令牌字符串。

    Returns:
        解码后的载荷字典，验证失败返回 None。
    """
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
        return payload
    except InvalidTokenError:
        return None
