"""Todos API 路由，遵循 RESTful 规范，使用 async/await + 依赖注入。"""

import asyncio
import logging
import mimetypes
import os
import tempfile
from pathlib import Path
from typing import Annotated
from urllib.parse import quote

import httpx
from fastapi import APIRouter, Depends, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse, HTMLResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.access import check_todo_access, get_visible_todo_ids
from backend.core.config import settings
from backend.core.database import get_db
from backend.core.deps import get_current_user
from backend.core.uploads import read_validated_uploads, ensure_upload_path
from backend.services.spreadsheet_preview import SpreadsheetPreviewTooLarge, preview_spreadsheet
from backend.core.exceptions import VersionConflictError
from backend.crud import permission as permission_crud
from backend.crud import todo as crud
from backend.crud import work_type as work_type_crud
from backend.models.todo import ProgressLog, Todo
from backend.models.user import User
from backend.schemas.todo import (
    APIResponse,
    AssigneeUpdate,
    AttachmentReorderItem,
    AttachmentResponse,
    ProgressLogCreate,
    ProgressLogReminderUpdate,
    ProgressLogResponse,
    ProgressLogUpdate,
    ReorderItem,
    TodoCreate,
    TodoResponse,
    TodoUpdate,
    UserBrief,
    WeeklyReportResponse,
    WeeklySummaryRequest,
    WeeklySummaryResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/todos",
    tags=["待办事项"],
    dependencies=[Depends(get_current_user)],
)

DbDep = Annotated[AsyncSession, Depends(get_db)]
_DOC_CONVERSION_SEMAPHORE = asyncio.Semaphore(settings.max_conversion_concurrency)
_AI_SUMMARY_TIMEOUT_SECONDS = 90


async def _can_manage_work_type(db: AsyncSession, todo: Todo, current_user: User) -> bool:
    """管理员或本部门负责人可调整任务工作类型。"""
    if current_user.is_admin:
        return True
    is_dept_mgr = await permission_crud.user_has_permission(db, current_user.id, "todo:view_dept")
    return bool(is_dept_mgr and todo.org_id == current_user.org_id)


async def _ensure_active_work_type(db: AsyncSession, work_type_id: int | None) -> None:
    """校验工作类型存在且启用；空值表示未分类。"""
    if work_type_id is None:
        return
    work_type = await work_type_crud.get_work_type(db, work_type_id)
    if work_type is None or not work_type.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="工作类型不存在或已停用")

async def _ensure_log(db: AsyncSession, todo_id: int, log_id: int) -> None:
    """校验进度日志存在且属于指定任务。

    Args:
        db: 异步数据库会话。
        todo_id: 任务 ID。
        log_id: 进度日志 ID。

    Raises:
        HTTPException: 日志不存在时抛出 404。
    """
    result = await db.execute(
        select(ProgressLog.id).where(
            ProgressLog.id == log_id,
            ProgressLog.todo_id == todo_id,
        )
    )
    if result.scalar_one_or_none() is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"进度日志 {log_id} 不存在",
        )


@router.get(
    "",
    response_model=list[TodoResponse],
    summary="获取待办事项",
    description="根据当前用户角色返回可见的待办事项列表，含进度日志，按优先级和创建时间排序。",
)
async def get_todos(
    db: DbDep,
    current_user: User = Depends(get_current_user),
) -> list[TodoResponse]:
    """根据权限查询待办事项。

    - 管理员：全部任务
    - 部门管理者：本部门所有任务
    - 负责人：仅自己负责的任务
    """
    if current_user.is_admin:
        # 管理员看全部
        todos = await crud.get_all_todos(db)
    else:
        is_dept_mgr = await permission_crud.user_has_permission(
            db, current_user.id, "todo:view_dept"
        )
        if is_dept_mgr:
            # 部门管理者：本部门所有任务
            todos = await crud.get_all_todos(db, org_id=current_user.org_id)
        else:
            # 普通成员：仅自己负责的任务
            todos = await crud.get_todos_by_assignee(db, current_user.id)
    return todos


@router.post(
    "",
    response_model=TodoResponse,
    status_code=status.HTTP_201_CREATED,
    summary="创建待办事项",
    description="创建新的待办事项，初始状态为 pending。自动将当前用户设为创建人和负责人。",
)
async def create_todo(
    data: TodoCreate,
    db: DbDep,
    current_user: User = Depends(get_current_user),
) -> TodoResponse:
    """创建新待办事项。"""
    if data.work_type_id is not None:
        if not current_user.is_admin:
            is_dept_mgr = await permission_crud.user_has_permission(db, current_user.id, "todo:view_dept")
            if not is_dept_mgr:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="您没有权限设置工作类型")
        await _ensure_active_work_type(db, data.work_type_id)
    return await crud.create_todo(db, data, current_user=current_user)


