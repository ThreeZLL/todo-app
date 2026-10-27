"""研发投入计划填报接口。"""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database import get_db
from backend.core.permissions import require_permission
from backend.crud import research_plan as crud
from backend.crud import research_salary as salary_crud
from backend.schemas.research_salary import SalaryRow, SalaryUpdate
from backend.models.digital_project import ConstructionUnit
from backend.models.user import User
from backend.schemas.research_plan import JOINT_NATURES, Nature, PlanInput, PlanPage, PlanResponse, PlanUpdate, UnitOption

router = APIRouter(prefix="/api/v1/research-plans", tags=["研发投入计划"], dependencies=[Depends(require_permission("research_plan:view"))])
Db = Annotated[AsyncSession, Depends(get_db)]
Editor = Annotated[User, Depends(require_permission("research_plan:manage"))]


def fail(code: str, message: str, status: int) -> None:
    raise HTTPException(status_code=status, detail={"code": code, "message": message})


async def validate_unit(db: AsyncSession, unit_id: int, old_unit_id: int | None = None) -> ConstructionUnit:
    unit = await db.get(ConstructionUnit, unit_id)
    if unit is None or (not unit.is_active and unit_id != old_unit_id):
        fail("RESEARCH_UNIT_INVALID", "研发单位不存在或已停用", 422)
    return unit


@router.get("/units", response_model=list[UnitOption], summary="研发单位选项")
async def unit_options(db: Db) -> list[UnitOption]:
    return [UnitOption.model_validate(u) for u in await crud.units(db)]


@router.get("", response_model=PlanPage, summary="分页查询研发投入计划")
async def list_plans(db: Db, keyword: str = Query("", max_length=200), unit_id: int | None = Query(None, gt=0), offset: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100), nature: Nature | None = None, start_year: int | None = Query(None, ge=2000, le=2100), end_year: int | None = Query(None, ge=2000, le=2100)) -> PlanPage:
    plans, total, amount, capital_amount = await crud.list_plans(db, keyword.strip(), unit_id, offset, limit, nature, start_year, end_year)
    names = {u.id: u.name for u in await crud.units(db)}
    return PlanPage(items=[crud.response(p, names.get(p.unit_id, "")) for p in plans], total=total, total_amount=amount, capital_amount=capital_amount)


@router.get('/salary-estimates', response_model=list[SalaryRow], summary='查看建设单位月工资预估')
async def list_salary_estimates(db: Db) -> list[SalaryRow]:
    return await salary_crud.list_salaries(db)


@router.put('/salary-estimates', response_model=list[SalaryRow], summary='保存建设单位月工资预估')
async def save_salary_estimates(data: SalaryUpdate, db: Db, user: Editor) -> list[SalaryRow]:
    try:
        await salary_crud.save_salaries(db, data, user.id)
    except ValueError as exc:
        fail('RESEARCH_SALARY_UNIT_INVALID', str(exc), 422)
    except LookupError as exc:
        fail('RESEARCH_SALARY_CONFLICT', str(exc), 409)
    return await salary_crud.list_salaries(db)


@router.get("/{plan_id}", response_model=PlanResponse, summary="查看单项研发投入计划")
async def get_plan(plan_id: int, db: Db) -> PlanResponse:
    plan = await crud.get_plan(db, plan_id)
    if plan is None:
        fail("RESEARCH_PLAN_NOT_FOUND", "研发投入计划不存在", 404)
    unit = await db.get(ConstructionUnit, plan.unit_id)
    return crud.response(plan, unit.name if unit else "")


@router.post("", response_model=PlanResponse, status_code=201, summary="新增研发投入计划")
async def create_plan(data: PlanInput, db: Db, user: Editor) -> PlanResponse:
    unit = await validate_unit(db, data.unit_id)
    plan = await crud.save_plan(db, data, user.id)
    return crud.response(plan, unit.name)


@router.put("/{plan_id}", response_model=PlanResponse, summary="保存研发投入计划及全部支出明细")
async def update_plan(plan_id: int, data: PlanUpdate, db: Db, user: Editor) -> PlanResponse:
    plan = await crud.get_plan(db, plan_id, lock=True)
    if plan is None:
        fail("RESEARCH_PLAN_NOT_FOUND", "研发投入计划不存在", 404)
    if plan.version != data.version:
        fail("RESEARCH_PLAN_CONFLICT", "计划已被其他人修改，请重新打开后核对再保存", 409)
    # 检查待保存明细，允许用户在同一次保存中移除人员明细并转换性质。
    if plan.nature in JOINT_NATURES and data.nature not in JOINT_NATURES and any(
        expense.category == "人员薪酬及材料" for expense in data.expenses
    ):
        fail("RESEARCH_NATURE_CONFLICT", "请先删除年度支出安排中的“人员薪酬及材料”明细，再转换项目性质", 422)
    unit = await validate_unit(db, data.unit_id, plan.unit_id)
    return crud.response(await crud.save_plan(db, data, user.id, plan), unit.name)
