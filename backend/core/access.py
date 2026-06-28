"""统一的任务访问权限检查模块。

提供基于角色的数据可见性控制：
- 管理员：全部任务、全部操作
- 部门管理者 (todo:view_dept)：本部门所有任务
- 任务负责人 (assignees)：仅自己负责的任务，可编辑进度/状态/周几
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.crud import permission as permission_crud
from backend.models.todo import Todo, TodoAssignee
from backend.models.user import User


async def check_todo_access(
    db: AsyncSession,
    todo: Todo,
    user: User,
    action: str = "view",
) -> bool:
    """检查用户是否有权对指定任务执行指定操作。

    Args:
        db: 异步数据库会话。
        todo: 待办事项实例（需已加载 assignees 关系）。
        user: 当前用户。
        action: 操作类型，可选值：
            - "view": 查看任务
            - "edit_text": 修改任务名称
            - "edit_other": 修改其他字段（进度、状态、周几等）
            - "edit_progress": 记录进度日志
            - "delete": 删除任务
            - "assign": 修改负责人

    Returns:
        True 表示有权访问，False 表示无权限。
    """
    # 1. 管理员：全部权限
    if user.is_admin:
        return True

    # 2. 部门管理者：本部门所有任务的全部操作
    is_dept_mgr = await permission_crud.user_has_permission(
        db, user.id, "todo:view_dept"
    )
    if is_dept_mgr and todo.org_id == user.org_id:
        return True

    # 3. 任务负责人：仅自己负责的任务，有限操作
    is_assignee = any(a.id == user.id for a in todo.assignees)
    if is_assignee:
        # 负责人可查看、编辑进度/状态/周几，但不能改名称和删除
        if action in ("view", "edit_progress", "edit_other"):
            return True
        return False

    return False  # 无权限


async def get_visible_todo_ids(
    db: AsyncSession, user: User
) -> list[int] | None:
    """返回用户可见的任务 ID 列表，用于过滤查询。

    Returns:
        None 表示无限制（管理员），列表表示允许的任务 ID 集合。
    """
    # 管理员：无限制
    if user.is_admin:
        return None

    # 部门管理者：本部门所有任务
    is_dept_mgr = await permission_crud.user_has_permission(
        db, user.id, "todo:view_dept"
    )
    if is_dept_mgr and user.org_id is not None:
        # 返回 None 由 CRUD 层按 org_id 过滤
        return None  # 标记：由调用方按 org_id 过滤

    # 普通成员：仅自己负责的任务
    result = await db.execute(
        select(TodoAssignee.todo_id).where(TodoAssignee.user_id == user.id)
    )
    return list(result.scalars().all())
