"""权限校验依赖，用于 API 端点的权限控制。"""

from collections.abc import Callable

from fastapi import Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database import get_db
from backend.core.deps import get_current_user
from backend.crud import permission as permission_crud
from backend.models.user import User


def require_permission(permission_code: str) -> Callable:
    """创建权限校验依赖。

    is_admin=True 的用户跳过校验（管理员拥有全部权限）。

    Args:
        permission_code: 需要的权限编码。

    Returns:
        FastAPI 依赖函数，校验当前用户是否拥有指定权限。
    """

    async def check_permission(
        current_user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ) -> User:
        """校验用户权限。"""
        # 管理员跳过权限校验
        if current_user.is_admin:
            return current_user

        # 查询用户权限
        user_permissions = await permission_crud.get_user_permissions(db, current_user.id)
        if permission_code not in user_permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"无操作权限：{permission_code}",
            )
        return current_user

    return check_permission
