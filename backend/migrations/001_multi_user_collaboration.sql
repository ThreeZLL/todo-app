-- 多人协作可靠性升级：数据库迁移脚本
-- 包含：新字段、关联表、权限初始化

-- 1. Todo 表新增列（允许 NULL，兼容已有数据）
ALTER TABLE todos ADD COLUMN org_id BIGINT NULL;
ALTER TABLE todos ADD COLUMN created_by BIGINT NULL;
ALTER TABLE todos ADD COLUMN version INT NOT NULL DEFAULT 1;
ALTER TABLE todos ADD INDEX idx_todos_org_id (org_id);

-- 2. 负责人关联表（多对多）
-- 注意：todos.id 为 INT，users.id 为 BIGINT，需分别指定
CREATE TABLE IF NOT EXISTS todo_assignees (
    todo_id     INT NOT NULL,
    user_id     BIGINT NOT NULL,
    assigned_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (todo_id, user_id),
    FOREIGN KEY (todo_id) REFERENCES todos(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

-- 3. 将已有任务分配给管理员所在部门（一次性迁移）
UPDATE todos SET org_id = (SELECT org_id FROM users WHERE is_admin = 1 LIMIT 1)
WHERE org_id IS NULL;

-- 4. 新增权限：查看本部门任务
INSERT INTO permissions (name, code, type, parent_id, sort_order)
VALUES ('查看本部门任务', 'todo:view_dept', 'menu',
        (SELECT id FROM permissions WHERE code = 'todo:view'), 5)
ON DUPLICATE KEY UPDATE name=VALUES(name);

-- 5. 新增权限：修改任务名称
INSERT INTO permissions (name, code, type, parent_id, sort_order)
VALUES ('修改任务名称', 'todo:edit_text', 'button',
        (SELECT id FROM permissions WHERE code = 'todo:view'), 10)
ON DUPLICATE KEY UPDATE name=VALUES(name);

-- 6. 新增权限：修改任务负责人
INSERT INTO permissions (name, code, type, parent_id, sort_order)
VALUES ('修改任务负责人', 'todo:manage_assignees', 'button',
        (SELECT id FROM permissions WHERE code = 'todo:view'), 11)
ON DUPLICATE KEY UPDATE name=VALUES(name);

-- 7. 创建部门负责人角色
INSERT INTO roles (name, code, description, is_active, sort_order)
VALUES ('部门负责人', 'dept_head', '可修改本部门任务名称及负责人', 1, 5)
ON DUPLICATE KEY UPDATE description=VALUES(description);

-- 8. 给部门负责人角色分配权限
INSERT IGNORE INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM roles r, permissions p
WHERE r.code = 'dept_head'
  AND p.code IN ('todo:view', 'todo:edit_text', 'todo:manage_assignees', 'todo:view_dept');