@router.put(
    "/{todo_id}",
    response_model=TodoResponse,
    summary="更新待办事项",
    description="按字段部分更新待办事项，未传字段保持不变。支持乐观锁（传入 expected_version）。",
    responses={
        403: {"model": APIResponse},
        404: {"model": APIResponse},
        409: {"model": APIResponse},
    },
)
async def update_todo(
    todo_id: int,
    data: TodoUpdate,
    db: DbDep,
    current_user: User = Depends(get_current_user),
) -> TodoResponse:
    """更新指定待办事项，返回更新后的完整对象。"""
    # 权限检查
    todo = await crud.get_todo_with_assignees(db, todo_id)
    if todo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"待办事项 {todo_id} 不存在",
        )

    if "work_type_id" in data.model_fields_set:
        if not await _can_manage_work_type(db, todo, current_user):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="您没有权限调整工作类型")
        await _ensure_active_work_type(db, data.work_type_id)

    # 修改任务名称需要更高权限
    if data.text is not None:
        has_perm = await permission_crud.user_has_permission(
            db, current_user.id, "todo:edit_text"
        )
        if not has_perm and not current_user.is_admin:
            # 即使是部门管理者也需要单独检查，因为 check_todo_access 对 dept_mgr 返回 True
            # 但 text 修改需要 todo:edit_text 权限
            is_dept_mgr = await permission_crud.user_has_permission(
                db, current_user.id, "todo:view_dept"
            )
            if not (is_dept_mgr and todo.org_id == current_user.org_id):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="您没有修改任务名称的权限，仅管理员和部门负责人可修改",
                )
    else:
        # 非名称字段，检查普通编辑权限
        if not await check_todo_access(db, todo, current_user, "edit_other"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="您没有权限执行此操作",
            )

    try:
        updated = await crud.update_todo(db, todo_id, data)
    except VersionConflictError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": e.message,
                "current_data": TodoResponse.model_validate(e.current).model_dump(mode="json"),
            },
        ) from e

    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"待办事项 {todo_id} 不存在",
        )
    return updated


@router.delete(
    "/{todo_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="删除待办事项",
    description="删除指定待办事项及其所有进度日志。",
    responses={404: {"model": APIResponse}},
)
async def delete_todo(
    todo_id: int,
    db: DbDep,
    current_user: User = Depends(get_current_user),
) -> None:
    """删除指定待办事项。仅管理员和部门管理者可操作。"""
    todo = await crud.get_todo_with_assignees(db, todo_id)
    if todo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"待办事项 {todo_id} 不存在",
        )
    if not await check_todo_access(db, todo, current_user, "delete"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="您没有权限删除此任务",
        )
    deleted = await crud.delete_todo(db, todo_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"待办事项 {todo_id} 不存在",
        )


@router.post(
    "/reorder",
    response_model=APIResponse,
    summary="批量更新排序优先级",
    description="根据拖拽结果批量更新待办事项的 priority 字段。",
)
async def reorder_todos(items: list[ReorderItem], db: DbDep) -> APIResponse:
    """批量更新任务优先级。"""
    await crud.reorder_todos(db, items)
    return APIResponse(success=True, message="排序已保存")


