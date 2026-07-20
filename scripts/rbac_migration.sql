-- RBAC 权限管理系统数据库迁移脚本
-- 执行前请确保已连接到 todo_app 数据库

-- 1. 机构表（两级：公司 > 部门）
CREATE TABLE IF NOT EXISTS organizations (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  name VARCHAR(100) NOT NULL COMMENT '机构名称',
  type ENUM('company', 'department') NOT NULL COMMENT '类型：公司/部门',
  parent_id BIGINT NULL COMMENT '上级机构ID（部门指向公司，公司为NULL）',
  sort_order INT DEFAULT 0 COMMENT '排序',
  is_active BOOLEAN DEFAULT TRUE COMMENT '是否启用',
  created_at DATETIME DEFAULT NOW(),
  updated_at DATETIME DEFAULT NOW() ON UPDATE NOW(),
  FOREIGN KEY (parent_id) REFERENCES organizations(id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='机构表';

-- 2. 角色表
CREATE TABLE IF NOT EXISTS roles (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  name VARCHAR(50) NOT NULL COMMENT '角色名称',
  code VARCHAR(50) NOT NULL UNIQUE COMMENT '角色编码',
  description VARCHAR(200) COMMENT '描述',
  is_active BOOLEAN DEFAULT TRUE COMMENT '是否启用',
  sort_order INT DEFAULT 0 COMMENT '排序',
  created_at DATETIME DEFAULT NOW(),
  updated_at DATETIME DEFAULT NOW() ON UPDATE NOW()
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='角色表';

-- 3. 权限表（预置，不可编辑删除）
CREATE TABLE IF NOT EXISTS permissions (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  name VARCHAR(100) NOT NULL COMMENT '权限名称',
  code VARCHAR(100) NOT NULL UNIQUE COMMENT '权限编码',
  type ENUM('menu', 'button') NOT NULL COMMENT '菜单权限/按钮权限',
  parent_id BIGINT NULL COMMENT '父权限ID',
  sort_order INT DEFAULT 0 COMMENT '排序',
  created_at DATETIME DEFAULT NOW(),
  FOREIGN KEY (parent_id) REFERENCES permissions(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='权限表';

-- 4. 角色-权限关联表
CREATE TABLE IF NOT EXISTS role_permissions (
  role_id BIGINT NOT NULL,
  permission_id BIGINT NOT NULL,
  PRIMARY KEY (role_id, permission_id),
  FOREIGN KEY (role_id) REFERENCES roles(id) ON DELETE CASCADE,
  FOREIGN KEY (permission_id) REFERENCES permissions(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='角色权限关联表';

-- 5. 用户-角色关联表
CREATE TABLE IF NOT EXISTS user_roles (
  user_id BIGINT NOT NULL,
  role_id BIGINT NOT NULL,
  PRIMARY KEY (user_id, role_id),
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  FOREIGN KEY (role_id) REFERENCES roles(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='用户角色关联表';

-- 6. users 表扩展（新增3个字段）
ALTER TABLE users ADD COLUMN real_name VARCHAR(50) NULL COMMENT '姓名';
ALTER TABLE users ADD COLUMN phone VARCHAR(20) NULL COMMENT '手机号码';
ALTER TABLE users ADD COLUMN org_id BIGINT NULL COMMENT '所属机构ID';
ALTER TABLE users ADD FOREIGN KEY (org_id) REFERENCES organizations(id) ON DELETE SET NULL;

-- 7. 预置权限数据
INSERT INTO permissions (name, code, type, parent_id, sort_order) VALUES
('待办事项', 'todo:view', 'menu', NULL, 1),
('添加任务', 'todo:add', 'button', (SELECT id FROM (SELECT * FROM permissions) p WHERE code='todo:view'), 1),
('编辑任务', 'todo:edit', 'button', (SELECT id FROM (SELECT * FROM permissions) p WHERE code='todo:view'), 2),
('删除任务', 'todo:delete', 'button', (SELECT id FROM (SELECT * FROM permissions) p WHERE code='todo:view'), 3),
('周报', 'weekly:view', 'menu', NULL, 2),
('PDF转换', 'pdf:view', 'menu', NULL, 3),
('用户管理', 'user:manage', 'menu', NULL, 4),
('创建用户', 'user:create', 'button', (SELECT id FROM (SELECT * FROM permissions) p WHERE code='user:manage'), 1),
('重置密码', 'user:reset_password', 'button', (SELECT id FROM (SELECT * FROM permissions) p WHERE code='user:manage'), 2),
('分配角色', 'user:assign_role', 'button', (SELECT id FROM (SELECT * FROM permissions) p WHERE code='user:manage'), 3),
('机构管理', 'org:manage', 'menu', NULL, 5),
('角色管理', 'role:manage', 'menu', NULL, 6),
('分配权限', 'role:assign_permission', 'button', (SELECT id FROM (SELECT * FROM permissions) p WHERE code='role:manage'), 1);

-- 8. 预置角色数据
INSERT INTO roles (name, code, description, sort_order) VALUES
('管理员', 'admin', '系统管理员，拥有全部权限', 1),
('普通用户', 'user', '普通用户，仅可查看待办事项和周报', 2);

-- 9. 管理员角色分配全部权限
INSERT INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM roles r, permissions p WHERE r.code = 'admin';

-- 10. 普通用户角色分配待办事项+周报权限
INSERT INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM roles r, permissions p 
WHERE r.code = 'user' AND p.code IN ('todo:view', 'todo:add', 'todo:edit', 'todo:delete', 'weekly:view', 'pdf:view');

-- 11. 为现有 admin 用户分配管理员角色
INSERT INTO user_roles (user_id, role_id)
SELECT u.id, r.id FROM users u, roles r WHERE u.username = 'admin' AND r.code = 'admin';
