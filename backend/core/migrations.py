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
        if not await _table_exists(conn, "progress_log_attachments"):
            await conn.execute(text(
                "CREATE TABLE progress_log_attachments ("
                "id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,"
                "log_id BIGINT NOT NULL COMMENT 'Progress log ID',"
                "file_name VARCHAR(255) NOT NULL COMMENT 'Original file name',"
                "file_path VARCHAR(500) NOT NULL COMMENT 'Stored file path',"
                "file_type VARCHAR(20) NOT NULL COMMENT 'File extension',"
                "is_deleted TINYINT(1) NOT NULL DEFAULT 0 COMMENT 'Soft delete flag',"
                "sort_order INT NOT NULL DEFAULT 0 COMMENT 'Sort order',"
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT 'Upload time',"
                "INDEX ix_progress_log_attachments_log_id (log_id),"
                "INDEX ix_progress_log_attachments_is_deleted (is_deleted)"
                ") DEFAULT CHARSET=utf8mb4"
            ))
        if await _table_exists(conn, "progress_log_attachments"):
            if not await _column_exists(conn, "progress_log_attachments", "is_deleted"):
                await conn.execute(text(
                    "ALTER TABLE progress_log_attachments "
                    "ADD COLUMN is_deleted TINYINT(1) NOT NULL DEFAULT 0 COMMENT 'Soft delete flag'"
                ))
                await conn.execute(text(
                    "CREATE INDEX ix_progress_log_attachments_is_deleted "
                    "ON progress_log_attachments (is_deleted)"
                ))
            if not await _column_exists(conn, "progress_log_attachments", "sort_order"):
                await conn.execute(text(
                    "ALTER TABLE progress_log_attachments "
                    "ADD COLUMN sort_order INT NOT NULL DEFAULT 0 COMMENT 'Sort order'"
                ))
        if not await _table_exists(conn, "work_types"):
            await conn.execute(text(
                "CREATE TABLE work_types ("
                "id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,"
                "name VARCHAR(100) NOT NULL UNIQUE COMMENT '项目进度名称',"
                "sort_order INT NOT NULL DEFAULT 0 COMMENT '排序序号',"
                "is_active TINYINT(1) NOT NULL DEFAULT 1 COMMENT '是否启用',"
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',"
                "updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间'"
                ") DEFAULT CHARSET=utf8mb4"
            ))
        if not await _column_exists(conn, "todos", "work_type_id"):
            await conn.execute(text("ALTER TABLE todos ADD COLUMN work_type_id INT NULL COMMENT '工作类型ID（null=未分类）'"))
            await conn.execute(text("CREATE INDEX ix_todos_work_type_id ON todos (work_type_id)"))
        work_type_count = await conn.execute(text("SELECT COUNT(*) FROM work_types"))
        if int(work_type_count.scalar_one() or 0) == 0:
            for name, sort_order in (("创新工作", 1), ("信息化", 2), ("网络安全", 3)):
                await conn.execute(text(
                    "INSERT INTO work_types (name, sort_order, is_active) "
                    "VALUES (:name, :sort_order, 1)"
                ), {"name": name, "sort_order": sort_order})
        if not await _table_exists(conn, "construction_units"):
            await conn.execute(text(
                "CREATE TABLE construction_units ("
                "id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,"
                "name VARCHAR(100) NOT NULL UNIQUE COMMENT '项目进度名称',"
                "sort_order INT NOT NULL DEFAULT 0 COMMENT '排序序号',"
                "is_active TINYINT(1) NOT NULL DEFAULT 1 COMMENT '是否启用',"
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',"
                "updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间'"
                ") DEFAULT CHARSET=utf8mb4"
            ))
        construction_unit_count = await conn.execute(text("SELECT COUNT(*) FROM construction_units"))
        if int(construction_unit_count.scalar_one() or 0) == 0:
            for name, sort_order in (("江苏靖江港", 1), ("河南沈丘港", 2)):
                await conn.execute(text(
                    "INSERT INTO construction_units (name, sort_order, is_active) "
                    "VALUES (:name, :sort_order, 1)"
                ), {"name": name, "sort_order": sort_order})
        if not await _table_exists(conn, "project_progress_types"):
            await conn.execute(text(
                "CREATE TABLE project_progress_types ("
                "id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,"
                "name VARCHAR(100) NOT NULL UNIQUE COMMENT '项目进度名称',"
                "sort_order INT NOT NULL DEFAULT 0 COMMENT '排序序号',"
                "is_active TINYINT(1) NOT NULL DEFAULT 1 COMMENT '是否启用',"
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',"
                "updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间'"
                ") DEFAULT CHARSET=utf8mb4"
            ))
        progress_type_count = await conn.execute(text("SELECT COUNT(*) FROM project_progress_types"))
        if int(progress_type_count.scalar_one() or 0) == 0:
            for name, sort_order in (("技术方案编制", 1), ("招标中", 2), ("实施中", 3), ("已交工", 4)):
                await conn.execute(text(
                    "INSERT INTO project_progress_types (name, sort_order, is_active) "
                    "VALUES (:name, :sort_order, 1)"
                ), {"name": name, "sort_order": sort_order})
        if not await _table_exists(conn, "project_types"):
            await conn.execute(text(
                "CREATE TABLE project_types ("
                "id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,"
                "name VARCHAR(100) NOT NULL UNIQUE COMMENT '项目类型名称',"
                "sort_order INT NOT NULL DEFAULT 0 COMMENT '排序序号',"
                "is_active TINYINT(1) NOT NULL DEFAULT 1 COMMENT '是否启用',"
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',"
                "updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间'"
                ") DEFAULT CHARSET=utf8mb4"
            ))
        project_type_count = await conn.execute(text("SELECT COUNT(*) FROM project_types"))
        if int(project_type_count.scalar_one() or 0) == 0:
            for name, sort_order in (("生产运营类", 1), ("数据应用类", 2), ("智能操控类", 3), ("其他", 4)):
                await conn.execute(text(
                    "INSERT INTO project_types (name, sort_order, is_active) "
                    "VALUES (:name, :sort_order, 1)"
                ), {"name": name, "sort_order": sort_order})
        if not await _table_exists(conn, "digital_projects"):
            await conn.execute(text(
                "CREATE TABLE digital_projects ("
                "id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,"
                "construction_unit_id INT NOT NULL COMMENT '建设单位ID',"
                "project_name VARCHAR(200) NOT NULL COMMENT '项目名称',"
                "project_type_id INT NULL COMMENT '项目类型ID',"
                "system_intro TEXT NULL COMMENT '系统介绍',"
                "vendor VARCHAR(200) NULL COMMENT '厂家',"
                "project_progress_id INT NULL COMMENT '项目进度ID',"
                "project_progress VARCHAR(100) NULL COMMENT '项目进度（兼容历史文本）',"
                "start_date DATE NULL COMMENT '项目开始时间',"
                "end_date DATE NULL COMMENT '项目结束时间',"
                "budget_amount DECIMAL(12,2) NULL COMMENT '预算（万元）',"
                "contract_amount DECIMAL(12,2) NULL COMMENT '合同（万元）',"
                "sort_order INT NOT NULL DEFAULT 0 COMMENT '排序序号',"
                "is_deleted TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否删除',"
                "created_by BIGINT NULL COMMENT '创建人ID',"
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',"
                "updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',"
                "INDEX ix_digital_projects_unit_id (construction_unit_id),"
                "INDEX ix_digital_projects_type_id (project_type_id),"
                "INDEX ix_digital_projects_progress_id (project_progress_id),"
                "INDEX ix_digital_projects_sort_order (sort_order),"
                "INDEX ix_digital_projects_is_deleted (is_deleted)"
                ") DEFAULT CHARSET=utf8mb4"
            ))
        if await _table_exists(conn, "digital_projects") and not await _column_exists(conn, "digital_projects", "project_type_id"):
            await conn.execute(text("ALTER TABLE digital_projects ADD COLUMN project_type_id INT NULL COMMENT '项目类型ID'"))
            await conn.execute(text("CREATE INDEX ix_digital_projects_type_id ON digital_projects (project_type_id)"))
        if await _table_exists(conn, "digital_projects") and not await _column_exists(conn, "digital_projects", "project_progress_id"):
            await conn.execute(text("ALTER TABLE digital_projects ADD COLUMN project_progress_id INT NULL COMMENT '项目进度ID'"))
            await conn.execute(text("CREATE INDEX ix_digital_projects_progress_id ON digital_projects (project_progress_id)"))
        if await _table_exists(conn, "digital_projects"):
            await conn.execute(text(
                "UPDATE digital_projects dp "
                "JOIN project_progress_types ppt ON ppt.name = dp.project_progress "
                "SET dp.project_progress_id = ppt.id "
                "WHERE dp.project_progress_id IS NULL AND dp.project_progress IS NOT NULL"
            ))
        if not await _table_exists(conn, "digital_project_attachments"):
            await conn.execute(text(
                "CREATE TABLE digital_project_attachments ("
                "id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,"
                "project_id BIGINT NOT NULL COMMENT '项目ID',"
                "file_name VARCHAR(255) NOT NULL COMMENT '原始文件名',"
                "file_path VARCHAR(500) NOT NULL COMMENT '存储路径',"
                "file_type VARCHAR(20) NOT NULL COMMENT '文件扩展名',"
                "file_size BIGINT NOT NULL DEFAULT 0 COMMENT '文件大小',"
                "sort_order INT NOT NULL DEFAULT 0 COMMENT '排序序号',"
                "is_deleted TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否删除',"
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',"
                "INDEX ix_digital_project_attachments_project_id (project_id),"
                "INDEX ix_digital_project_attachments_is_deleted (is_deleted)"
                ") DEFAULT CHARSET=utf8mb4"
            ))
        if not await _table_exists(conn, "digital_project_outcomes"):
            await conn.execute(text(
                "CREATE TABLE digital_project_outcomes ("
                "id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,"
                "construction_unit_id INT NOT NULL COMMENT '建设单位ID',"
                "project_name VARCHAR(200) NOT NULL COMMENT '项目名称',"
                "construction_outcome TEXT NULL COMMENT '建设成效',"
                "sort_order INT NOT NULL DEFAULT 0 COMMENT '排序序号',"
                "is_deleted TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否删除',"
                "created_by BIGINT NULL COMMENT '创建人ID',"
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',"
                "updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',"
                "INDEX ix_digital_project_outcomes_unit_id (construction_unit_id),"
                "INDEX ix_digital_project_outcomes_sort_order (sort_order),"
                "INDEX ix_digital_project_outcomes_is_deleted (is_deleted)"
                ") DEFAULT CHARSET=utf8mb4"
            ))
        if not await _table_exists(conn, "digital_project_outcome_attachments"):
            await conn.execute(text(
                "CREATE TABLE digital_project_outcome_attachments ("
                "id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,"
                "outcome_id BIGINT NOT NULL COMMENT '建设成效ID',"
                "file_name VARCHAR(255) NOT NULL COMMENT '原始文件名',"
                "file_path VARCHAR(500) NOT NULL COMMENT '存储路径',"
                "file_type VARCHAR(20) NOT NULL COMMENT '文件扩展名',"
                "file_size BIGINT NOT NULL DEFAULT 0 COMMENT '文件大小',"
                "sort_order INT NOT NULL DEFAULT 0 COMMENT '排序序号',"
                "is_deleted TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否删除',"
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',"
                "INDEX ix_digital_project_outcome_attachments_outcome_id (outcome_id),"
                "INDEX ix_digital_project_outcome_attachments_is_deleted (is_deleted)"
                ") DEFAULT CHARSET=utf8mb4"
            ))
        digital_permissions = (
            ("数字化转型工作", "digital_project:view", "menu", None, 8),
            ("新建项目", "digital_project:create", "button", "digital_project:view", 1),
            ("编辑项目", "digital_project:update", "button", "digital_project:view", 2),
            ("删除项目", "digital_project:delete", "button", "digital_project:view", 3),
            ("项目排序", "digital_project:sort", "button", "digital_project:view", 4),
            ("项目附件", "digital_project:attachment", "button", "digital_project:view", 5),
            ("项目建设成效", "digital_project_outcome:view", "menu", "digital_project:view", 6),
            ("新建建设成效", "digital_project_outcome:create", "button", "digital_project_outcome:view", 1),
            ("编辑建设成效", "digital_project_outcome:update", "button", "digital_project_outcome:view", 2),
            ("删除建设成效", "digital_project_outcome:delete", "button", "digital_project_outcome:view", 3),
            ("建设成效排序", "digital_project_outcome:sort", "button", "digital_project_outcome:view", 4),
            ("建设成效附件", "digital_project_outcome:attachment", "button", "digital_project_outcome:view", 5),
        )
        for name, code, permission_type, parent_code, sort_order in digital_permissions:
            await conn.execute(text(
                "INSERT INTO permissions (name, code, type, parent_id, sort_order) "
                "SELECT :name, :code, :permission_type, parent.id, :sort_order "
                "FROM (SELECT 1) seed LEFT JOIN permissions parent ON parent.code = :parent_code "
                "WHERE NOT EXISTS (SELECT 1 FROM permissions WHERE code = :code)"
            ), {
                "name": name,
                "code": code,
                "permission_type": permission_type,
                "parent_code": parent_code,
                "sort_order": sort_order,
            })
        await conn.execute(text(
            "INSERT IGNORE INTO role_permissions (role_id, permission_id) "
            "SELECT r.id, p.id FROM roles r JOIN permissions p ON (p.code LIKE 'digital_project:%' OR p.code LIKE 'digital_project_outcome:%') "
            "WHERE r.code = 'admin'"
        ))
        dictionary_permissions = (
            ("数据字典", "dictionary:manage", "menu", None, 7),
            ("工作类型管理", "work_type:manage", "button", "dictionary:manage", 1),
        )
        for name, code, permission_type, parent_code, sort_order in dictionary_permissions:
            await conn.execute(text(
                "INSERT INTO permissions (name, code, type, parent_id, sort_order) "
                "SELECT :name, :code, :permission_type, parent.id, :sort_order "
                "FROM (SELECT 1) seed LEFT JOIN permissions parent ON parent.code = :parent_code "
                "WHERE NOT EXISTS (SELECT 1 FROM permissions WHERE code = :code)"
            ), {
                "name": name,
                "code": code,
                "permission_type": permission_type,
                "parent_code": parent_code,
                "sort_order": sort_order,
            })
        await conn.execute(text(
            "INSERT IGNORE INTO role_permissions (role_id, permission_id) "
            "SELECT r.id, p.id FROM roles r JOIN permissions p ON p.code IN ('dictionary:manage', 'work_type:manage') "
            "WHERE r.code = 'admin'"
        ))
        if not await _table_exists(conn, "python_learning_progress"):
            await conn.execute(text(
                "CREATE TABLE python_learning_progress ("
                "id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,"
                "user_id BIGINT NOT NULL,"
                "current_level_id VARCHAR(80) NOT NULL DEFAULT 'pcc3-ch01-env-01',"
                "completed_level_ids TEXT NOT NULL,"
                "completed_count INT NOT NULL DEFAULT 0,"
                "total_xp INT NOT NULL DEFAULT 0,"
                "streak_days INT NOT NULL DEFAULT 0,"
                "last_completed_at DATETIME NULL,"
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP,"
                "updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,"
                "UNIQUE KEY uq_python_learning_progress_user_id (user_id),"
                "INDEX ix_python_learning_progress_user_id (user_id)"
                ") DEFAULT CHARSET=utf8mb4"
            ))
        if await _table_exists(conn, "python_learning_progress"):
            await conn.execute(text("ALTER TABLE python_learning_progress MODIFY COLUMN current_level_id VARCHAR(80) NOT NULL DEFAULT 'pcc3-ch01-env-01'"))
        if not await _table_exists(conn, "python_learning_attempts"):
            await conn.execute(text(
                "CREATE TABLE python_learning_attempts ("
                "id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,"
                "user_id BIGINT NOT NULL,"
                "level_id VARCHAR(80) NOT NULL,"
                "submitted_answer TEXT NOT NULL,"
                "is_correct TINYINT(1) NOT NULL DEFAULT 0,"
                "score INT NOT NULL DEFAULT 0,"
                "duration_seconds INT NOT NULL DEFAULT 0,"
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP,"
                "INDEX ix_python_learning_attempts_user_id (user_id),"
                "INDEX ix_python_learning_attempts_level_id (level_id),"
                "INDEX ix_python_learning_attempts_created_at (created_at)"
                ") DEFAULT CHARSET=utf8mb4"
            ))
        if await _table_exists(conn, "python_learning_attempts"):
            await conn.execute(text("ALTER TABLE python_learning_attempts MODIFY COLUMN level_id VARCHAR(80) NOT NULL"))
        python_learning_permissions = (("Python 学习", "python_learning:view", "menu", None, 9),)
        for name, code, permission_type, parent_code, sort_order in python_learning_permissions:
            await conn.execute(text(
                "INSERT INTO permissions (name, code, type, parent_id, sort_order) "
                "SELECT :name, :code, :permission_type, parent.id, :sort_order "
                "FROM (SELECT 1) seed LEFT JOIN permissions parent ON parent.code = :parent_code "
                "WHERE NOT EXISTS (SELECT 1 FROM permissions WHERE code = :code)"
            ), {
                "name": name,
                "code": code,
                "permission_type": permission_type,
                "parent_code": parent_code,
                "sort_order": sort_order,
            })
        await conn.execute(text(
            "INSERT IGNORE INTO role_permissions (role_id, permission_id) "
            "SELECT r.id, p.id FROM roles r JOIN permissions p ON p.code = 'python_learning:view' "
            "WHERE r.code = 'admin'"
        ))
        await conn.execute(text("UPDATE todos SET task_no = CONCAT('RW-', DATE_FORMAT(COALESCE(created_at, NOW()), '%Y%m'), '-', LPAD(id, 4, '0')) WHERE task_no IS NULL"))
        if not await _table_exists(conn, "auth_sessions"):
            await conn.execute(text(
                "CREATE TABLE auth_sessions ("
                "id CHAR(36) NOT NULL PRIMARY KEY,"
                "family_id CHAR(36) NOT NULL,"
                "user_id BIGINT NOT NULL,"
                "token_hash CHAR(64) NOT NULL UNIQUE,"
                "expires_at DATETIME NOT NULL,"
                "revoked_at DATETIME NULL,"
                "rotated_to_id CHAR(36) NULL,"
                "created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,"
                "last_used_at DATETIME NULL,"
                "ip_address VARCHAR(64) NULL,"
                "user_agent VARCHAR(512) NULL,"
                "INDEX ix_auth_sessions_family_id (family_id),"
                "INDEX ix_auth_sessions_user_id (user_id),"
                "CONSTRAINT fk_auth_sessions_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE"
                ") DEFAULT CHARSET=utf8mb4"
            ))