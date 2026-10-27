"""数据库 CRUD 操作层，封装所有数据库读写逻辑，不含 HTTP 耦合。"""

import uuid
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import case, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.core.database import AsyncSessionLocal

from backend.core.config import settings
from backend.core.uploads import ALLOWED_ATTACHMENT_EXTENSIONS, get_upload_dir
from backend.core.exceptions import VersionConflictError
from backend.models.todo import ProgressLog, ProgressLogAttachment, Todo, TodoAssignee, TodoOperationLog
from backend.models.user import User
from backend.schemas.todo import (
    AttachmentReorderItem,
    ProgressLogCreate,
    ProgressLogUpdate,
    ReorderItem,
    TodoCreate,
    TodoUpdate,
)

WEEK_DAYS = ["", "港口发展", "西坝港", "靖江港", "沈丘港", "吕四港", "富湾港", "供应链", "持续跟进", "偶尔关注", "网络安全", "创新", "自主开发"]

# 允许上传的文件扩展名
ALLOWED_EXTENSIONS = ALLOWED_ATTACHMENT_EXTENSIONS


ACTION_LABELS = {
    "delete": "删除任务",
    "restore": "恢复任务",
}


def _todo_summary(todo: Todo) -> str:
    """生成任务操作日志摘要。"""
    task_no = f"[{todo.task_no}] " if getattr(todo, "task_no", None) else ""
    return f"{task_no}{todo.text}"


def _add_operation_log(
    db: AsyncSession,
    todo_id: int,
    action: str,
    current_user: User | None = None,
    before_text: str | None = None,
    after_text: str | None = None,
) -> None:
    """写入任务操作日志。"""
    db.add(TodoOperationLog(
        todo_id=todo_id,
        operator_id=current_user.id if current_user else None,
        action=action,
        action_label=ACTION_LABELS.get(action, action),
        before_text=before_text,
        after_text=after_text,
    ))


def _ensure_upload_dir() -> Path:
    """确保附件存储目录存在，返回目录 Path 对象。"""
    return get_upload_dir()


def _save_upload_file(file_bytes: bytes, original_name: str) -> tuple[str, str, str]:
    """保存上传文件到本地，返回 (attachment_name, attachment_path, attachment_type)。

    Args:
        file_bytes: 文件二进制内容。
        original_name: 原始文件名。

    Returns:
        元组 (原始文件名, 存储路径, 文件扩展名)。

    Raises:
        ValueError: 文件类型不支持或文件过大。
    """
    # 校验扩展名
    suffix = Path(original_name).suffix.lstrip(".").lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise ValueError(f"不支持的文件类型：{suffix}")

    # 校验文件大小
    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    if len(file_bytes) > max_bytes:
        raise ValueError(f"文件大小超过限制（最大 {settings.max_upload_size_mb} MB）")

    # 使用 UUID 作为存储文件名，保留原始扩展名
    upload_dir = _ensure_upload_dir()
    stored_name = f"{uuid.uuid4().hex}.{suffix}"
    stored_path = upload_dir / stored_name
    stored_path.write_bytes(file_bytes)

    return original_name, str(stored_path), suffix


def delete_attachment_file(attachment_path: str | None) -> None:
    """删除本地附件文件（文件不存在时静默忽略）。

    Args:
        attachment_path: 附件存储路径。
    """
    if attachment_path:
        p = Path(attachment_path)
        if p.exists():
            p.unlink()


# ===== Todo CRUD =====

async def get_all_todos(
    db: AsyncSession,
    org_id: int | None = None,
    todo_ids: list[int] | None = None,
) -> list[Todo]:
    """查询待办事项，含进度日志和负责人，按优先级和创建时间升序。

    Args:
        db: 异步数据库会话。
        org_id: 部门 ID 过滤（None=不过滤）。
        todo_ids: 任务 ID 列表过滤（None=不过滤）。

    Returns:
        Todo 列表。
    """
    query = (
        select(Todo)
        .options(
            selectinload(Todo.progress_logs).selectinload(ProgressLog.attachments),
            selectinload(Todo.progress_logs).selectinload(ProgressLog.children).selectinload(ProgressLog.attachments),
            selectinload(Todo.assignees),
            selectinload(Todo.creator),
            selectinload(Todo.work_type),
        )
    )
    if org_id is not None:
        query = query.where(Todo.org_id == org_id)
    if todo_ids is not None:
        if not todo_ids:
            return []  # 空列表直接返回
        query = query.where(Todo.id.in_(todo_ids))
    query = query.order_by(Todo.priority.asc(), Todo.created_at.asc())
    result = await db.execute(query)
    return list(result.scalars().unique().all())


