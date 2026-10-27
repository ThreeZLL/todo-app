"""个人计划中心 API。"""

from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.access import check_todo_access
from backend.core.database import get_db
from backend.core.deps import get_current_user
from backend.core.permissions import require_permission
from backend.crud import personal_plan as crud
from backend.crud import todo as todo_crud
from backend.models.personal_plan import PersonalPlanItem
from backend.models.user import User
from backend.schemas.personal_plan import PersonalPlanItemCreate, PersonalPlanItemResponse, PersonalPlanItemUpdate, PersonalPlanReorderRequest

router = APIRouter(prefix="/api/v1/personal-plan-items", tags=["个人计划"], dependencies=[Depends(get_current_user)])
DbDep = Annotated[AsyncSession, Depends(get_db)]


def _response(item: PersonalPlanItem) -> PersonalPlanItemResponse:
    response = PersonalPlanItemResponse.model_validate(item)
    response.todo_completed = item.todo.completed if item.todo else None
    return response


@router.get("", response_model=list[PersonalPlanItemResponse], summary="查询个人计划")
async def list_personal_plan_items(start_date: date = Query(...), end_date: date = Query(...), db: DbDep = None, current_user: User = Depends(require_permission("personal_plan:view"))) -> list[PersonalPlanItemResponse]:
    if end_date < start_date or end_date - start_date > timedelta(days=62):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="日期范围应为 0 至 62 天")
    return [_response(item) for item in await crud.list_items(db, current_user.id, start_date, end_date)]


async def _validate_todo_access(db: AsyncSession, todo_id: int | None, user: User) -> None:
    if todo_id is None:
        return
    todo = await todo_crud.get_todo_with_assignees(db, todo_id)
    if todo is None or todo.hidden or not await check_todo_access(db, todo, user, "view"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="待办事项不存在或不可访问")


@router.post("", response_model=PersonalPlanItemResponse, status_code=status.HTTP_201_CREATED, summary="新增个人计划")
async def create_personal_plan_item(data: PersonalPlanItemCreate, db: DbDep, current_user: User = Depends(require_permission("personal_plan:manage"))) -> PersonalPlanItemResponse:
    await _validate_todo_access(db, data.todo_id, current_user)
    try:
        return _response(await crud.create_item(db, current_user.id, data))
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@router.patch("/{item_id}", response_model=PersonalPlanItemResponse, summary="修改个人计划")
async def update_personal_plan_item(item_id: int, data: PersonalPlanItemUpdate, db: DbDep, current_user: User = Depends(require_permission("personal_plan:manage"))) -> PersonalPlanItemResponse:
    item = await crud.get_item(db, item_id, current_user.id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="计划项不存在")
    try:
        return _response(await crud.update_item(db, item, current_user.id, data))
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除个人计划")
async def delete_personal_plan_item(item_id: int, db: DbDep, current_user: User = Depends(require_permission("personal_plan:manage"))) -> None:
    item = await crud.get_item(db, item_id, current_user.id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="计划项不存在")
    await crud.delete_item(db, item, current_user.id)


@router.put("/reorder", status_code=status.HTTP_204_NO_CONTENT, summary="调整个人计划排序")
async def reorder_personal_plan_items(data: PersonalPlanReorderRequest, db: DbDep, current_user: User = Depends(require_permission("personal_plan:manage"))) -> None:
    try:
        await crud.reorder_items(db, current_user.id, data.items)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="计划项不存在") from exc