@router.put(
    "/{todo_id}/assignees",
    response_model=TodoResponse,
    summary="设置任务负责人",
    description="设置指定任务的负责人列表（全量替换）。仅管理员和部门负责人可操作。",
    responses={403: {"model": APIResponse}, 404: {"model": APIResponse}},
)
async def set_assignees(
    todo_id: int,
    data: AssigneeUpdate,
    db: DbDep,
    current_user: User = Depends(get_current_user),
) -> TodoResponse:
    """设置任务的负责人列表，候选人严格限制在任务所属部门。"""
    todo = await crud.get_todo_with_assignees(db, todo_id)
    if todo is None:
        raise HTTPException(status_code=404, detail=f"待办事项 {todo_id} 不存在")

    if not current_user.is_admin:
        can_manage = (
            await permission_crud.user_has_permission(db, current_user.id, "todo:view_dept")
            or await permission_crud.user_has_permission(
                db, current_user.id, "todo:manage_assignees"
            )
        )
        if not can_manage or todo.org_id != current_user.org_id:
            raise HTTPException(status_code=403, detail="您没有权限修改任务负责人")

    if todo.org_id is None and data.user_ids:
        raise HTTPException(status_code=400, detail="任务未归属部门，无法选择负责人")

    try:
        updated = await crud.set_assignees(
            db, todo_id, data.user_ids, org_id=todo.org_id
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

    if updated is None:
        raise HTTPException(status_code=404, detail=f"待办事项 {todo_id} 不存在")
    return updated


@router.get(
    "/{todo_id}/department-members",
    response_model=list[UserBrief],
    summary="获取任务所属部门成员",
    description="返回任务所属部门的活跃成员，用于多选负责人。",
)
async def get_department_members(
    todo_id: int,
    db: DbDep,
    current_user: User = Depends(get_current_user),
) -> list[UserBrief]:
    todo = await crud.get_todo_with_assignees(db, todo_id)
    if todo is None:
        raise HTTPException(status_code=404, detail=f"待办事项 {todo_id} 不存在")

    if not current_user.is_admin:
        can_manage = (
            await permission_crud.user_has_permission(db, current_user.id, "todo:view_dept")
            or await permission_crud.user_has_permission(
                db, current_user.id, "todo:manage_assignees"
            )
        )
        if not can_manage or todo.org_id != current_user.org_id:
            raise HTTPException(status_code=403, detail="您没有权限选择任务负责人")

    if todo.org_id is None:
        return []
    return await crud.get_department_members(db, todo.org_id)


@router.put(
    "/{todo_id}/return-to-pending",
    response_model=TodoResponse,
    summary="退回待实施",
    description="管理员或部门负责人可将未填写进度日志的任务退回待实施。",
)
async def return_to_pending(
    todo_id: int,
    db: DbDep,
    current_user: User = Depends(get_current_user),
) -> TodoResponse:
    todo = await crud.get_todo_with_assignees(db, todo_id)
    if todo is None:
        raise HTTPException(status_code=404, detail=f"待办事项 {todo_id} 不存在")

    if not current_user.is_admin:
        is_dept_mgr = await permission_crud.user_has_permission(
            db, current_user.id, "todo:view_dept"
        )
        if not is_dept_mgr or todo.org_id != current_user.org_id:
            raise HTTPException(status_code=403, detail="您没有权限退回该任务")

    if todo.status != "active":
        raise HTTPException(status_code=400, detail="只有进行中的任务可以退回")
    try:
        return await crud.return_todo_to_pending(db, todo)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

@router.post(
    "/{todo_id}/progress",
    response_model=ProgressLogResponse,
    status_code=status.HTTP_201_CREATED,
    summary="添加任务进度日志",
    description="为指定待办事项新增一条进度日志，可同时上传多个附件。",
    responses={404: {"model": APIResponse}},
)
async def add_progress(
    todo_id: int,
    db: DbDep,
    current_user: User = Depends(get_current_user),
    content: str = Form(..., description="进度内容"),
    parent_id: int | None = Form(None, description="父进度日志 ID；空表示主日志"),
    files: list[UploadFile] = [],
) -> ProgressLogResponse:
    """为指定 Todo 添加进度日志，可附上传多个文件。"""
    # 权限检查：继承任务访问权限
    todo = await crud.get_todo_with_assignees(db, todo_id)
    if todo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"待办事项 {todo_id} 不存在",
        )
    if not await check_todo_access(db, todo, current_user, "edit_progress"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="您没有权限为此任务记录进展",
        )

    file_list = await read_validated_uploads(files)
    try:
        log = await crud.add_progress_log(
            db, todo_id, ProgressLogCreate(content=content, parent_id=parent_id),
            files=file_list if file_list else None,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    if log is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"待办事项 {todo_id} 不存在",
        )
    return log


@router.post(
    "/{todo_id}/progress/{log_id}/complete",
    response_model=ProgressLogResponse,
    summary="完成任务进度日志",
    description="将指定进度日志标记为完成；主日志需先完成全部子日志。",
)
async def complete_progress(
    todo_id: int,
    log_id: int,
    db: DbDep,
    current_user: User = Depends(get_current_user),
) -> ProgressLogResponse:
    todo = await crud.get_todo_with_assignees(db, todo_id)
    if todo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"待办事项 {todo_id} 不存在")
    if not await check_todo_access(db, todo, current_user, "edit_progress"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="您没有权限完成此任务的进度日志")
    try:
        log = await crud.complete_progress_log(db, todo_id, log_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    if log is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"进度日志 {log_id} 不存在")
    return log


@router.post(
    "/{todo_id}/progress/{log_id}/reopen",
    response_model=ProgressLogResponse,
    summary="恢复任务进度日志",
    description="将已完成进度日志恢复为未完成；恢复子日志时同步恢复主日志。",
)
async def reopen_progress(
    todo_id: int,
    log_id: int,
    db: DbDep,
    current_user: User = Depends(get_current_user),
) -> ProgressLogResponse:
    todo = await crud.get_todo_with_assignees(db, todo_id)
    if todo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"待办事项 {todo_id} 不存在")
    if not await check_todo_access(db, todo, current_user, "edit_progress"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="您没有权限恢复此任务的进度日志")
    log = await crud.reopen_progress_log(db, todo_id, log_id)
    if log is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"进度日志 {log_id} 不存在")
    return log


@router.patch(
    "/{todo_id}/progress/{log_id}/reminder",
    response_model=ProgressLogResponse,
    summary="设置进度日志提醒",
    description="标记或取消标记一条主进度日志或子进度日志的视觉提醒。",
)
async def set_progress_reminder(
    todo_id: int,
    log_id: int,
    payload: ProgressLogReminderUpdate,
    db: DbDep,
    current_user: User = Depends(get_current_user),
) -> ProgressLogResponse:
    """设置日志提醒状态，沿用任务进度编辑权限。"""
    todo = await crud.get_todo_with_assignees(db, todo_id)
    if todo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"待办事项 {todo_id} 不存在")
    if not await check_todo_access(db, todo, current_user, "edit_progress"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="您没有权限设置此进度日志提醒")
    log = await crud.set_progress_log_reminder(db, todo_id, log_id, payload.is_reminded)
    if log is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"进度日志 {log_id} 不存在")
    return log