async def get_todos_by_assignee(
    db: AsyncSession, user_id: int
) -> list[Todo]:
    """查询用户作为负责人的所有任务。

    Args:
        db: 异步数据库会话。
        user_id: 用户 ID。

    Returns:
        Todo 列表。
    """
    query = (
        select(Todo)
        .join(TodoAssignee, Todo.id == TodoAssignee.todo_id)
        .where(TodoAssignee.user_id == user_id)
        .options(
            selectinload(Todo.progress_logs).selectinload(ProgressLog.attachments),
            selectinload(Todo.progress_logs).selectinload(ProgressLog.children).selectinload(ProgressLog.attachments),
            selectinload(Todo.assignees),
            selectinload(Todo.creator),
            selectinload(Todo.work_type),
        )
        .order_by(Todo.priority.asc(), Todo.created_at.asc())
    )
    result = await db.execute(query)
    return list(result.scalars().unique().all())


async def get_todo_with_assignees(
    db: AsyncSession, todo_id: int
) -> Todo | None:
    """获取单个 Todo（含负责人关系），用于权限检查。

    Args:
        db: 异步数据库会话。
        todo_id: Todo ID。

    Returns:
        Todo 实例或 None。
    """
    result = await db.execute(
        select(Todo)
        .where(Todo.id == todo_id)
        .options(
            selectinload(Todo.assignees),
            selectinload(Todo.creator),
            selectinload(Todo.work_type),
            selectinload(Todo.progress_logs).selectinload(ProgressLog.attachments),
            selectinload(Todo.progress_logs).selectinload(ProgressLog.children).selectinload(ProgressLog.attachments),
            selectinload(Todo.progress_logs).selectinload(ProgressLog.children).selectinload(ProgressLog.attachments),
        )
    )
    return result.scalar_one_or_none()


async def create_todo(
    db: AsyncSession,
    data: TodoCreate,
    current_user: User | None = None,
) -> Todo:
    """创建新待办事项。

    若传入 current_user，则自动绑定部门和创建人，并将创建人设为默认负责人。

    Args:
        db: 异步数据库会话。
        data: 创建请求数据。
        current_user: 当前登录用户（可选，兼容旧调用方式）。

    Returns:
        新创建的 Todo 实例。
    """
    kwargs: dict = {"text": data.text.strip(), "status": "pending", "work_type_id": data.work_type_id}
    if current_user is not None:
        kwargs["org_id"] = current_user.org_id
        kwargs["created_by"] = current_user.id
    todo = Todo(**kwargs)

    # 在对象进入持久化状态前初始化负责人关系。若先 flush 再赋值，
    # SQLAlchemy 会尝试加载旧关系值，并在异步会话中触发 MissingGreenlet。
    if current_user is not None:
        todo.assignees = [current_user]
        todo.creator = current_user

    db.add(todo)
    await db.flush()

    await db.refresh(todo, ["progress_logs", "work_type"])
    return todo


