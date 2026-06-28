"""Small startup migrations for task management optimizations."""

from sqlalchemy import text

from backend.core.database import engine


async def _column_exists(conn, table: str, column: str) -> bool:
    result = await conn.execute(text(f"SHOW COLUMNS FROM {table} LIKE :column"), {"column": column})
    return result.first() is not None


async def _table_exists(conn, table: str) -> bool:
    result = await conn.execute(text("SHOW TABLES LIKE :table"), {"table": table})
    return result.first() is not None


async def ensure_task_management_schema() -> None:
    """Create missing columns/tables used by the task management optimizations.

    The statements are idempotent at the application level: every ALTER/CREATE is
    guarded by information_schema-style checks supported by MySQL/MariaDB.
    """
    async with engine.begin() as conn:
        if not await _column_exists(conn, "todos", "task_no"):
            await conn.execute(text("ALTER TABLE todos ADD COLUMN task_no VARCHAR(32) NULL UNIQUE COMMENT '任务编号'"))
        if not await _column_exists(conn, "todos", "deleted_at"):
            await conn.execute(text("ALTER TABLE todos ADD COLUMN deleted_at DATETIME NULL COMMENT '删除时间'"))
        if not await _column_exists(conn, "todos", "deleted_by"):
            await conn.execute(text("ALTER TABLE todos ADD COLUMN deleted_by BIGINT NULL COMMENT '删除人ID'"))
        if not await _table_exists(conn, "quick_links"):
            await conn.execute(text(
                "CREATE TABLE quick_links ("
                "id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,"
                "name VARCHAR(100) NOT NULL COMMENT '入口名称',"
                "description VARCHAR(255) NULL COMMENT '说明',"
                "url VARCHAR(500) NOT NULL COMMENT '网址',"
                "icon VARCHAR(10) NULL COMMENT '图标文字',"
                "theme VARCHAR(30) NULL COMMENT '主题',"
                "sort_order INT NOT NULL DEFAULT 0 COMMENT '排序序号',"
                "is_active TINYINT(1) NOT NULL DEFAULT 1 COMMENT '是否启用',"
                "created_by BIGINT NULL COMMENT '创建人ID',"
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',"
                "updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',"
                "INDEX ix_quick_links_created_by (created_by)"
                ") DEFAULT CHARSET=utf8mb4"
            ))
        if await _table_exists(conn, "quick_links"):
            await conn.execute(text("ALTER TABLE quick_links MODIFY COLUMN created_by BIGINT NULL COMMENT '创建人ID'"))
        default_quick_links = (
            ("百度", "搜索网页、资讯、图片及各类公开信息", "https://www.baidu.com/", "百", "baidu", 1),
            ("DeepSeek", "进入 DeepSeek 官方智能对话页面", "https://chat.deepseek.com/", "D", "deepseek", 2),
            ("ChatGPT", "进入 OpenAI ChatGPT 官方对话页面", "https://chatgpt.com/", "C", "chatgpt", 3),
            ("通义千问", "进入通义官方智能助手页面", "https://www.tongyi.com/", "通", "tongyi", 4),
        )
        for name, description, url, icon, theme, sort_order in default_quick_links:
            await conn.execute(text(
                "INSERT INTO quick_links (name, description, url, icon, theme, sort_order, is_active, created_by) "
                "SELECT :name, :description, :url, :icon, :theme, :sort_order, 1, NULL FROM DUAL "
                "WHERE NOT EXISTS (SELECT 1 FROM quick_links WHERE name = :name AND url = :url)"
            ), {
                "name": name,
                "description": description,
                "url": url,
                "icon": icon,
                "theme": theme,
                "sort_order": sort_order,
            })
        if not await _table_exists(conn, "todo_operation_logs"):
            await conn.execute(text(
                "CREATE TABLE todo_operation_logs ("
                "id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,"
                "todo_id BIGINT NOT NULL,"
                "operator_id BIGINT NULL,"
                "action VARCHAR(50) NOT NULL,"
                "action_label VARCHAR(100) NOT NULL,"
                "before_text TEXT NULL,"
                "after_text TEXT NULL,"
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP,"
                "INDEX ix_todo_operation_logs_todo_id (todo_id),"
                "INDEX ix_todo_operation_logs_operator_id (operator_id)"
                ") DEFAULT CHARSET=utf8mb4"
            ))
        if not await _table_exists(conn, "work_types"):
            await conn.execute(text(
                "CREATE TABLE work_types ("
                "id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,"
                "name VARCHAR(100) NOT NULL UNIQUE COMMENT '工作类型名称',"
                "sort_order INT NOT NULL DEFAULT 0 COMMENT '排序序号',"
                "is_active TINYINT(1) NOT NULL DEFAULT 1 COMMENT '是否启用',"
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',"
                "updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间'"
                ") DEFAULT CHARSET=utf8mb4"
            ))
        if not await _column_exists(conn, "todos", "work_type_id"):
            await conn.execute(text("ALTER TABLE todos ADD COLUMN work_type_id INT NULL COMMENT '工作类型ID（null=未分类）'"))
            await conn.execute(text("CREATE INDEX ix_todos_work_type_id ON todos (work_type_id)"))
        for name, sort_order in (("创新工作", 1), ("信息化", 2), ("网络安全", 3)):
            await conn.execute(text(
                "INSERT INTO work_types (name, sort_order, is_active) "
                "SELECT :name, :sort_order, 1 FROM DUAL "
                "WHERE NOT EXISTS (SELECT 1 FROM work_types WHERE name = :name)"
            ), {"name": name, "sort_order": sort_order})
        await conn.execute(text(
            "INSERT INTO permissions (name, code, type, parent_id, sort_order) "
            "SELECT '工作类型管理', 'work_type:manage', 'menu', NULL, 7 FROM DUAL "
            "WHERE NOT EXISTS (SELECT 1 FROM permissions WHERE code = 'work_type:manage')"
        ))
        await conn.execute(text(
            "INSERT IGNORE INTO role_permissions (role_id, permission_id) "
            "SELECT r.id, p.id FROM roles r JOIN permissions p ON p.code = 'work_type:manage' "
            "WHERE r.code = 'admin'"
        ))
        await conn.execute(text("UPDATE todos SET task_no = CONCAT('RW-', DATE_FORMAT(COALESCE(created_at, NOW()), '%Y%m'), '-', LPAD(id, 4, '0')) WHERE task_no IS NULL"))
