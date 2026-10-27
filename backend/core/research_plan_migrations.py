"""仅新增研发填报表和权限，可重复执行；普通角色由管理员授权。"""
from sqlalchemy import inspect, text
from sqlalchemy.ext.asyncio import AsyncConnection

from backend.core.database import engine
from backend.models.research_plan import ResearchPlan, ResearchPlanAudit, ResearchPlanExpense
from backend.models.research_salary import ResearchSalary, ResearchSalaryAudit


async def ensure_project_status_column(conn: AsyncConnection) -> None:
    """为旧计划补充状态字段，保留原备注，不从自由文本推测状态。"""
    columns = await conn.run_sync(lambda c: {column["name"] for column in inspect(c).get_columns("research_plans")})
    if "project_status" not in columns:
        await conn.execute(text("ALTER TABLE research_plans ADD COLUMN project_status VARCHAR(20) NOT NULL DEFAULT '正常推进'"))


async def ensure_research_plan_schema() -> None:
    async with engine.begin() as conn:
        for model in (ResearchPlan, ResearchPlanExpense, ResearchPlanAudit, ResearchSalary, ResearchSalaryAudit):
            await conn.run_sync(lambda c, table=model.__table__: table.create(c, checkfirst=True))
        await ensure_project_status_column(conn)
        for name, code, kind, parent in (
            ("研发投入计划", "research_plan:view", "menu", None),
            ("填报研发投入计划", "research_plan:manage", "button", "research_plan:view"),
        ):
            await conn.execute(text(
                "INSERT INTO permissions (name,code,type,parent_id,sort_order) "
                "SELECT :name,:code,:kind,p.id,14 FROM (SELECT 1) seed "
                "LEFT JOIN permissions p ON p.code=:parent "
                "WHERE NOT EXISTS (SELECT 1 FROM permissions WHERE code=:code)"
            ), dict(name=name, code=code, kind=kind, parent=parent))
        await conn.execute(text(
            "INSERT IGNORE INTO role_permissions (role_id,permission_id) "
            "SELECT r.id,p.id FROM roles r JOIN permissions p ON p.code LIKE 'research_plan:%' WHERE r.code='admin'"
        ))