async def update_todo(
    db: AsyncSession,
    todo_id: int,
    data: TodoUpdate,
) -> Todo | None:
    """更新待办事项字段（支持乐观锁）。

    若 data.expected_version 不为 None，则执行版本号校验，
    冲突时抛出 VersionConflictError。

    Args:
        db: 异步数据库会话。
        todo_id: 待更新的 Todo ID。
        data: 更新请求数据（仅更新非 None 字段）。

    Returns:
        更新后的 Todo 实例，不存在则返回 None。

    Raises:
        VersionConflictError: 乐观锁版本冲突。
    """
    result = await db.execute(
        select(Todo).where(Todo.id == todo_id)
        .options(
            selectinload(Todo.assignees),
            selectinload(Todo.creator),
            selectinload(Todo.work_type),
            selectinload(Todo.progress_logs).selectinload(ProgressLog.attachments),
        )
    )
    todo = result.scalar_one_or_none()
    if todo is None:
        return None

    # 乐观锁校验
    if data.expected_version is not None and todo.version != data.expected_version:
        raise VersionConflictError(
            current=todo,
            message=f"该任务已被其他用户修改（当前版本 {todo.version}），请刷新后重试",
        )

    update_data = data.model_dump(exclude_none=True)
    # expected_version 不是数据库字段，不能写入
    update_data.pop("expected_version", None)

    if "completed" in update_data:
        todo.completed = update_data["completed"]
        todo.completed_at = datetime.now() if update_data["completed"] else None

    if "week_day" in update_data:
        todo.week_day = update_data["week_day"]

    if "hidden" in update_data:
        todo.hidden = update_data["hidden"]

    if "text" in update_data:
        todo.text = update_data["text"].strip()

    if "status" in update_data:
        todo.status = update_data["status"]
        if update_data["status"] == "active":
            if todo.started_at is None:
                todo.started_at = datetime.now()
            # 负责人被清空后开始执行时，自动恢复创建人为默认负责人。
            if not todo.assignees and todo.creator is not None:
                todo.assignees = [todo.creator]

    if "priority" in update_data:
        todo.priority = update_data["priority"]

    if "work_type_id" in data.model_fields_set:
        todo.work_type_id = data.work_type_id

    # 版本号自增
    todo.version += 1

    await db.flush()
    return todo


async def delete_todo(db: AsyncSession, todo_id: int, current_user: User | None = None) -> bool:
    """软删除待办事项。"""
    result = await db.execute(select(Todo).where(Todo.id == todo_id))
    todo = result.scalar_one_or_none()
    if todo is None:
        return False
    todo.hidden = True
    todo.deleted_at = datetime.now()
    todo.deleted_by = current_user.id if current_user else None
    todo.version += 1
    _add_operation_log(db, todo.id, "delete", current_user, before_text=_todo_summary(todo))
    await db.flush()
    return True


async def restore_todo(db: AsyncSession, todo_id: int, current_user: User | None = None) -> Todo | None:
    """恢复软删除任务。"""
    result = await db.execute(
        select(Todo)
        .where(Todo.id == todo_id)
        .options(
            selectinload(Todo.assignees),
            selectinload(Todo.creator),
            selectinload(Todo.work_type),
            selectinload(Todo.org),
            selectinload(Todo.operation_logs).selectinload(TodoOperationLog.operator),
            selectinload(Todo.progress_logs).selectinload(ProgressLog.attachments),
            selectinload(Todo.progress_logs).selectinload(ProgressLog.children).selectinload(ProgressLog.attachments),
        )
    )
    todo = result.scalar_one_or_none()
    if todo is None:
        return None
    todo.hidden = False
    todo.deleted_at = None
    todo.deleted_by = None
    todo.version += 1
    _add_operation_log(db, todo.id, "restore", current_user, after_text=_todo_summary(todo))
    await db.flush()
    return todo


async def reorder_todos(db: AsyncSession, items: list[ReorderItem]) -> None:
    """批量更新待办事项优先级（单条 CASE WHEN SQL，避免循环多次 UPDATE）。

    Args:
        db: 异步数据库会话。
        items: 包含 id 和新 priority 的列表。
    """
    if not items:
        return
    await db.execute(
        update(Todo)
        .where(Todo.id.in_([i.id for i in items]))
        .values(
            priority=case(
                {i.id: i.priority for i in items},
                value=Todo.id,
            )
        )
    )
    await db.flush()