@router.put(
    "/{todo_id}/progress/{log_id}",
    response_model=ProgressLogResponse,
    summary="更新任务进度日志",
    description="修改指定进度日志的内容，可同时追加新附件。",
    responses={404: {"model": APIResponse}},
)
async def update_progress(
    todo_id: int,
    log_id: int,
    db: DbDep,
    current_user: User = Depends(get_current_user),
    content: str = Form(..., description="进度内容"),
    files: list[UploadFile] = [],
) -> ProgressLogResponse:
    """更新指定进度日志，可追加多个新附件。"""
    # 权限检查：继承任务访问权限
    todo = await crud.get_todo_with_assignees(db, todo_id)
    if todo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"待办事项 {todo_id} 不存在",
        )
    if not await check_todo_access(db, todo, current_user, "edit_progress"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="您没有权限编辑此任务的进度日志",
        )
    await _ensure_log(db, todo_id, log_id)

    file_list = await read_validated_uploads(files)
    try:
        log = await crud.update_progress_log(
            db, log_id, ProgressLogUpdate(content=content),
            new_files=file_list if file_list else None,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    if log is None or log.todo_id != todo_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"进度日志 {log_id} 不存在",
        )
    return log


@router.delete(
    "/{todo_id}/progress/{log_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="删除子进度日志",
    description="删除指定子进度日志及其附件记录；主进度日志不可通过此接口删除。",
    responses={404: {"model": APIResponse}, 400: {"model": APIResponse}},
)
async def delete_child_progress(
    todo_id: int,
    log_id: int,
    db: DbDep,
    current_user: User = Depends(get_current_user),
) -> None:
    """删除子进度日志，权限规则与编辑进度日志一致。"""
    todo = await crud.get_todo_with_assignees(db, todo_id)
    if todo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"待办事项 {todo_id} 不存在")
    if not await check_todo_access(db, todo, current_user, "edit_progress"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="您没有权限删除此任务的子进度日志")
    deleted = await crud.delete_child_progress_log(db, todo_id, log_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"子进度日志 {log_id} 不存在或不是可删除的子进度日志",
        )


@router.delete(
    "/{todo_id}/progress/{log_id}/attachments/{attachment_id}",
    response_model=APIResponse,
    summary="删除单个附件",
    description="软删除指定附件（标记为已删除，不删除物理文件，前端不再显示）。",
    responses={404: {"model": APIResponse}},
)
async def delete_attachment(
    todo_id: int, log_id: int, attachment_id: int, db: DbDep,
    current_user: User = Depends(get_current_user),
) -> APIResponse:
    """删除单个附件。"""
    # 权限检查：继承任务访问权限
    todo = await crud.get_todo_with_assignees(db, todo_id)
    if todo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"待办事项 {todo_id} 不存在",
        )
    if not await check_todo_access(db, todo, current_user, "edit_other"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="您没有权限删除此附件",
        )
    att = await crud.get_attachment(db, attachment_id)
    if att is None or att.log_id != log_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"附件 {attachment_id} 不存在",
        )
    await _ensure_log(db, todo_id, log_id)
    deleted = await crud.delete_progress_log_attachment(db, attachment_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"附件 {attachment_id} 不存在",
        )
    return APIResponse(success=True, message="附件已删除")


@router.post(
    "/{todo_id}/progress/{log_id}/attachments/reorder",
    response_model=APIResponse,
    summary="附件拖拽排序",
    description="批量更新同一进度日志内附件的 sort_order 字段。",
)
async def reorder_attachments(
    todo_id: int,
    log_id: int,
    items: list[AttachmentReorderItem],
    db: DbDep,
    current_user: User = Depends(get_current_user),
) -> APIResponse:
    """批量更新附件排序。"""
    todo = await crud.get_todo_with_assignees(db, todo_id)
    if todo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="任务不存在")
    if not await check_todo_access(db, todo, current_user, "edit_other"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权调整附件排序")
    await _ensure_log(db, todo_id, log_id)
    await crud.reorder_attachments(db, log_id, items)
    return APIResponse(success=True, message="附件排序已保存")


@router.get(
    "/{todo_id}/progress/{log_id}/attachments/{attachment_id}",
    summary="下载/预览附件",
    description="下载或内联预览指定附件。",
    responses={404: {"model": APIResponse}},
)
async def get_attachment(
    todo_id: int,
    log_id: int,
    attachment_id: int,
    db: DbDep,
    current_user: User = Depends(get_current_user),
    inline: bool = False,
) -> FileResponse:
    """返回附件文件，inline=True 时尝试浏览器内联预览。"""
    # 权限检查：继承任务访问权限
    todo = await crud.get_todo_with_assignees(db, todo_id)
    if todo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="任务不存在")
    if not await check_todo_access(db, todo, current_user, "view"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权访问此附件")

    att = await crud.get_attachment(db, attachment_id)
    if att is None or att.log_id != log_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="附件不存在")
    await _ensure_log(db, todo_id, log_id)
    file_path = ensure_upload_path(att.file_path)
    if not file_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="附件文件已丢失")
    mime_type, _ = mimetypes.guess_type(str(file_path))
    mime_type = mime_type or "application/octet-stream"
    inline_types = {"application/pdf", "image/png", "image/jpeg", "image/gif", "image/webp"}
    disposition = "inline" if (inline and mime_type in inline_types) else "attachment"
    display_name = att.file_name
    # RFC 5987 编码，支持中文文件名（filename* 优先，filename 属于 fallback）
    encoded_name = quote(display_name, safe='')
    safe_ascii = display_name.encode('ascii', errors='replace').decode('ascii')
    content_disposition = (
        f"{disposition}; filename=\"{safe_ascii}\"; filename*=UTF-8''{encoded_name}"
    )
    return FileResponse(
        path=str(file_path),
        media_type=mime_type,
        filename=display_name,
        headers={"Content-Disposition": content_disposition},
    )


