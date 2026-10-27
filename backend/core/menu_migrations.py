"""独立幂等菜单迁移，不改写历史数据；授权由管理员分配。"""
from sqlalchemy import text
from backend.core.database import engine
from backend.models.expense_menu import ExpenseMenu, ExpenseMenuRevision


async def ensure_menu_schema() -> None:
    async with engine.begin() as conn:
        for table in (ExpenseMenu.__table__, ExpenseMenuRevision.__table__):
            await conn.run_sync(lambda sync_conn, table=table: table.create(sync_conn, checkfirst=True))
        for name, code, kind, parent in (
            ("菜单识别", "expense_menu:view", "menu", None),
            ("上传和核对菜单", "expense_menu:manage", "button", "expense_menu:view"),
        ):
            await conn.execute(text(
                "INSERT INTO permissions (name, code, type, parent_id, sort_order) "
                "SELECT :name, :code, :kind, p.id, 12 FROM (SELECT 1) seed "
                "LEFT JOIN permissions p ON p.code = :parent "
                "WHERE NOT EXISTS (SELECT 1 FROM permissions WHERE code = :code)"
            ), {"name": name, "code": code, "kind": kind, "parent": parent})
        await conn.execute(text(
            "INSERT IGNORE INTO role_permissions (role_id, permission_id) "
            "SELECT r.id, p.id FROM roles r JOIN permissions p ON p.code LIKE 'expense_menu:%' "
            "WHERE r.code = 'admin'"
        ))