async def set_assignees(
    db: AsyncSession,
    todo_id: int,
    user_ids: list[int],
    org_id: int | None = None,
) -> Todo | None:
    """设置任务的负责人列表（全量替换）。

    Args:
        db: 异步数据库会话。
        todo_id: Todo ID。
        user_ids: 负责人用户 ID 列表。
        org_id: 部门 ID，用于校验用户是否属于该部门（None=不校验）。

    Returns:
        更新后的 Todo 实例，不存在返回 None。

    Raises:
        ValueError: 部分用户不属于本部门。
    """
    result = await db.execute(
        select(Todo)
        .where(Todo.id == todo_id)
        .options(
            selectinload(Todo.assignees),
            selectinload(Todo.creator),
            selectinload(Todo.work_type),
            selectinload(Todo.progress_logs).selectinload(ProgressLog.attachments),
            selectinload(Todo.progress_logs).selectinload(ProgressLog.children).selectinload(ProgressLog.attachments),
        )
    )
    todo = result.scalar_one_or_none()
    if todo is None:
        return None

    if not user_ids:
        todo.assignees = []
    else:
        query = select(User).where(User.id.in_(user_ids), User.is_active == True)  # noqa: E712
        if org_id is not None:
            query = query.where(User.org_id == org_id)
        users_result = await db.execute(query)
        found = list(users_result.scalars().all())
        if len(found) != len(user_ids):
            raise ValueError("部分用户不属于本部门")
        todo.assignees = found

    todo.version += 1
    await db.flush()
    return todo


async def return_todo_to_pending(db: AsyncSession, todo: Todo, current_user: User | None = None) -> Todo:
    """将没有进度日志的进行中任务退回待实施状态。"""
    if todo.progress_logs:
        raise ValueError("已有进度日志的任务不能退回待实施")

    todo.status = "pending"
    todo.week_day = None
    todo.started_at = None
    todo.completed = False
    todo.completed_at = None
    todo.version += 1
    await db.flush()
    return todo


async def get_department_members(
    db: AsyncSession, org_id: int
) -> list[User]:
    """获取部门所有活跃成员。

    Args:
        db: 异步数据库会话。
        org_id: 部门 ID。

    Returns:
        用户列表。
    """
    result = await db.execute(
        select(User)
        .where(User.org_id == org_id, User.is_active == True)  # noqa: E712
        .order_by(User.id)
    )
    return list(result.scalars().all())


# ===== ProgressLog CRUD =====

async def add_progress_log(
    db: AsyncSession,
    todo_id: int,
    data: ProgressLogCreate,
    files: list[tuple[bytes, str]] | None = None,
) -> ProgressLog | None:
    """为指定 Todo 添加进度日志，可同时上传多个附件。

    Args:
        db: 异步数据库会话。
        todo_id: 关联的 Todo ID。
        data: 进度日志创建数据。
        files: [(file_bytes, original_filename), ...] 列表，可选。

    Returns:
        新创建的 ProgressLog 实例，Todo 不存在则返回 None。

    Raises:
        ValueError: 文件类型不支持或文件过大。
    """
    todo_exists = await db.execute(select(Todo.id).where(Todo.id == todo_id))
    if todo_exists.scalar_one_or_none() is None:
        return None

    if data.parent_id is not None:
        parent_result = await db.execute(select(ProgressLog).where(ProgressLog.id == data.parent_id))
        parent = parent_result.scalar_one_or_none()
        if parent is None or parent.todo_id != todo_id:
            raise ValueError("父进度日志不存在或不属于当前任务")
        if parent.parent_id is not None:
            raise ValueError("子进度日志不能继续添加子日志")
        if parent.is_completed:
            raise ValueError("已完成的进度日志不能添加子日志")

    log = ProgressLog(todo_id=todo_id, parent_id=data.parent_id, content=data.content.strip())
    db.add(log)
    await db.flush()  # 获取 log.id

    if files:
        # 查询当前日志内已有附件的最大 sort_order
        max_order_result = await db.execute(
            select(func.max(ProgressLogAttachment.sort_order))
            .where(
                ProgressLogAttachment.log_id == log.id,
                ProgressLogAttachment.is_deleted == False,  # noqa: E712
            )
        )
        max_order = max_order_result.scalar() or 0
        for i, (file_bytes, original_filename) in enumerate(files):
            fname, fpath, ftype = _save_upload_file(file_bytes, original_filename)
            db.add(ProgressLogAttachment(
                log_id=log.id, file_name=fname, file_path=fpath, file_type=ftype,
                sort_order=max_order + i + 1,
            ))

    await db.flush()
    # commit 后再重新查询，确保关联附件可见（MySQL REPEATABLE READ 下 refresh 无法读到本事务新增行）
    await db.commit()
    result = await db.execute(
        select(ProgressLog)
        .where(ProgressLog.id == log.id)
        .options(selectinload(ProgressLog.attachments), selectinload(ProgressLog.children).selectinload(ProgressLog.attachments))
    )
    refreshed = result.scalar_one()
    return refreshed