def _convert_doc_to_html(file_path: str) -> str:
    """Convert a legacy DOC file to self-contained HTML with LibreOffice.

    LibreOffice runs headlessly with a temporary profile, so conversion works in
    service sessions where desktop Word COM automation is unavailable. Images
    created alongside the HTML are inlined to keep the preview self-contained.
    """
    import base64
    import re
    import subprocess

    converter = Path(r"C:\Program Files\LibreOffice\program\soffice.com")
    if not converter.is_file():
        raise RuntimeError("LibreOffice converter is unavailable")

    source_path = Path(file_path).resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="todo_doc_preview_") as temp_dir:
        temp_root = Path(temp_dir)
        output_dir = temp_root / "output"
        profile_dir = temp_root / "profile"
        output_dir.mkdir()
        profile_dir.mkdir()
        profile_uri = profile_dir.as_uri()
        command = [
            str(converter),
            f"-env:UserInstallation={profile_uri}",
            "--headless",
            "--nologo",
            "--nodefault",
            "--nolockcheck",
            "--norestore",
            "--convert-to",
            "html:HTML",
            "--outdir",
            str(output_dir),
            str(source_path),
        ]
        result = subprocess.run(
            command,
            capture_output=True,
            check=False,
            timeout=60,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        html_files = list(output_dir.glob("*.html"))
        if result.returncode != 0 or not html_files:
            raise RuntimeError("LibreOffice could not convert the DOC file")

        html_path = html_files[0]
        html = html_path.read_text(encoding="utf-8", errors="replace")

        def inline_generated_image(match: re.Match[str]) -> str:
            source = match.group(1)
            image_path = (output_dir / source).resolve()
            try:
                image_path.relative_to(output_dir.resolve())
            except ValueError:
                return match.group(0)
            if not image_path.is_file():
                return match.group(0)
            mime_type, _ = mimetypes.guess_type(str(image_path))
            if not mime_type or not mime_type.startswith("image/"):
                return match.group(0)
            encoded = base64.b64encode(image_path.read_bytes()).decode("ascii")
            return f'src="data:{mime_type};base64,{encoded}"'

        return re.sub(r'src=["\']([^"\']+)["\']', inline_generated_image, html)

@router.get(
    "/{todo_id}/progress/{log_id}/attachments/{attachment_id}/doc-html",
    summary="预览 .doc 文件（转换为 HTML）",
    description="将 .doc 文件通过 Word COM 转换为 HTML，用于前端在线预览。",
    responses={404: {"model": APIResponse}, 400: {"model": APIResponse}},
)
async def preview_doc_as_html(
    todo_id: int,
    log_id: int,
    attachment_id: int,
    db: DbDep,
    current_user: User = Depends(get_current_user),
) -> HTMLResponse:
    """将 .doc 文件转换为 HTML 返回。"""
    todo = await crud.get_todo_with_assignees(db, todo_id)
    if todo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="任务不存在")
    if not await check_todo_access(db, todo, current_user, "view"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权访问此附件")
    att = await crud.get_attachment(db, attachment_id)
    if att is None or att.log_id != log_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="附件不存在"
        )
    await _ensure_log(db, todo_id, log_id)
    file_path = ensure_upload_path(att.file_path)
    if not file_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="附件文件已丢失"
        )
    if not att.file_name.lower().endswith(".doc"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="仅支持 .doc 格式"
        )
    try:
        async with _DOC_CONVERSION_SEMAPHORE:
            html = await asyncio.to_thread(_convert_doc_to_html, str(file_path))
        return HTMLResponse(content=html)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="内部处理失败",
        ) from e


