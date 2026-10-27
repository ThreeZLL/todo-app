"""共享工资预估；按单位加锁并检查版本，整批修改原子提交。"""
import json
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.models.digital_project import ConstructionUnit
from backend.models.research_salary import ResearchSalary, ResearchSalaryAudit
from backend.schemas.research_salary import SalaryRow, SalaryUpdate


async def list_salaries(db: AsyncSession) -> list[SalaryRow]:
    units = list(await db.scalars(select(ConstructionUnit).order_by(ConstructionUnit.sort_order, ConstructionUnit.id)))
    salaries = {s.unit_id: s for s in await db.scalars(select(ResearchSalary))}
    return [SalaryRow(unit_id=u.id, unit_name=u.name, is_active=u.is_active,
                      amount=salaries[u.id].amount if u.id in salaries else None,
                      version=salaries[u.id].version if u.id in salaries else 0)
            for u in units if u.is_active or u.id in salaries]


async def save_salaries(db: AsyncSession, data: SalaryUpdate, user_id: int) -> None:
    """锁定单位也覆盖尚无预估记录的首次写入，避免重复插入。"""
    for item in sorted(data.items, key=lambda i: i.unit_id):
        unit = await db.scalar(select(ConstructionUnit).where(ConstructionUnit.id == item.unit_id).with_for_update())
        if unit is None or not unit.is_active:
            raise ValueError('建设单位不存在或已停用')
        salary = await db.scalar(select(ResearchSalary).where(ResearchSalary.unit_id == item.unit_id).with_for_update())
        if item.version != (salary.version if salary else 0):
            raise LookupError('工资预估已被其他人修改，请重新打开后核对')
        before = str(salary.amount) if salary and salary.amount is not None else None
        if salary is None:
            salary = ResearchSalary(unit_id=item.unit_id, version=0)
            db.add(salary)
        salary.amount = item.amount
        salary.updated_by = user_id
        salary.version += 1
        db.add(ResearchSalaryAudit(unit_id=item.unit_id, operator_id=user_id,
                                  snapshot=json.dumps({'before': before, 'after': str(item.amount) if item.amount is not None else None, 'version': salary.version})))
    await db.flush()