async def update_progress_log(
    db: AsyncSession,
    log_id: int,
    data: ProgressLogUpdate,
    new_files: list[tuple[bytes, str]] | None = None,
) -> ProgressLog | None:
    """更新指定进度日志内容，可同时追加新附件。

    Args:
        db: 异步数据库会话。
        log_id: 要更新的 ProgressLog ID。
        data: 更新数据。
        new_files: [(file_bytes, original_filename), ...] 新附件列表，可选。

    Returns:
        更新后的 ProgressLog 实例，不存在则返回 None。
    """
    result = await db.execute(
        select(ProgressLog)
        .where(ProgressLog.id == log_id)
    )
    log = result.scalar_one_or_none()
    if log is None:
        return None
    log.content = data.content.strip()
    log.updated_at = datetime.now()

    if new_files:
        # 查询当前日志内已有附件的最大 sort_order
        max_order_result = await db.execute(
            select(func.max(ProgressLogAttachment.sort_order))
            .where(
                ProgressLogAttachment.log_id == log.id,
                ProgressLogAttachment.is_deleted == False,  # noqa: E712
            )
        )
        max_order = max_order_result.scalar() or 0
        for i, (file_bytes, original_filename) in enumerate(new_files):
            fname, fpath, ftype = _save_upload_file(file_bytes, original_filename)
            db.add(ProgressLogAttachment(
                log_id=log.id, file_name=fname, file_path=fpath, file_type=ftype,
                sort_order=max_order + i + 1,
            ))

    await db.flush()
    # commit 后用全新 session 查询，彻底绕过 identity map 缓存
    await db.commit()
    async with AsyncSessionLocal() as fresh_db:
        result = await fresh_db.execute(
            select(ProgressLog)
            .where(ProgressLog.id == log_id)
            .options(selectinload(ProgressLog.attachments), selectinload(ProgressLog.children).selectinload(ProgressLog.attachments))
        )
        refreshed = result.scalar_one()
        return refreshed


async def complete_progress_log(db: AsyncSession, todo_id: int, log_id: int) -> ProgressLog | None:
    """完成一条进度日志并重置提醒；主日志须先完成全部子日志。"""
    result = await db.execute(
        select(ProgressLog)
        .where(ProgressLog.id == log_id, ProgressLog.todo_id == todo_id)
        .options(selectinload(ProgressLog.attachments), selectinload(ProgressLog.children).selectinload(ProgressLog.attachments))
    )
    log = result.scalar_one_or_none()
    if log is None:
        return None
    if log.is_completed:
        return log
    if log.parent_id is None:
        unfinished_children = await db.scalar(
            select(func.count(ProgressLog.id)).where(
                ProgressLog.parent_id == log.id,
                ProgressLog.is_completed.is_(False),
            )
        )
        if unfinished_children:
            raise ValueError("请先完成全部子进度日志")
    log.is_completed = True
    log.is_reminded = False
    log.completed_at = datetime.now()
    await db.commit()
    result = await db.execute(
        select(ProgressLog).where(ProgressLog.id == log_id)
        .options(selectinload(ProgressLog.attachments), selectinload(ProgressLog.children).selectinload(ProgressLog.attachments))
    )
    return result.scalar_one()


async def reopen_progress_log(db: AsyncSession, todo_id: int, log_id: int) -> ProgressLog | None:
    """将日志恢复为未完成；恢复子日志时同步恢复其已完成的主日志。"""
    result = await db.execute(
        select(ProgressLog)
        .where(ProgressLog.id == log_id, ProgressLog.todo_id == todo_id)
        .options(selectinload(ProgressLog.attachments))
    )
    log = result.scalar_one_or_none()
    if log is None:
        return None
    log.is_completed = False
    log.completed_at = None
    if log.parent_id is not None:
        # 不依赖 ORM identity map 中父对象的状态。无论父日志当前显示为何状态，
        # 子日志恢复时都直接在同一事务内将同一待办下的父日志恢复为未完成。
        # 这样刷新页面后也能从数据库读取到一致的父子状态。
        await db.execute(
            update(ProgressLog)
            .where(
                ProgressLog.id == log.parent_id,
                ProgressLog.todo_id == todo_id,
                ProgressLog.parent_id.is_(None),
            )
            .values(is_completed=False, completed_at=None)
        )
    await db.commit()
    result = await db.execute(
        select(ProgressLog).where(ProgressLog.id == log_id)
        .options(selectinload(ProgressLog.attachments), selectinload(ProgressLog.children).selectinload(ProgressLog.attachments))
    )
    return result.scalar_one()