def _extract_excel_images(file_path: str) -> dict:
    """从 xlsx 提取图片及其位置信息。

    支持两种定位方式：
    1. WPS DISPIMG 公式（通过 cellimages.xml 映射 ID 到 media）
    2. 标准 Excel drawing 锗点（通过 drawing XML 获取行列）

    Args:
        file_path: xlsx 文件绝对路径。

    Returns:
        {"sheetImages": {"0": [{name, dataUrl, row, col}]}, "unplaced": [...]}
    """
    import base64
    import re
    import xml.etree.ElementTree as ET
    import zipfile
    from io import BytesIO

    from PIL import Image

    img_exts = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp', '.emf', '.wmf'}
    mime_map = {
        '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
        '.gif': 'image/gif', '.webp': 'image/webp', '.bmp': 'image/bmp',
    }
    R_NS = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
    sheet_images: dict[int, list[dict]] = {}
    unplaced: list[dict] = []
    placed_paths: set[str] = set()

    def to_data_url(raw: bytes, ext: str) -> str | None:
        """转换为 base64 dataUrl，EMF/WMF 转 PNG。"""
        if ext in ('.emf', '.wmf'):
            try:
                img = Image.open(BytesIO(raw))
                buf = BytesIO()
                img.save(buf, format='PNG')
                raw = buf.getvalue()
                ext = '.png'
            except Exception:
                return None
        mime = mime_map.get(ext, 'image/png')
        return f'data:{mime};base64,{base64.b64encode(raw).decode()}'

    def col_letters_to_idx(letters: str) -> int:
        """A→0, B→1, Z→25, AA→26。"""
        n = 0
        for ch in letters:
            n = n * 26 + (ord(ch) - ord('A') + 1)
        return n - 1

    with zipfile.ZipFile(file_path, 'r') as zf:
        all_files = zf.namelist()

        # === 1. WPS DISPIMG: cellimages.xml 映射 ID → media 路径 ===
        dispimg_id_to_media: dict[str, str] = {}
        if 'xl/cellimages.xml' in all_files:
            rid_to_target: dict[str, str] = {}
            rels_path = 'xl/_rels/cellimages.xml.rels'
            if rels_path in all_files:
                rels_tree = ET.fromstring(zf.read(rels_path))
                for rel in rels_tree:
                    rid = rel.get('Id', '')
                    target = rel.get('Target', '')
                    if rid and target:
                        if not target.startswith('xl/'):
                            target = 'xl/' + target
                        rid_to_target[rid] = target
            ci_tree = ET.fromstring(zf.read('xl/cellimages.xml'))
            # 遍历 cellImage 元素，在每个元素内同时查找 cNvPr(name) 和 blip(embed)
            for cell_image in ci_tree.iter():
                if not cell_image.tag.endswith('cellImage'):
                    continue
                dispimg_id = None
                embed = None
                for sub in cell_image.iter():
                    if sub.tag.endswith('cNvPr'):
                        dispimg_id = sub.get('name', '')
                    elif sub.tag.endswith('blip'):
                        embed = sub.get(R_NS + 'embed')
                if dispimg_id and embed and embed in rid_to_target:
                    dispimg_id_to_media[dispimg_id] = rid_to_target[embed]

        # === 2. 解析 workbook.xml 获取正确的 sheet 顺序（与 xlsx.js 一致）===
        sheet_files: list[str] = []
        if 'xl/workbook.xml' in all_files and 'xl/_rels/workbook.xml.rels' in all_files:
            wb_rels_tree = ET.fromstring(zf.read('xl/_rels/workbook.xml.rels'))
            rid_to_sheet: dict[str, str] = {}
            for rel in wb_rels_tree:
                if 'worksheet' in rel.get('Type', ''):
                    rid = rel.get('Id', '')
                    target = rel.get('Target', '')
                    if not target.startswith('xl/'):
                        target = 'xl/' + target
                    rid_to_sheet[rid] = target
            wb_tree = ET.fromstring(zf.read('xl/workbook.xml'))
            for sheet_elem in wb_tree.iter():
                if not sheet_elem.tag.endswith('sheet'):
                    continue
                rid = sheet_elem.get(R_NS + 'id', '')
                sheet_path = rid_to_sheet.get(rid)
                if sheet_path and sheet_path in all_files:
                    sheet_files.append(sheet_path)
        if not sheet_files:
            sheet_files = sorted(
                f for f in all_files
                if re.match(r'xl/worksheets/sheet\d+\.xml$', f)
            )
        for sheet_idx, sheet_file in enumerate(sheet_files):
            sheet_tree = ET.fromstring(zf.read(sheet_file))
            for cell_elem in sheet_tree.iter():
                if not cell_elem.tag.endswith('c'):
                    continue
                cell_ref = cell_elem.get('r', '')
                if not cell_ref:
                    continue
                # 查找公式
                formula_text = ''
                for child in cell_elem:
                    if child.tag.endswith('f') and child.text:
                        formula_text = child.text
                        break
                if 'DISPIMG' not in formula_text:
                    continue
                match = re.search(r'DISPIMG\(["\']([^"\']+)', formula_text)
                if not match:
                    continue
                img_id = match.group(1)
                media_path = dispimg_id_to_media.get(img_id)
                if not media_path or media_path not in all_files:
                    continue
                raw = zf.read(media_path)
                ext = '.' + media_path.rsplit('.', 1)[-1].lower()
                data_url = to_data_url(raw, ext)
                if not data_url:
                    continue
                ref_match = re.match(r'([A-Z]+)(\d+)', cell_ref)
                if not ref_match:
                    continue
                row = int(ref_match.group(2)) - 1
                col = col_letters_to_idx(ref_match.group(1))
                sheet_images.setdefault(sheet_idx, []).append({
                    'name': media_path.rsplit('/', 1)[-1],
                    'dataUrl': data_url, 'row': row, 'col': col,
                })
                placed_paths.add(media_path)

        # === 3. 标准 drawing 锗点 ===
        for sheet_idx, sheet_file in enumerate(sheet_files):
            sheet_rels = sheet_file.replace(
                'xl/worksheets/', 'xl/worksheets/_rels/'
            ) + '.rels'
            if sheet_rels not in all_files:
                continue
            rels_tree = ET.fromstring(zf.read(sheet_rels))
            for rel in rels_tree:
                if 'drawing' not in rel.get('Type', ''):
                    continue
                target = rel.get('Target', '')
                dr_path = target if target.startswith('xl/') else 'xl/' + target
                if dr_path not in all_files:
                    continue
                # drawing rels
                dr_rels = dr_path.replace(
                    'xl/drawings/', 'xl/drawings/_rels/'
                ) + '.rels'
                rid_to_media: dict[str, str] = {}
                if dr_rels in all_files:
                    dr_rels_tree = ET.fromstring(zf.read(dr_rels))
                    for drel in dr_rels_tree:
                        if 'image' not in drel.get('Type', ''):
                            continue
                        rid = drel.get('Id', '')
                        tgt = drel.get('Target', '')
                        if tgt and not tgt.startswith('xl/'):
                            tgt = 'xl/' + tgt
                        rid_to_media[rid] = tgt
                # drawing XML
                dr_tree = ET.fromstring(zf.read(dr_path))
                for anchor in dr_tree:
                    if 'Anchor' not in anchor.tag:
                        continue
                    # 获取 from 位置
                    row = col = 0
                    for child in anchor:
                        if not child.tag.endswith('from'):
                            continue
                        for sub in child:
                            if sub.tag.endswith('col'):
                                col = int(sub.text or 0)
                            elif sub.tag.endswith('row'):
                                row = int(sub.text or 0)
                        break
                    # 获取 blip embed
                    embed = None
                    for sub in anchor.iter():
                        if sub.tag.endswith('blip'):
                            embed = sub.get(R_NS + 'embed')
                            break
                    if not embed or embed not in rid_to_media:
                        continue
                    media_path = rid_to_media[embed]
                    if media_path in placed_paths or media_path not in all_files:
                        continue
                    raw = zf.read(media_path)
                    ext = '.' + media_path.rsplit('.', 1)[-1].lower()
                    data_url = to_data_url(raw, ext)
                    if not data_url:
                        continue
                    sheet_images.setdefault(sheet_idx, []).append({
                        'name': media_path.rsplit('/', 1)[-1],
                        'dataUrl': data_url, 'row': row, 'col': col,
                    })
                    placed_paths.add(media_path)

        # === 4. 未定位的图片 ===
        for f in all_files:
            if not f.startswith('xl/media/') or zf.getinfo(f).is_dir():
                continue
            if f in placed_paths:
                continue
            ext = '.' + f.rsplit('.', 1)[-1].lower() if '.' in f else ''
            if ext not in img_exts:
                continue
            raw = zf.read(f)
            data_url = to_data_url(raw, ext)
            if data_url:
                unplaced.append({
                    'name': f.rsplit('/', 1)[-1], 'dataUrl': data_url,
                })

    return {
        'sheetImages': {str(k): v for k, v in sheet_images.items()},
        'unplaced': unplaced,
    }


