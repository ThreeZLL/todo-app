"""新增报销审核表和权限，幂等执行，不改动旧菜单及历史业务数据。"""
from sqlalchemy import text, inspect
from backend.core.database import engine
from backend.models.wildlife import WildlifeEntry, WildlifeChange
from backend.models.reception import ReceptionClaim, ReceptionFile, ReceptionPage, ReceptionAudit, ReceptionEvent, ReceptionWine, ReceptionAIJob


async def ensure_reception_schema() -> None:
    async with engine.begin() as conn:
        for model in (ReceptionClaim, ReceptionFile, ReceptionPage, ReceptionAudit, ReceptionEvent, ReceptionWine, ReceptionAIJob, WildlifeEntry, WildlifeChange):
            await conn.run_sync(lambda c, table=model.__table__: table.create(c,checkfirst=True))
        job_columns = await conn.run_sync(lambda c: {v['name'] for v in inspect(c).get_columns('reception_ai_jobs')})
        if 'result' not in job_columns:
            await conn.execute(text('ALTER TABLE reception_ai_jobs ADD COLUMN result JSON NULL'))
        columns=await conn.run_sync(lambda c: {v['name'] for v in inspect(c).get_columns('reception_claims')})
        # 旧记录不自动视为已确认；新增字段为空，原材料和审核记录均保留。
        for name,ddl in [('info_origins','JSON NULL'),('confirmed_version','INTEGER NULL'),('confirmed_at','DATETIME NULL')]:
            if name not in columns:
                await conn.execute(text(f'ALTER TABLE reception_claims ADD COLUMN {name} {ddl}'))
        audit_columns=await conn.run_sync(lambda c: {v['name'] for v in inspect(c).get_columns('reception_audits')})
        if 'scope' not in audit_columns:
            await conn.execute(text("ALTER TABLE reception_audits ADD COLUMN scope VARCHAR(20) NOT NULL DEFAULT 'overall'"))
        for name,code,kind,parent in [('业务招待报销审核','reception:view','menu',None),('编辑及审核报销','reception:manage','button','reception:view')]:
            await conn.execute(text('INSERT INTO permissions (name,code,type,parent_id,sort_order) '
                'SELECT :name,:code,:kind,p.id,13 FROM (SELECT 1) seed LEFT JOIN permissions p ON p.code=:parent '
                'WHERE NOT EXISTS (SELECT 1 FROM permissions WHERE code=:code)'),
                dict(name=name,code=code,kind=kind,parent=parent))
        await conn.execute(text("INSERT IGNORE INTO role_permissions (role_id,permission_id) SELECT r.id,p.id "
            "FROM roles r JOIN permissions p ON p.code LIKE 'reception:%' WHERE r.code='admin'"))