async def set_progress_log_reminder(
    db: AsyncSession, todo_id: int, log_id: int, is_reminded: bool
) -> ProgressLog | None:
    """Persist the visual reminder state for either a main or child progress log."""
    result = await db.execute(
        select(ProgressLog)
        .where(ProgressLog.id == log_id, ProgressLog.todo_id == todo_id)
        .options(
            selectinload(ProgressLog.attachments),
            selectinload(ProgressLog.children).selectinload(ProgressLog.attachments),
        )
    )
    log = result.scalar_one_or_none()
    if log is None:
        return None
    log.is_reminded = is_reminded
    await db.commit()
    result = await db.execute(
        select(ProgressLog).where(ProgressLog.id == log_id)
        .options(
            selectinload(ProgressLog.attachments),
            selectinload(ProgressLog.children).selectinload(ProgressLog.attachments),
        )
    )
    return result.scalar_one()


async def delete_child_progress_log(db: AsyncSession, todo_id: int, log_id: int) -> bool:
    """删除一条子进度日志。

    仅允许删除具有父日志的记录，避免通过该接口误删主进度日志。附件记录
    由 ORM/数据库外键级联删除；上传文件沿用现有附件删除策略继续保留。
    """
    result = await db.execute(
        select(ProgressLog)
        .where(ProgressLog.id == log_id, ProgressLog.todo_id == todo_id)
        .options(selectinload(ProgressLog.attachments))
    )
    log = result.scalar_one_or_none()
    if log is None or log.parent_id is None:
        return False
    await db.delete(log)
    await db.commit()
    return True


async def delete_progress_log_attachment(
    db: AsyncSession, attachment_id: int
) -> bool:
    """软删除单个附件（标记 is_deleted=True，不删除物理文件）。

    Args:
        db: 异步数据库会话。
        attachment_id: ProgressLogAttachment 的 ID。

    Returns:
        True 表示删除成功，False 表示记录不存在。
    """
    result = await db.execute(
        select(ProgressLogAttachment).where(
            ProgressLogAttachment.id == attachment_id,
            ProgressLogAttachment.is_deleted == False,  # noqa: E712
        )
    )
    att = result.scalar_one_or_none()
    if att is None:
        return False
    att.is_deleted = True
    await db.flush()
    return True


async def get_attachment(
    db: AsyncSession, attachment_id: int
) -> ProgressLogAttachment | None:
    """根据 ID 查询单个附件。

    Args:
        db: 异步数据库会话。
        attachment_id: 附件 ID。

    Returns:
        ProgressLogAttachment 实例或 None。
    """
    result = await db.execute(
        select(ProgressLogAttachment).where(
            ProgressLogAttachment.id == attachment_id,
            ProgressLogAttachment.is_deleted == False,  # noqa: E712
        )
    )
    return result.scalar_one_or_none()


async def reorder_attachments(
    db: AsyncSession, log_id: int, items: list[AttachmentReorderItem]
) -> None:
    """批量更新同一日志内附件的 sort_order（单条 CASE WHEN SQL）。

    Args:
        db: 异步数据库会话。
        log_id: 进度日志 ID（用于安全校验，确保只更新该日志的附件）。
        items: 包含 id 和新 sort_order 的列表。
    """
    if not items:
        return
    await db.execute(
        update(ProgressLogAttachment)
        .where(
            ProgressLogAttachment.id.in_([i.id for i in items]),
            ProgressLogAttachment.log_id == log_id,
        )
        .values(
            sort_order=case(
                {i.id: i.sort_order for i in items},
                value=ProgressLogAttachment.id,
            )
        )
    )
    await db.flush()
    await db.commit()


