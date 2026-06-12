"""数据库 CRUD 操作层，封装所有数据库读写逻辑，不含 HTTP 耦合。"""

from datetime import datetime, timedelta

from sqlalchemy import case, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.models.todo import ProgressLog, Todo
from backend.schemas.todo import (
    ProgressLogCreate,
    ProgressLogUpdate,
    ReorderItem,
    TodoCreate,
    TodoUpdate,
)

WEEK_DAYS = ["", "周一", "周二", "周三", "周四", "周五", "周六", "周日", "持续跟进"]


# ===== Todo CRUD =====

async def get_all_todos(db: AsyncSession) -> list[Todo]:
    """查询所有待办事项，含进度日志，按优先级和创建时间升序。

    Args:
        db: 异步数据库会话。

    Returns:
        Todo 列表。
    """
    result = await db.execute(
        select(Todo)
        .options(selectinload(Todo.progress_logs))
        .order_by(Todo.priority.asc(), Todo.created_at.asc())
    )
    return list(result.scalars().all())


async def create_todo(db: AsyncSession, data: TodoCreate) -> Todo:
    """创建新待办事项。

    Args:
        db: 异步数据库会话。
        data: 创建请求数据。

    Returns:
        新创建的 Todo 实例。
    """
    todo = Todo(text=data.text.strip(), status="pending")
    db.add(todo)
    await db.flush()
    await db.refresh(todo, ["progress_logs"])
    return todo


async def update_todo(db: AsyncSession, todo_id: int, data: TodoUpdate) -> Todo | None:
    """更新待办事项字段。

    Args:
        db: 异步数据库会话。
        todo_id: 待更新的 Todo ID。
        data: 更新请求数据（仅更新非 None 字段）。

    Returns:
        更新后的 Todo 实例，不存在则返回 None。
    """
    result = await db.execute(
        select(Todo).where(Todo.id == todo_id).options(selectinload(Todo.progress_logs))
    )
    todo = result.scalar_one_or_none()
    if todo is None:
        return None

    update_data = data.model_dump(exclude_none=True)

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
        if update_data["status"] == "active" and todo.started_at is None:
            todo.started_at = datetime.now()

    if "priority" in update_data:
        todo.priority = update_data["priority"]

    await db.flush()
    return todo


async def delete_todo(db: AsyncSession, todo_id: int) -> bool:
    """删除待办事项（级联删除进度日志）。

    Args:
        db: 异步数据库会话。
        todo_id: 要删除的 Todo ID。

    Returns:
        删除成功返回 True，不存在返回 False。
    """
    result = await db.execute(select(Todo).where(Todo.id == todo_id))
    todo = result.scalar_one_or_none()
    if todo is None:
        return False
    await db.delete(todo)
    await db.flush()
    return True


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


# ===== ProgressLog CRUD =====

async def add_progress_log(
    db: AsyncSession, todo_id: int, data: ProgressLogCreate
) -> ProgressLog | None:
    """为指定 Todo 添加进度日志。

    Args:
        db: 异步数据库会话。
        todo_id: 关联的 Todo ID。
        data: 进度日志创建数据。

    Returns:
        新创建的 ProgressLog 实例，Todo 不存在则返回 None。
    """
    todo_exists = await db.execute(select(Todo.id).where(Todo.id == todo_id))
    if todo_exists.scalar_one_or_none() is None:
        return None

    log = ProgressLog(todo_id=todo_id, content=data.content.strip())
    db.add(log)
    await db.flush()
    await db.refresh(log)
    return log


async def update_progress_log(
    db: AsyncSession, log_id: int, data: ProgressLogUpdate
) -> ProgressLog | None:
    """更新指定进度日志内容。

    Args:
        db: 异步数据库会话。
        log_id: 要更新的 ProgressLog ID。
        data: 更新数据。

    Returns:
        更新后的 ProgressLog 实例，不存在则返回 None。
    """
    result = await db.execute(select(ProgressLog).where(ProgressLog.id == log_id))
    log = result.scalar_one_or_none()
    if log is None:
        return None
    log.content = data.content.strip()
    log.updated_at = datetime.now()
    await db.flush()
    await db.refresh(log)
    return log




async def get_weekly_report_data(db: AsyncSession) -> dict:
    """查询本周报告所需数据（进行中 + 本周已完成任务及其进度日志）。

    Args:
        db: 异步数据库会话。

    Returns:
        包含 week_start、week_end、active 列表、completed 列表的字典。
    """
    today = datetime.now().date()
    week_start = today - timedelta(days=today.weekday())
    week_end = week_start + timedelta(days=6)

    # 进行中任务
    active_result = await db.execute(
        select(Todo)
        .where(Todo.status == "active", Todo.completed == False)  # noqa: E712
        .options(selectinload(Todo.progress_logs))
    )
    active_todos = list(active_result.scalars().all())

    # 本周已完成任务
    completed_result = await db.execute(
        select(Todo)
        .where(
            Todo.completed == True,  # noqa: E712
            Todo.completed_at >= datetime.combine(week_start, datetime.min.time()),
            Todo.completed_at <= datetime.combine(week_end, datetime.max.time()),
        )
        .options(selectinload(Todo.progress_logs))
    )
    completed_todos = list(completed_result.scalars().all())

    def _to_item(t: Todo, include_completed_at: bool = False) -> dict:
        """将 Todo ORM 对象转换为周报条目字典。"""
        item: dict = {
            "id": t.id,
            "text": t.text,
            "week_day": t.week_day,
            "week_day_label": WEEK_DAYS[t.week_day] if t.week_day else "持续跟进",
            "started_at": t.started_at,
            "progress_logs": [
                {"id": l.id, "todo_id": l.todo_id, "content": l.content, "created_at": l.created_at}
                for l in t.progress_logs
            ],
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