@router.get(
    "/{todo_id}/progress/{log_id}/attachments/{attachment_id}/excel-images",
    summary="提取 Excel 内嵌图片",
    description="从 xlsx 文件中提取内嵌图片，EMF/WMF 自动转为 PNG。",
    responses={404: {"model": APIResponse}},
)
async def get_excel_images(
    todo_id: int,
    log_id: int,
    attachment_id: int,
    db: DbDep,
    current_user: User = Depends(get_current_user),
) -> dict:
    """提取 xlsx 内嵌图片，返回 base64 dataUrl 列表。"""
    todo = await crud.get_todo_with_assignees(db, todo_id)
    if todo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="任务不存在")
    if not await check_todo_access(db, todo, current_user, "view"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权访问此附件")
    att = await crud.get_attachment(db, attachment_id)
    if att is None or att.log_id != log_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="附件不存在"
        )
    await _ensure_log(db, todo_id, log_id)
    file_path = ensure_upload_path(att.file_path)
    if not file_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="附件文件已丢失"
        )
    try:
        result = await asyncio.to_thread(_extract_excel_images, str(file_path))
        return result
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="内部处理失败",
        ) from e


# ===== 周报路由（独立前缀）=====

weekly_router = APIRouter(
    prefix="/api/v1",
    tags=["周报"],
    dependencies=[Depends(get_current_user)],
)


