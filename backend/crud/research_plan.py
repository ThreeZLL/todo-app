"""共享研发台账：查看权限可读全部，管理权限可编辑全部；事务由 get_db 管理。"""
from decimal import Decimal

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.digital_project import ConstructionUnit
from backend.models.research_plan import ResearchPlan, ResearchPlanAudit, ResearchPlanExpense
from backend.schemas.research_plan import PlanInput, PlanResponse


RESEARCH_UNIT_ORDER = (
    "港口发展", "南京西坝港", "江苏靖江港", "河南沈丘港",
    "河南沈丘港（二期）", "佛山富湾港", "南通吕四港", "南京供应链",
)


async def list_plans(db: AsyncSession, keyword: str, unit_id: int | None, offset: int, limit: int,
                     nature: str | None = None, start_year: int | None = None,
                     end_year: int | None = None) -> tuple[list[ResearchPlan], int, Decimal, Decimal]:
    """项目起止年份精确匹配；汇总全部匹配项目的支出，不受分页影响。"""
    conditions = [ResearchPlan.is_deleted.is_(False)]
    if keyword:
        conditions.append(ResearchPlan.project_name.contains(keyword, autoescape=True))
    if unit_id is not None:
        conditions.append(ResearchPlan.unit_id == unit_id)
    if nature is not None:
        conditions.append(ResearchPlan.nature == nature)
    if start_year is not None:
        conditions.extend([ResearchPlan.start_month >= f"{start_year}-01", ResearchPlan.start_month <= f"{start_year}-12"])
    if end_year is not None:
        conditions.extend([ResearchPlan.end_month >= f"{end_year}-01", ResearchPlan.end_month <= f"{end_year}-12"])
    total = await db.scalar(select(func.count()).select_from(ResearchPlan).where(*conditions))
    amount = await db.scalar(select(func.sum(ResearchPlanExpense.amount)).join(
        ResearchPlan, ResearchPlanExpense.plan_id == ResearchPlan.id).where(*conditions))
    capital_amount = await db.scalar(select(func.sum(ResearchPlanExpense.amount)).join(
        ResearchPlan, ResearchPlanExpense.plan_id == ResearchPlan.id).where(
            *conditions, ResearchPlanExpense.category == "资本性支出"))
    # 在分页前按业务指定单位顺序、开始月份排序；未知单位排最后，编号保证稳定翻页。
    unit_order = case(
        {name: index for index, name in enumerate(RESEARCH_UNIT_ORDER)},
        value=ConstructionUnit.name, else_=len(RESEARCH_UNIT_ORDER),
    )
    result = await db.scalars(
        select(ResearchPlan).join(ConstructionUnit, ResearchPlan.unit_id == ConstructionUnit.id)
        .where(*conditions)
        .order_by(unit_order, ConstructionUnit.id, ResearchPlan.start_month, ResearchPlan.id)
        .offset(offset).limit(limit)
    )
    return list(result), total or 0, amount or Decimal("0.00"), capital_amount or Decimal("0.00")


async def get_plan(db: AsyncSession, plan_id: int, lock: bool = False) -> ResearchPlan | None:
    query = select(ResearchPlan).where(ResearchPlan.id == plan_id, ResearchPlan.is_deleted.is_(False))
    if lock:
        query = query.with_for_update()
    return await db.scalar(query)


async def units(db: AsyncSession) -> list[ConstructionUnit]:
    return list(await db.scalars(select(ConstructionUnit).order_by(ConstructionUnit.sort_order, ConstructionUnit.id)))


def response(plan: ResearchPlan, unit_name: str) -> PlanResponse:
    fields = {name: getattr(plan, name) for name in PlanInput.model_fields}
    return PlanResponse(**fields, id=plan.id, unit_name=unit_name, version=plan.version,
                        total_amount=sum((e.amount for e in plan.expenses), Decimal("0.00")),
                        created_at=plan.created_at, updated_at=plan.updated_at)


async def save_plan(db: AsyncSession, data: PlanInput, user_id: int, plan: ResearchPlan | None = None) -> ResearchPlan:
    """原子保存主表、明细与审计快照；先删除旧明细以避免唯一键冲突。"""
    action = "update" if plan else "create"
    if plan is None:
        plan = ResearchPlan(created_by=user_id, updated_by=user_id, expenses=[])
        db.add(plan)
    else:
        plan.expenses.clear()
        await db.flush()
        plan.version += 1
    for name, value in data.model_dump(exclude={"expenses", "version"}).items():
        # 旧客户端未传新增状态或隐藏的历史说明时，不覆盖原值。
        if action == "update" and name in {"project_status", "supplemental_notes"} and name not in data.model_fields_set:
            continue
        setattr(plan, name, value)
    plan.updated_by = user_id
    plan.expenses = [ResearchPlanExpense(**e.model_dump(), sort_order=i) for i, e in enumerate(data.expenses)]
    await db.flush()
    snapshot = PlanInput.model_validate({name: getattr(plan, name) for name in PlanInput.model_fields})
    db.add(ResearchPlanAudit(plan_id=plan.id, operator_id=user_id, action=action, snapshot=snapshot.model_dump_json()))
    await db.flush()
    await db.refresh(plan)
    return plan