async def get_weekly_report_data(
    db: AsyncSession,
    visible_todo_ids: list[int] | None = None,
) -> dict:
    """查询本周报告所需数据。

    进行中任务始终保留；已完成任务除任务本身在本周完成外，任一主/子
    进度日志在本周创建或完成时也应纳入周报，确保周内进度不会遗漏。

    Args:
        db: 异步数据库会话。

    Returns:
        包含 week_start、week_end、active 列表、completed 列表的字典。
    """
    today = datetime.now().date()
    week_start = today - timedelta(days=today.weekday())
    week_end = week_start + timedelta(days=6)

    week_start_at = datetime.combine(week_start, datetime.min.time())
    week_end_at = datetime.combine(week_end, datetime.max.time())

    visibility_filter = (
        Todo.id.in_(visible_todo_ids)
        if visible_todo_ids is not None
        else None
    )

    # 进行中任务
    active_result = await db.execute(
        select(Todo)
        .where(
            Todo.status == "active",
            Todo.completed == False,  # noqa: E712
            *([visibility_filter] if visibility_filter is not None else []),
        )
        .options(
            selectinload(Todo.progress_logs).selectinload(ProgressLog.attachments),
            selectinload(Todo.progress_logs).selectinload(ProgressLog.children).selectinload(ProgressLog.attachments),
            selectinload(Todo.work_type),
        )
    )
    active_todos = list(active_result.scalars().all())

    # 本周已完成任务。除任务完成时间外，进度日志的创建/完成时间也是
    # 周报归属依据；子日志与主日志共用 todo_id，因此可一次覆盖两层日志。
    progress_log_in_week = (
        select(ProgressLog.id)
        .where(
            ProgressLog.todo_id == Todo.id,
            or_(
                ProgressLog.created_at.between(week_start_at, week_end_at),
                ProgressLog.completed_at.between(week_start_at, week_end_at),
            ),
        )
        .exists()
    )
    completed_result = await db.execute(
        select(Todo)
        .where(
            Todo.completed == True,  # noqa: E712
            or_(
                Todo.completed_at.between(week_start_at, week_end_at),
                progress_log_in_week,
            ),
            *([visibility_filter] if visibility_filter is not None else []),
        )
        .options(
            selectinload(Todo.progress_logs).selectinload(ProgressLog.attachments),
            selectinload(Todo.progress_logs).selectinload(ProgressLog.children).selectinload(ProgressLog.attachments),
            selectinload(Todo.work_type),
        )
    )
    completed_todos = list(completed_result.scalars().all())

    def _serialize_progress_log(log: ProgressLog) -> dict:
        """序列化主日志及其一层子日志，保持周报接口与任务接口一致。"""
        return {
            "id": log.id,
            "todo_id": log.todo_id,
            "parent_id": log.parent_id,
            "content": log.content,
            "is_completed": log.is_completed,
            "completed_at": log.completed_at,
            "is_reminded": log.is_reminded,
            "created_at": log.created_at,
            "updated_at": log.updated_at,
            "attachments": [],
            "children": [
                {
                    "id": child.id,
                    "todo_id": child.todo_id,
                    "parent_id": child.parent_id,
                    "content": child.content,
                    "is_completed": child.is_completed,
                    "completed_at": child.completed_at,
                    "is_reminded": child.is_reminded,
                    "created_at": child.created_at,
                    "updated_at": child.updated_at,
                    "attachments": [],
                }
                for child in log.children
            ],
        }

    def _to_item(t: Todo, include_completed_at: bool = False) -> dict:
        """将 Todo ORM 对象转换为周报条目字典。"""
        item: dict = {
            "id": t.id,
            "text": t.text,
            "week_day": t.week_day,
            "week_day_label": WEEK_DAYS[t.week_day] if t.week_day else "持续跟进",
            "work_type_name": t.work_type.name if t.work_type else None,
            "started_at": t.started_at,
            "progress_logs": [_serialize_progress_log(log) for log in t.progress_logs],
        }
        if include_completed_at:
            item["completed_at"] = t.completed_at
        else:
            item["completed_at"] = None
        return item

    return {
        "week_start": str(week_start),
        "week_end": str(week_end),
        "active": [_to_item(t) for t in active_todos],
        "completed": [_to_item(t, include_completed_at=True) for t in completed_todos],
    }