@weekly_router.get(
    "/weekly-report",
    response_model=WeeklyReportResponse,
    summary="获取本周工作报告",
    description="返回本周进行中和已完成的任务数据，用于展示和生成周报。",
)
async def get_weekly_report(
    db: DbDep,
    current_user: User = Depends(get_current_user),
) -> WeeklyReportResponse:
    """获取本周报告数据。"""
    visible_todo_ids = await get_visible_todo_ids(db, current_user)
    data = await crud.get_weekly_report_data(db, visible_todo_ids)
    return WeeklyReportResponse(**data)


@weekly_router.post(
    "/weekly-summary",
    response_model=WeeklySummaryResponse,
    summary="AI 生成周工作总结",
    description="调用 DeepSeek API，基于周报数据生成专业的工作总结。",
)
async def generate_weekly_summary(body: WeeklySummaryRequest) -> WeeklySummaryResponse:
    """调用 DeepSeek API 生成周报总结。"""
    if not settings.deepseek_api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="DeepSeek API Key 未配置",
        )

    # 用户自定义提示词优先，否则使用默认提示词
    default_prompt = """以下是本周的工作任务情况，请帮我生成一份专业的周工作总结报告。

要求：
1. 语言简洁专业，使用中文
2. 分"已完成工作"和"进行中工作"两个部分
3. 对每项工作的完成情况做简要概括
4. 最后给出本周工作总体评价和下周建议"""

    user_instruction = body.custom_prompt.strip() if body.custom_prompt else default_prompt
    prompt = f"""{user_instruction}

工作数据如下：
{body.report_text}"""

    payload = {
        "model": "deepseek-v4-pro",
        "thinking": {"type": "disabled"},
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.7,
        "max_tokens": 2000,
    }

    try:
        async with httpx.AsyncClient(timeout=_AI_SUMMARY_TIMEOUT_SECONDS) as client:
            resp = await client.post(
                settings.deepseek_api_url,
                json=payload,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {settings.deepseek_api_key}",
                },
            )
            resp.raise_for_status()
            result = resp.json()
            summary = result["choices"][0]["message"]["content"]
            return WeeklySummaryResponse(summary=summary)
    except httpx.HTTPStatusError as e:
        logger.warning(
            "DeepSeek weekly summary request failed with status %s",
            e.response.status_code,
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="内部处理失败",
        ) from e
    except httpx.TimeoutException as e:
        logger.warning("DeepSeek weekly summary request timed out")
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="AI 服务响应超时，请稍后重试",
        ) from e
    except httpx.RequestError as e:
        logger.warning(
            "DeepSeek weekly summary request failed: %s",
            type(e).__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI 服务暂时不可用，请稍后重试",
        ) from e
    except Exception as e:
        logger.exception("DeepSeek weekly summary response processing failed")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="内部处理失败",
        ) from e

@router.get(
    "/{todo_id}/progress/{log_id}/attachments/{attachment_id}/excel-preview",
    summary="Excel 安全预览",
)
async def preview_excel_attachment(
    todo_id: int,
    log_id: int,
    attachment_id: int,
    db: DbDep,
    current_user: User = Depends(get_current_user),
) -> dict:
    todo = await crud.get_todo_with_assignees(db, todo_id)
    if todo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="任务不存在")
    if not await check_todo_access(db, todo, current_user, "view"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权访问此附件")
    await _ensure_log(db, todo_id, log_id)
    attachment = await crud.get_attachment(db, attachment_id)
    if attachment is None or attachment.log_id != log_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="附件不存在")
    extension = (attachment.file_type or "").lower()
    if extension not in {"xlsx", "xls", "csv"}:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="仅支持 Excel 或 CSV 预览")
    file_path = ensure_upload_path(attachment.file_path)
    if not file_path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="附件文件不存在")
    try:
        result = await preview_spreadsheet(file_path, extension)
        if extension == "xlsx":
            result.update(await asyncio.to_thread(_extract_excel_images, str(file_path)))
        else:
            result.update({"sheetImages": {}, "unplaced": []})
        return result
    except SpreadsheetPreviewTooLarge as exc:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="文件超过安全预览大小限制") from exc
    except TimeoutError as exc:
        raise HTTPException(status_code=status.HTTP_408_REQUEST_TIMEOUT, detail="预览处理超时") from exc
    except (ValueError, OSError) as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="文件无法解析") from exc
    except Exception as exc:
        logger.exception("Spreadsheet preview failed")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="预览处理失败") from exc
