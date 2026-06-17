"""Todos API 路由，遵循 RESTful 规范，使用 async/await + 依赖注入。"""

import mimetypes
from pathlib import Path
from typing import Annotated
from urllib.parse import quote

import httpx
from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import settings
from backend.core.database import get_db
from backend.crud import todo as crud
from backend.schemas.todo import (
    APIResponse,
    AttachmentResponse,
    ProgressLogCreate,
    ProgressLogResponse,
    ProgressLogUpdate,
    ReorderItem,
    TodoCreate,
    TodoResponse,
    TodoUpdate,
    WeeklyReportResponse,
    WeeklySummaryRequest,
    WeeklySummaryResponse,
)

router = APIRouter(prefix="/api/v1/todos", tags=["待办事项"])

DbDep = Annotated[AsyncSession, Depends(get_db)]


@router.get(
    "",
    response_model=list[TodoResponse],
    summary="获取所有待办事项",
    description="返回所有待办事项列表，含进度日志，按优先级和创建时间排序。",
)
async def get_todos(db: DbDep) -> list[TodoResponse]:
    """查询所有待办事项。"""
    todos = await crud.get_all_todos(db)
    return todos


@router.post(
    "",
    response_model=TodoResponse,
    status_code=status.HTTP_201_CREATED,
    summary="创建待办事项",
    description="创建新的待办事项，初始状态为 pending。",
)
async def create_todo(data: TodoCreate, db: DbDep) -> TodoResponse:
    """创建新待办事项。"""
    return await crud.create_todo(db, data)


@router.put(
    "/{todo_id}",
    response_model=TodoResponse,
    summary="更新待办事项",
    description="按字段部分更新待办事项，未传字段保持不变。",
    responses={404: {"model": APIResponse}},
)
async def update_todo(todo_id: int, data: TodoUpdate, db: DbDep) -> TodoResponse:
    """更新指定待办事项，返回更新后的完整对象。"""
    todo = await crud.update_todo(db, todo_id, data)
    if todo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"待办事项 {todo_id} 不存在",
        )
    return todo


@router.delete(
    "/{todo_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="删除待办事项",
    description="删除指定待办事项及其所有进度日志。",
    responses={404: {"model": APIResponse}},
)
async def delete_todo(todo_id: int, db: DbDep) -> None:
    """删除指定待办事项。"""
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
    content: str = Form(..., description="进度内容"),
    files: list[UploadFile] = [],
) -> ProgressLogResponse:
    """为指定 Todo 添加进度日志，可附上传多个文件。"""
    file_list: list[tuple[bytes, str]] = []
    for f in files:
        if f and f.filename:
            file_list.append((await f.read(), f.filename))
    try:
        log = await crud.add_progress_log(
            db, todo_id, ProgressLogCreate(content=content),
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
    content: str = Form(..., description="进度内容"),
    files: list[UploadFile] = [],
) -> ProgressLogResponse:
    """更新指定进度日志，可追加多个新附件。"""
    file_list: list[tuple[bytes, str]] = []
    for f in files:
        if f and f.filename:
            file_list.append((await f.read(), f.filename))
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
    "/{todo_id}/progress/{log_id}/attachments/{attachment_id}",
    response_model=APIResponse,
    summary="删除单个附件",
    description="软删除指定附件（标记为已删除，不删除物理文件，前端不再显示）。",
    responses={404: {"model": APIResponse}},
)
async def delete_attachment(
    todo_id: int, log_id: int, attachment_id: int, db: DbDep
) -> APIResponse:
    """删除单个附件。"""
    deleted = await crud.delete_progress_log_attachment(db, attachment_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"附件 {attachment_id} 不存在",
        )
    return APIResponse(success=True, message="附件已删除")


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
    inline: bool = False,
) -> FileResponse:
    """返回附件文件，inline=True 时尝试浏览器内联预览。"""
    att = await crud.get_attachment(db, attachment_id)
    if att is None or att.log_id != log_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="附件不存在")
    file_path = Path(att.file_path)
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


# ===== 周报路由（独立前缀）=====

weekly_router = APIRouter(prefix="/api/v1", tags=["周报"])


@weekly_router.get(
    "/weekly-report",
    response_model=WeeklyReportResponse,
    summary="获取本周工作报告",
    description="返回本周进行中和已完成的任务数据，用于展示和生成周报。",
)
async def get_weekly_report(db: DbDep) -> WeeklyReportResponse:
    """获取本周报告数据。"""
    data = await crud.get_weekly_report_data(db)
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
        "model": "deepseek-chat",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.7,
        "max_tokens": 2000,
    }

    try:
        async with httpx.AsyncClient(timeout=60) as client:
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
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI 服务调用失败：{e}",
        ) from e
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI 服务调用失败：{e}",
        ) from e
