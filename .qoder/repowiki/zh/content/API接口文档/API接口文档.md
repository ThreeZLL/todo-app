# API接口文档

<cite>
**本文档引用的文件**
- [backend/api/v1/endpoints/auth.py](file://backend/api/v1/endpoints/auth.py)
- [backend/api/v1/endpoints/organizations.py](file://backend/api/v1/endpoints/organizations.py)
- [backend/api/v1/endpoints/roles.py](file://backend/api/v1/endpoints/roles.py)
- [backend/api/v1/endpoints/permissions.py](file://backend/api/v1/endpoints/permissions.py)
- [backend/api/v1/endpoints/users.py](file://backend/api/v1/endpoints/users.py)
- [backend/api/v1/endpoints/work_types.py](file://backend/api/v1/endpoints/work_types.py)
- [backend/api/v1/endpoints/ai_weekly_summary.py](file://backend/api/v1/endpoints/ai_weekly_summary.py)
- [backend/api/v1/endpoints/pdf_tools.py](file://backend/api/v1/endpoints/pdf_tools.py)
- [backend/api/v1/endpoints/quick_links.py](file://backend/api/v1/endpoints/quick_links.py)
- [backend/api/v1/endpoints/todos.py](file://backend/api/v1/endpoints/todos.py)
- [backend/crud/todo.py](file://backend/crud/todo.py)
- [backend/models/todo.py](file://backend/models/todo.py)
- [backend/schemas/todo.py](file://backend/schemas/todo.py)
- [backend/core/app.py](file://backend/core/app.py)
- [backend/core/config.py](file://backend/core/config.py)
- [backend/core/database.py](file://backend/core/database.py)
- [frontend/src/api/auth.ts](file://frontend/src/api/auth.ts)
- [frontend/src/api/http.ts](file://frontend/src/api/http.ts)
- [frontend/src/api/organization.ts](file://frontend/src/api/organization.ts)
- [frontend/src/api/pdf.ts](file://frontend/src/api/pdf.ts)
- [frontend/src/api/permission.ts](file://frontend/src/api/permission.ts)
- [frontend/src/api/role.ts](file://frontend/src/api/role.ts)
- [frontend/src/api/userManage.ts](file://frontend/src/api/userManage.ts)
- [frontend/src/api/todo.ts](file://frontend/src/api/todo.ts)
- [frontend/src/types/todo.ts](file://frontend/src/types/todo.ts)
- [frontend/src/components/TaskList.vue](file://frontend/src/components/TaskList.vue)
- [main.py](file://main.py)
- [migrate_attachments.py](file://migrate_attachments.py)
</cite>

## 目录
1. [简介](#简介)
2. [项目结构](#项目结构)
3. [核心组件](#核心组件)
4. [架构概览](#架构概览)
5. [详细接口规范](#详细接口规范)
6. [数据模型](#数据模型)
7. [认证与授权](#认证与授权)
8. [错误处理](#错误处理)
9. [性能考虑](#性能考虑)
10. [客户端实现指南](#客户端实现指南)
11. [故障排除](#故障排除)
12. [结论](#结论)

## 简介

本项目是一个基于FastAPI的待办事项管理系统，提供了完整的RESTful API接口，支持任务管理、进度跟踪、AI周报生成功能以及附件管理功能。系统采用异步架构设计，使用MySQL作为数据库存储，支持前后端分离开发。最新版本大幅扩展了API接口，新增认证、组织、角色、权限、用户、工作类型、AI周报、PDF处理等接口，实现了完整的RBAC权限管理体系。

## 项目结构

```mermaid
graph TB
subgraph "后端架构"
A[main.py<br/>应用入口] --> B[backend/core/app.py<br/>应用工厂]
B --> C[认证路由<br/>/api/v1/auth]
B --> D[待办事项路由<br/>/api/v1/todos]
B --> E[RBAC管理路由<br/>/api/v1/organizations, /roles, /permissions, /users]
B --> F[工作类型路由<br/>/api/v1/work-types]
B --> G[AI周报路由<br/>/api/v1/ai-summaries]
B --> H[PDF工具路由<br/>/api/v1/pdf]
B --> I[快捷入口路由<br/>/api/v1/quick-links]
C --> J[backend/api/v1/endpoints/auth.py<br/>认证实现]
D --> K[backend/api/v1/endpoints/todos.py<br/>任务管理实现]
E --> L[backend/api/v1/endpoints/organizations.py<br/>组织管理实现]
E --> M[backend/api/v1/endpoints/roles.py<br/>角色管理实现]
E --> N[backend/api/v1/endpoints/permissions.py<br/>权限管理实现]
E --> O[backend/api/v1/endpoints/users.py<br/>用户管理实现]
F --> P[backend/api/v1/endpoints/work_types.py<br/>工作类型实现]
G --> Q[backend/api/v1/endpoints/ai_weekly_summary.py<br/>AI周报实现]
H --> R[backend/api/v1/endpoints/pdf_tools.py<br/>PDF工具实现]
I --> S[backend/api/v1/endpoints/quick_links.py<br/>快捷入口实现]
B --> T[backend/core/database.py<br/>数据库连接]
B --> U[backend/core/config.py<br/>配置管理]
end
subgraph "前端架构"
V[frontend/src/api/http.ts<br/>HTTP客户端] --> W[认证API]
V --> X[业务API]
W --> Y[frontend/src/api/auth.ts<br/>认证封装]
X --> Z[frontend/src/api/todo.ts<br/>任务API]
X --> AA[frontend/src/api/userManage.ts<br/>用户管理API]
X --> AB[frontend/src/api/organization.ts<br/>组织管理API]
X --> AC[frontend/src/api/role.ts<br/>角色管理API]
X --> AD[frontend/src/api/permission.ts<br/>权限管理API]
X --> AE[frontend/src/api/pdf.ts<br/>PDF工具API]
end
U --> AF[浏览器] --> V
```

**图表来源**
- [main.py:1-18](file://main.py#L1-L18)
- [backend/core/app.py:41-111](file://backend/core/app.py#L41-L111)
- [backend/api/v1/endpoints/auth.py:66](file://backend/api/v1/endpoints/auth.py#L66)
- [backend/api/v1/endpoints/todos.py:45](file://backend/api/v1/endpoints/todos.py#L45)
- [backend/api/v1/endpoints/organizations.py:19](file://backend/api/v1/endpoints/organizations.py#L19)
- [backend/api/v1/endpoints/roles.py:19](file://backend/api/v1/endpoints/roles.py#L19)
- [backend/api/v1/endpoints/permissions.py:12](file://backend/api/v1/endpoints/permissions.py#L12)
- [backend/api/v1/endpoints/users.py:26](file://backend/api/v1/endpoints/users.py#L26)
- [backend/api/v1/endpoints/work_types.py:13](file://backend/api/v1/endpoints/work_types.py#L13)
- [backend/api/v1/endpoints/ai_weekly_summary.py:18](file://backend/api/v1/endpoints/ai_weekly_summary.py#L18)
- [backend/api/v1/endpoints/pdf_tools.py:18](file://backend/api/v1/endpoints/pdf_tools.py#L18)
- [backend/api/v1/endpoints/quick_links.py:12](file://backend/api/v1/endpoints/quick_links.py#L12)

**章节来源**
- [main.py:1-18](file://main.py#L1-L18)
- [backend/core/app.py:41-111](file://backend/core/app.py#L41-L111)

## 核心组件

### 应用工厂模块
应用工厂负责创建和配置FastAPI应用实例，集成了路由注册、中间件配置和异常处理机制。现已支持10个主要API模块的路由注册。

### API路由模块
实现了完整的待办事项管理API，包括基础CRUD操作、批量排序更新、进度日志管理以及**新增的附件管理功能**。**新增了认证、组织、角色、权限、用户、工作类型、AI周报、PDF工具等完整接口体系**。

### 数据访问层
封装了所有数据库操作逻辑，提供异步CRUD功能，避免HTTP耦合。**新增了RBAC权限管理、用户管理、组织管理等复杂业务的CRUD操作**。

### 数据模型层
定义了Pydantic数据模型和SQLAlchemy ORM模型，确保数据验证和数据库映射。**新增了完整的RBAC数据模型，包括用户、角色、权限、组织等实体关系**。

**章节来源**
- [backend/core/app.py:41-111](file://backend/core/app.py#L41-L111)
- [backend/api/v1/endpoints/auth.py:66](file://backend/api/v1/endpoints/auth.py#L66)
- [backend/api/v1/endpoints/todos.py:45](file://backend/api/v1/endpoints/todos.py#L45)
- [backend/api/v1/endpoints/organizations.py:19](file://backend/api/v1/endpoints/organizations.py#L19)
- [backend/api/v1/endpoints/roles.py:19](file://backend/api/v1/endpoints/roles.py#L19)
- [backend/api/v1/endpoints/permissions.py:12](file://backend/api/v1/endpoints/permissions.py#L12)
- [backend/api/v1/endpoints/users.py:26](file://backend/api/v1/endpoints/users.py#L26)
- [backend/api/v1/endpoints/work_types.py:13](file://backend/api/v1/endpoints/work_types.py#L13)
- [backend/api/v1/endpoints/ai_weekly_summary.py:18](file://backend/api/v1/endpoints/ai_weekly_summary.py#L18)
- [backend/api/v1/endpoints/pdf_tools.py:18](file://backend/api/v1/endpoints/pdf_tools.py#L18)
- [backend/api/v1/endpoints/quick_links.py:12](file://backend/api/v1/endpoints/quick_links.py#L12)

## 架构概览

```mermaid
sequenceDiagram
participant Client as 客户端
participant API as FastAPI应用
participant Auth as 认证中间件
participant Router as API路由器
participant CRUD as CRUD层
participant DB as 数据库
participant FS as 文件系统
Client->>API : HTTP请求
API->>Auth : JWT令牌验证
Auth->>Router : 路由分发
Router->>CRUD : 数据操作
alt 附件/文件操作
CRUD->>FS : 文件读写
FS-->>CRUD : 文件操作结果
end
CRUD->>DB : SQL查询
DB-->>CRUD : 查询结果
CRUD-->>Router : 处理结果
Router-->>API : 响应数据
API-->>Client : HTTP响应
```

**图表来源**
- [backend/core/app.py:96-111](file://backend/core/app.py#L96-L111)
- [backend/api/v1/endpoints/auth.py:100](file://backend/api/v1/endpoints/auth.py#L100)
- [backend/api/v1/endpoints/todos.py:45](file://backend/api/v1/endpoints/todos.py#L45)

## 详细接口规范

### 基础信息

- **基础URL**: `/api/v1`
- **版本控制**: v1
- **内容类型**: `application/json`
- **字符编码**: UTF-8
- **认证**: 需要JWT令牌（除认证路由外的所有路由）

### 认证相关接口

#### 获取验证码

**HTTP方法**: `GET`
**URL模式**: `/api/v1/auth/captcha`
**认证**: 无需认证
**描述**: 生成并返回图片验证码，支持频率限制

**响应数据结构**:
- `captcha_id`: 字符串，验证码标识
- `image`: 字符串，Base64编码的图片

**成功响应示例**:
```json
{
  "captcha_id": "abc123",
  "image": "data:image/png;base64,iVBORw0K..."
}
```

#### 用户登录

**HTTP方法**: `POST`
**URL模式**: `/api/v1/auth/login`
**认证**: 无需认证
**描述**: 用户登录，校验验证码和密码后返回JWT令牌

**请求体参数**:
- `username` (必需): 字符串，用户名
- `password` (必需): 字符串，密码
- `captcha_id` (必需): 字符串，验证码标识
- `captcha_text` (必需): 字符串，验证码文本

**成功响应示例**:
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "refresh_token": "eyJhbGciOiJIUzI1NiIs...",
  "user": {
    "id": 1,
    "username": "admin",
    "real_name": "管理员",
    "phone": "13800000000",
    "org_id": 1,
    "org_name": "公司/技术部",
    "is_active": true,
    "is_admin": true,
    "role_names": ["管理员"],
    "permissions": ["todo:*", "user:*", "org:*"]
  },
  "permissions": ["todo:*", "user:*", "org:*"]
}
```

#### 刷新令牌

**HTTP方法**: `POST`
**URL模式**: `/api/v1/auth/refresh`
**认证**: 无需认证
**描述**: 使用refresh_token获取新的access_token

**请求体参数**:
- `refresh_token` (必需): 字符串，刷新令牌

**成功响应示例**:
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "refresh_token": "eyJhbGciOiJIUzI1NiIs...",
  "user": {
    "id": 1,
    "username": "admin",
    "real_name": "管理员",
    "phone": "13800000000",
    "org_id": 1,
    "org_name": "公司/技术部",
    "is_active": true,
    "is_admin": true,
    "role_names": ["管理员"],
    "permissions": ["todo:*", "user:*", "org:*"]
  }
}
```

#### 获取当前用户信息

**HTTP方法**: `GET`
**URL模式**: `/api/v1/auth/me`
**认证**: 需要JWT令牌
**描述**: 返回当前登录用户的信息（含权限）

**成功响应示例**:
```json
{
  "id": 1,
  "username": "admin",
  "real_name": "管理员",
  "phone": "13800000000",
  "org_id": 1,
  "org_name": "公司/技术部",
  "is_active": true,
  "is_admin": true,
  "role_names": ["管理员"],
  "permissions": ["todo:*", "user:*", "org:*"]
}
```

#### 注册新用户

**HTTP方法**: `POST`
**URL模式**: `/api/v1/auth/register`
**认证**: 需要JWT令牌 + 管理员权限
**描述**: 注册新用户，仅管理员可调用

**请求体参数**:
- `username` (必需): 字符串，用户名
- `password` (必需): 字符串，密码

**成功响应示例**:
```json
{
  "id": 2,
  "username": "user001",
  "real_name": null,
  "phone": null,
  "org_id": null,
  "org_name": null,
  "is_active": true,
  "is_admin": false,
  "role_names": [],
  "permissions": []
}
```

#### 修改密码

**HTTP方法**: `PUT`
**URL模式**: `/api/v1/auth/change-password`
**认证**: 需要JWT令牌
**描述**: 修改当前用户密码，需验证原密码

**请求体参数**:
- `old_password` (必需): 字符串，原密码
- `new_password` (必需): 字符串，新密码

**成功响应示例**:
```json
{
  "success": true,
  "message": "密码修改成功"
}
```

### 机构管理接口

#### 获取机构树

**HTTP方法**: `GET`
**URL模式**: `/api/v1/organizations/`
**认证**: 需要JWT令牌
**描述**: 获取机构树（公司列表，每个公司下挂部门）

**响应数据结构**:
- `id`: 整数，机构ID
- `name`: 字符串，机构名称
- `type`: 字符串，类型（company/department）
- `parent_id`: 整数，父机构ID
- `sort_order`: 整数，排序
- `is_active`: 布尔值，是否激活
- `children`: 数组，子部门列表

**成功响应示例**:
```json
[
  {
    "id": 1,
    "name": "公司",
    "type": "company",
    "parent_id": null,
    "sort_order": 1,
    "is_active": true,
    "children": [
      {
        "id": 2,
        "name": "技术部",
        "sort_order": 1,
        "is_active": true
      }
    ]
  }
]
```

#### 创建机构

**HTTP方法**: `POST`
**URL模式**: `/api/v1/organizations/`
**认证**: 需要JWT令牌 + org:manage权限
**描述**: 创建机构（公司或部门）

**请求体参数**:
- `name` (必需): 字符串，机构名称
- `type` (必需): 字符串，类型（company/department）
- `parent_id` (可选): 整数，父机构ID（部门必填）
- `sort_order` (可选): 整数，排序

**成功响应示例**:
```json
{
  "id": 3,
  "name": "市场部",
  "type": "department",
  "parent_id": 1,
  "sort_order": 2,
  "is_active": true,
  "children": []
}
```

#### 更新机构

**HTTP方法**: `PUT`
**URL模式**: `/api/v1/organizations/{org_id}`
**认证**: 需要JWT令牌 + org:manage权限
**描述**: 更新机构信息

**路径参数**:
- `org_id` (必需): 整数，机构ID

**请求体参数**:
- `name` (可选): 字符串，机构名称
- `sort_order` (可选): 整数，排序
- `is_active` (可选): 布尔值，是否激活

**成功响应示例**:
```json
{
  "id": 3,
  "name": "市场部（新）",
  "type": "department",
  "parent_id": 1,
  "sort_order": 3,
  "is_active": true,
  "children": []
}
```

#### 删除机构

**HTTP方法**: `DELETE`
**URL模式**: `/api/v1/organizations/{org_id}`
**认证**: 需要JWT令牌 + org:manage权限
**描述**: 删除机构（有子部门或关联用户时拒绝删除）

**路径参数**:
- `org_id` (必需): 整数，机构ID

**成功响应**: 204 No Content

### 角色管理接口

#### 获取角色列表

**HTTP方法**: `GET`
**URL模式**: `/api/v1/roles/`
**认证**: 需要JWT令牌
**描述**: 获取所有角色列表

**响应数据结构**:
- `id`: 整数，角色ID
- `name`: 字符串，角色名称
- `code`: 字符串，角色编码
- `description`: 字符串，描述
- `is_active`: 布尔值，是否激活
- `sort_order`: 整数，排序
- `created_at`: 时间戳
- `user_count`: 整数，关联用户数

**成功响应示例**:
```json
[
  {
    "id": 1,
    "name": "管理员",
    "code": "admin",
    "description": "系统超级管理员",
    "is_active": true,
    "sort_order": 1,
    "created_at": "2024-01-01T00:00:00Z",
    "user_count": 1
  }
]
```

#### 创建角色

**HTTP方法**: `POST`
**URL模式**: `/api/v1/roles/`
**认证**: 需要JWT令牌 + role:manage权限
**描述**: 创建新角色

**请求体参数**:
- `name` (必需): 字符串，角色名称
- `code` (必需): 字符串，角色编码
- `description` (可选): 字符串，描述
- `sort_order` (可选): 整数，排序

**成功响应示例**:
```json
{
  "id": 2,
  "name": "普通用户",
  "code": "user",
  "description": "普通用户角色",
  "is_active": true,
  "sort_order": 2,
  "created_at": "2024-01-01T00:00:00Z",
  "user_count": 0
}
```

#### 更新角色

**HTTP方法**: `PUT`
**URL模式**: `/api/v1/roles/{role_id}`
**认证**: 需要JWT令牌 + role:manage权限
**描述**: 更新角色信息

**路径参数**:
- `role_id` (必需): 整数，角色ID

**请求体参数**:
- `name` (可选): 字符串，角色名称
- `description` (可选): 字符串，描述
- `is_active` (可选): 布尔值，是否激活
- `sort_order` (可选): 整数，排序

**成功响应示例**:
```json
{
  "id": 2,
  "name": "普通用户（新）",
  "code": "user",
  "description": "普通用户角色",
  "is_active": true,
  "sort_order": 3,
  "created_at": "2024-01-01T00:00:00Z",
  "user_count": 0
}
```

#### 删除角色

**HTTP方法**: `DELETE`
**URL模式**: `/api/v1/roles/{role_id}`
**认证**: 需要JWT令牌 + role:manage权限
**描述**: 删除角色（有关联用户时拒绝删除）

**路径参数**:
- `role_id` (必需): 整数，角色ID

**成功响应**: 204 No Content

#### 获取角色权限

**HTTP方法**: `GET`
**URL模式**: `/api/v1/roles/{role_id}/permissions`
**认证**: 需要JWT令牌
**描述**: 获取角色已分配的权限ID列表

**路径参数**:
- `role_id` (必需): 整数，角色ID

**成功响应示例**:
```json
[1, 2, 3, 4]
```

#### 分配角色权限

**HTTP方法**: `PUT`
**URL模式**: `/api/v1/roles/{role_id}/permissions`
**认证**: 需要JWT令牌 + role:assign_permission权限
**描述**: 全量覆盖角色的权限分配

**路径参数**:
- `role_id` (必需): 整数，角色ID

**请求体参数**:
- `permission_ids` (必需): 数组，权限ID列表

**成功响应示例**:
```json
{
  "success": true,
  "message": "权限分配成功"
}
```

### 权限管理接口

#### 获取权限树

**HTTP方法**: `GET`
**URL模式**: `/api/v1/permissions/tree`
**认证**: 需要JWT令牌
**描述**: 获取权限树（按菜单分组，每个菜单含子按钮权限）

**响应数据结构**:
- `id`: 整数，权限ID
- `name`: 字符串，权限名称
- `code`: 字符串，权限编码
- `type`: 字符串，类型
- `parent_id`: 整数，父权限ID
- `sort_order`: 整数，排序
- `children`: 数组，子权限列表

**成功响应示例**:
```json
[
  {
    "id": 1,
    "name": "待办事项管理",
    "code": "todo",
    "type": "menu",
    "parent_id": null,
    "sort_order": 1,
    "children": [
      {
        "id": 2,
        "name": "创建",
        "code": "todo:create",
        "type": "button",
        "parent_id": 1,
        "sort_order": 1
      }
    ]
  }
]
```

#### 获取所有权限

**HTTP方法**: `GET`
**URL模式**: `/api/v1/permissions/all`
**认证**: 需要JWT令牌
**描述**: 获取所有权限（扁平列表）

**成功响应示例**:
```json
[
  {
    "id": 1,
    "name": "待办事项管理",
    "code": "todo",
    "type": "menu",
    "parent_id": null,
    "sort_order": 1
  }
]
```

### 用户管理接口

#### 获取用户列表（分页）

**HTTP方法**: `GET`
**URL模式**: `/api/v1/users/`
**认证**: 需要JWT令牌 + user:manage权限
**描述**: 分页查询用户列表

**查询参数**:
- `page` (可选): 整数，页码，默认1
- `size` (可选): 整数，每页条数，默认20，最大100
- `keyword` (可选): 字符串，搜索关键词
- `org_id` (可选): 整数，机构筛选
- `is_active` (可选): 布尔值，状态筛选

**响应数据结构**:
- `items`: 数组，用户列表
- `total`: 整数，总数
- `page`: 整数，当前页
- `size`: 整数，每页大小
- `pages`: 整数，总页数

**成功响应示例**:
```json
{
  "items": [
    {
      "id": 1,
      "username": "admin",
      "real_name": "管理员",
      "phone": "13800000000",
      "org_id": 1,
      "org_name": "公司/技术部",
      "is_active": true,
      "is_admin": true,
      "roles": [
        {
          "id": 1,
          "name": "管理员",
          "code": "admin"
        }
      ],
      "created_at": "2024-01-01T00:00:00Z"
    }
  ],
  "total": 1,
  "page": 1,
  "size": 20,
  "pages": 1
}
```

#### 创建用户

**HTTP方法**: `POST`
**URL模式**: `/api/v1/users/`
**认证**: 需要JWT令牌 + user:create权限
**描述**: 创建新用户

**请求体参数**:
- `username` (必需): 字符串，用户名
- `password` (必需): 字符串，密码
- `real_name` (可选): 字符串，真实姓名
- `phone` (可选): 字符串，电话
- `org_id` (可选): 整数，机构ID
- `role_ids` (可选): 数组，角色ID列表

**成功响应示例**:
```json
{
  "id": 2,
  "username": "user001",
  "real_name": "用户001",
  "phone": null,
  "org_id": null,
  "org_name": null,
  "is_active": true,
  "is_admin": false,
  "roles": [],
  "created_at": "2024-01-01T00:00:00Z"
}
```

#### 更新用户信息

**HTTP方法**: `PUT`
**URL模式**: `/api/v1/users/{user_id}`
**认证**: 需要JWT令牌 + user:manage权限
**描述**: 更新用户信息（姓名、手机、机构）

**路径参数**:
- `user_id` (必需): 整数，用户ID

**请求体参数**:
- `username` (可选): 字符串，用户名
- `real_name` (可选): 字符串，真实姓名
- `phone` (可选): 字符串，电话
- `org_id` (可选): 整数，机构ID

**成功响应示例**:
```json
{
  "id": 2,
  "username": "user001",
  "real_name": "用户001（新）",
  "phone": null,
  "org_id": null,
  "org_name": null,
  "is_active": true,
  "is_admin": false,
  "roles": [],
  "created_at": "2024-01-01T00:00:00Z"
}
```

#### 启用/封存用户

**HTTP方法**: `PUT`
**URL模式**: `/api/v1/users/{user_id}/status`
**认证**: 需要JWT令牌 + user:manage权限
**描述**: 更新用户账号状态（启用/封存）

**路径参数**:
- `user_id` (必需): 整数，用户ID

**请求体参数**:
- `is_active` (必需): 布尔值，是否启用

**成功响应示例**:
```json
{
  "id": 2,
  "username": "user001",
  "real_name": "用户001（新）",
  "phone": null,
  "org_id": null,
  "org_name": null,
  "is_active": false,
  "is_admin": false,
  "roles": [],
  "created_at": "2024-01-01T00:00:00Z"
}
```

#### 重置密码

**HTTP方法**: `PUT`
**URL模式**: `/api/v1/users/{user_id}/reset-password`
**认证**: 需要JWT令牌 + user:reset_password权限
**描述**: 管理员重置用户密码

**路径参数**:
- `user_id` (必需): 整数，用户ID

**请求体参数**:
- `new_password` (必需): 字符串，新密码

**成功响应示例**:
```json
{
  "success": true,
  "message": "密码重置成功"
}
```

#### 分配用户角色

**HTTP方法**: `PUT`
**URL模式**: `/api/v1/users/{user_id}/roles`
**认证**: 需要JWT令牌 + user:assign_role权限
**描述**: 全量覆盖用户的角色分配

**路径参数**:
- `user_id` (必需): 整数，用户ID

**请求体参数**:
- `role_ids` (必需): 数组，角色ID列表

**成功响应示例**:
```json
{
  "id": 2,
  "username": "user001",
  "real_name": "用户001（新）",
  "phone": null,
  "org_id": null,
  "org_name": null,
  "is_active": false,
  "is_admin": false,
  "roles": [
    {
      "id": 1,
      "name": "管理员",
      "code": "admin"
    }
  ],
  "created_at": "2024-01-01T00:00:00Z"
}
```

#### 删除用户

**HTTP方法**: `DELETE`
**URL模式**: `/api/v1/users/{user_id}`
**认证**: 需要JWT令牌 + user:manage权限
**描述**: 删除用户

**路径参数**:
- `user_id` (必需): 整数，用户ID

**成功响应**: 204 No Content

### 工作类型接口

#### 获取工作类型列表

**HTTP方法**: `GET`
**URL模式**: `/api/v1/work-types`
**认证**: 需要JWT令牌
**描述**: 获取工作类型列表

**查询参数**:
- `include_inactive` (可选): 布尔值，默认false，是否包含停用项

**成功响应示例**:
```json
[
  {
    "id": 1,
    "name": "开发",
    "is_active": true,
    "sort_order": 1,
    "created_at": "2024-01-01T00:00:00Z"
  }
]
```

#### 创建工作类型

**HTTP方法**: `POST`
**URL模式**: `/api/v1/work-types`
**认证**: 需要JWT令牌 + work_type:manage权限
**描述**: 创建工作类型

**请求体参数**:
- `name` (必需): 字符串，工作类型名称
- `sort_order` (可选): 整数，排序
- `is_active` (可选): 布尔值，是否激活

**成功响应示例**:
```json
{
  "id": 2,
  "name": "测试",
  "is_active": true,
  "sort_order": 2,
  "created_at": "2024-01-01T00:00:00Z"
}
```

#### 更新工作类型

**HTTP方法**: `PUT`
**URL模式**: `/api/v1/work-types/{work_type_id}`
**认证**: 需要JWT令牌 + work_type:manage权限
**描述**: 更新工作类型

**路径参数**:
- `work_type_id` (必需): 整数，工作类型ID

**请求体参数**:
- `name` (可选): 字符串，工作类型名称
- `sort_order` (可选): 整数，排序
- `is_active` (可选): 布尔值，是否激活

**成功响应示例**:
```json
{
  "id": 2,
  "name": "测试（新）",
  "is_active": true,
  "sort_order": 3,
  "created_at": "2024-01-01T00:00:00Z"
}
```

#### 删除工作类型

**HTTP方法**: `DELETE`
**URL模式**: `/api/v1/work-types/{work_type_id}`
**认证**: 需要JWT令牌 + work_type:manage权限
**描述**: 删除未被待办引用的工作类型

**路径参数**:
- `work_type_id` (必需): 整数，工作类型ID

**成功响应**: 204 No Content

### AI周报接口

#### 保存AI周报总结

**HTTP方法**: `POST`
**URL模式**: `/api/v1/ai-summaries`
**认证**: 需要JWT令牌
**描述**: 保存用户通过AI生成的周报总结

**请求体参数**:
- `week_start` (必需): 字符串，周开始日期
- `week_end` (必需): 字符串，周结束日期
- `title` (必需): 字符串，标题
- `summary` (必需): 字符串，总结内容

**成功响应示例**:
```json
{
  "id": 1,
  "user_id": 1,
  "week_start": "2024-01-01",
  "week_end": "2024-01-07",
  "title": "第一周总结",
  "summary": "本周完成了...",
  "created_at": "2024-01-08T00:00:00Z"
}
```

#### 查询AI周报总结列表

**HTTP方法**: `GET`
**URL模式**: `/api/v1/ai-summaries`
**认证**: 需要JWT令牌
**描述**: 分页查询当前用户的AI周报总结列表

**查询参数**:
- `page` (可选): 整数，页码，默认1
- `size` (可选): 整数，每页条数，默认20，最大100

**成功响应示例**:
```json
{
  "items": [
    {
      "id": 1,
      "week_start": "2024-01-01",
      "week_end": "2024-01-07",
      "title": "第一周总结",
      "created_at": "2024-01-08T00:00:00Z"
    }
  ],
  "total": 1,
  "page": 1,
  "size": 20,
  "pages": 1
}
```

#### 查看AI周报总结详情

**HTTP方法**: `GET`
**URL模式**: `/api/v1/ai-summaries/{summary_id}`
**认证**: 需要JWT令牌
**描述**: 查看单条AI周报总结的完整内容

**路径参数**:
- `summary_id` (必需): 整数，总结ID

**成功响应示例**:
```json
{
  "id": 1,
  "user_id": 1,
  "week_start": "2024-01-01",
  "week_end": "2024-01-07",
  "title": "第一周总结",
  "summary": "本周完成了...",
  "created_at": "2024-01-08T00:00:00Z"
}
```

#### 删除AI周报总结

**HTTP方法**: `DELETE`
**URL模式**: `/api/v1/ai-summaries/{summary_id}`
**认证**: 需要JWT令牌
**描述**: 删除指定的AI周报总结

**路径参数**:
- `summary_id` (必需): 整数，总结ID

**成功响应示例**:
```json
{
  "success": true,
  "message": "删除成功"
}
```

### PDF工具接口

#### 转换文件为PDF

**HTTP方法**: `POST`
**URL模式**: `/api/v1/pdf/convert`
**认证**: 需要JWT令牌
**描述**: 上传Word/Excel/PDF文件，转换为PDF，可选加密或禁止复制

**表单参数**:
- `file` (必需): 文件，支持.doc/.docx/.xls/.xlsx/.pdf
- `encrypt` (可选): 布尔值，默认false，是否加密
- `disallow_copy` (可选): 布尔值，默认false，是否禁止复制内容
- `password` (可选): 字符串，加密密码

**成功响应**: PDF文件流，支持中文文件名

#### PDF转Word

**HTTP方法**: `POST`
**URL模式**: `/api/v1/pdf/to-word`
**认证**: 需要JWT令牌
**描述**: 上传PDF文件，转换为Word(.docx)文档

**表单参数**:
- `file` (必需): 文件，必须是PDF格式

**成功响应**: Word文档流，支持中文文件名

### 快捷入口接口

#### 获取快捷入口

**HTTP方法**: `GET`
**URL模式**: `/api/v1/quick-links`
**认证**: 需要JWT令牌
**描述**: 获取全局快捷入口；管理员可查看停用项

**查询参数**:
- `include_inactive` (可选): 布尔值，默认false，是否包含停用项

**成功响应示例**:
```json
[
  {
    "id": 1,
    "name": "待办事项",
    "url": "/tasks",
    "icon": "task",
    "sort_order": 1,
    "is_active": true,
    "created_by": 1,
    "created_at": "2024-01-01T00:00:00Z"
  }
]
```

#### 新增快捷入口

**HTTP方法**: `POST`
**URL模式**: `/api/v1/quick-links`
**认证**: 需要JWT令牌 + 管理员权限
**描述**: 管理员创建全局快捷入口

**请求体参数**:
- `name` (必需): 字符串，名称
- `url` (必需): 字符串，链接地址
- `icon` (可选): 字符串，图标
- `sort_order` (可选): 整数，排序
- `is_active` (可选): 布尔值，默认true，是否激活

**成功响应示例**:
```json
{
  "id": 2,
  "name": "用户管理",
  "url": "/users",
  "icon": "user",
  "sort_order": 2,
  "is_active": true,
  "created_by": 1,
  "created_at": "2024-01-01T00:00:00Z"
}
```

#### 更新快捷入口

**HTTP方法**: `PUT`
**URL模式**: `/api/v1/quick-links/{link_id}`
**认证**: 需要JWT令牌 + 管理员权限
**描述**: 管理员更新全局快捷入口

**路径参数**:
- `link_id` (必需): 整数，链接ID

**请求体参数**:
- `name` (可选): 字符串，名称
- `url` (可选): 字符串，链接地址
- `icon` (可选): 字符串，图标
- `sort_order` (可选): 整数，排序
- `is_active` (可选): 布尔值，是否激活

**成功响应示例**:
```json
{
  "id": 2,
  "name": "用户管理（新）",
  "url": "/users",
  "icon": "user",
  "sort_order": 2,
  "is_active": true,
  "created_by": 1,
  "created_at": "2024-01-01T00:00:00Z"
}
```

#### 删除快捷入口

**HTTP方法**: `DELETE`
**URL模式**: `/api/v1/quick-links/{link_id}`
**认证**: 需要JWT令牌 + 管理员权限
**描述**: 管理员删除全局快捷入口

**路径参数**:
- `link_id` (必需): 整数，链接ID

**成功响应**: 204 No Content

### 待办事项接口

#### 获取待办事项

**HTTP方法**: `GET`
**URL模式**: `/api/v1/todos/`
**认证**: 需要JWT令牌
**描述**: 根据当前用户角色返回可见的待办事项列表，含进度日志，按优先级和创建时间排序

**成功响应示例**:
```json
[
  {
    "id": 1,
    "text": "完成项目需求分析",
    "completed": false,
    "week_day": 1,
    "completed_at": null,
    "hidden": false,
    "status": "active",
    "started_at": "2024-01-15T10:30:00Z",
    "priority": 1,
    "progress_logs": [],
    "assignees": [
      {
        "id": 1,
        "username": "admin",
        "real_name": "管理员"
      }
    ],
    "org_id": 1,
    "work_type_id": 1
  }
]
```

#### 创建待办事项

**HTTP方法**: `POST`
**URL模式**: `/api/v1/todos/`
**认证**: 需要JWT令牌
**描述**: 创建新的待办事项，初始状态为pending。自动将当前用户设为创建人和负责人。

**请求体参数**:
- `text` (必需): 字符串，长度1-500字符，任务内容
- `work_type_id` (可选): 整数，工作类型ID

**成功响应示例**:
```json
{
  "id": 2,
  "text": "编写API文档",
  "completed": false,
  "week_day": null,
  "completed_at": null,
  "hidden": false,
  "status": "pending",
  "started_at": null,
  "priority": 1,
  "progress_logs": [],
  "assignees": [
  {
    "id": 1,
    "username": "admin",
    "real_name": "管理员"
  }
],
"org_id": 1,
"work_type_id": null
}
```

#### 更新待办事项

**HTTP方法**: `PUT`
**URL模式**: `/api/v1/todos/{todo_id}`
**认证**: 需要JWT令牌
**描述**: 按字段部分更新待办事项，未传字段保持不变

**路径参数**:
- `todo_id` (必需): 整数，任务ID

**请求体参数**:
- `text`: 字符串，长度1-500字符，任务内容
- `completed`: 布尔值，是否完成
- `week_day`: 整数，1-7之间的星期数
- `hidden`: 布尔值，是否隐藏
- `status`: 字符串，状态值（pending/active）
- `priority`: 整数，优先级（≥1）
- `work_type_id`: 整数，工作类型ID

**成功响应示例**:
```json
{
  "id": 1,
  "text": "完成项目需求分析（新）",
  "completed": true,
  "week_day": 1,
  "completed_at": "2024-01-15T14:30:00Z",
  "hidden": false,
  "status": "active",
  "started_at": "2024-01-15T10:30:00Z",
  "priority": 2,
  "progress_logs": [],
  "assignees": [
    {
      "id": 1,
      "username": "admin",
      "real_name": "管理员"
    }
  ],
  "org_id": 1,
  "work_type_id": 1
}
```

#### 删除待办事项

**HTTP方法**: `DELETE`
**URL模式**: `/api/v1/todos/{todo_id}`
**认证**: 需要JWT令牌
**描述**: 删除指定待办事项及其所有进度日志和附件

**路径参数**:
- `todo_id` (必需): 整数，任务ID

**成功响应**: 204 No Content

#### 批量更新排序优先级

**HTTP方法**: `POST`
**URL模式**: `/api/v1/todos/reorder`
**认证**: 需要JWT令牌
**描述**: 根据拖拽结果批量更新待办事项的priority字段

**请求体参数**:
```json
[
  {
    "id": 1,
    "priority": 2
  },
  {
    "id": 2,
    "priority": 1
  }
]
```

**成功响应示例**:
```json
{
  "success": true,
  "message": "排序已保存"
}
```

#### 设置任务负责人

**HTTP方法**: `PUT`
**URL模式**: `/api/v1/todos/{todo_id}/assignees`
**认证**: 需要JWT令牌
**描述**: 设置指定任务的负责人列表（全量替换）

**路径参数**:
- `todo_id` (必需): 整数，任务ID

**请求体参数**:
- `user_ids` (必需): 数组，用户ID列表

**成功响应示例**:
```json
{
  "id": 1,
  "text": "完成项目需求分析（新）",
  "completed": true,
  "week_day": 1,
  "completed_at": "2024-01-15T14:30:00Z",
  "hidden": false,
  "status": "active",
  "started_at": "2024-01-15T10:30:00Z",
  "priority": 2,
  "progress_logs": [],
  "assignees": [
    {
      "id": 1,
      "username": "admin",
      "real_name": "管理员"
    },
    {
      "id": 2,
      "username": "user001",
      "real_name": "用户001"
    }
  ],
  "org_id": 1,
  "work_type_id": 1
}
```

#### 获取任务所属部门成员

**HTTP方法**: `GET`
**URL模式**: `/api/v1/todos/{todo_id}/department-members`
**认证**: 需要JWT令牌
**描述**: 返回任务所属部门的活跃成员，用于多选负责人

**路径参数**:
- `todo_id` (必需): 整数，任务ID

**成功响应示例**:
```json
[
  {
    "id": 1,
    "username": "admin",
    "real_name": "管理员"
  }
]
```

#### 退回待实施

**HTTP方法**: `PUT`
**URL模式**: `/api/v1/todos/{todo_id}/return-to-pending`
**认证**: 需要JWT令牌
**描述**: 管理员或部门负责人可将未填写进度日志的任务退回待实施

**路径参数**:
- `todo_id` (必需): 整数，任务ID

**成功响应示例**:
```json
{
  "id": 1,
  "text": "完成项目需求分析",
  "completed": false,
  "week_day": 1,
  "completed_at": null,
  "hidden": false,
  "status": "pending",
  "started_at": "2024-01-15T10:30:00Z",
  "priority": 1,
  "progress_logs": [],
  "assignees": [
    {
      "id": 1,
      "username": "admin",
      "real_name": "管理员"
    }
  ],
  "org_id": 1,
  "work_type_id": 1
}
```

#### 添加任务进度日志

**HTTP方法**: `POST`
**URL模式**: `/api/v1/todos/{todo_id}/progress`
**认证**: 需要JWT令牌
**描述**: 为指定待办事项新增一条进度日志，可同时上传多个附件

**路径参数**:
- `todo_id` (必需): 整数，任务ID

**表单参数**:
- `content` (必需): 字符串，长度1-2000字符，进度内容
- `files` (可选): 文件数组，支持多文件上传

**成功响应示例**:
```json
{
  "id": 3,
  "todo_id": 1,
  "content": "开始编写核心代码",
  "created_at": "2024-01-15T15:00:00Z",
  "updated_at": null,
  "attachments": []
}
```

#### 更新任务进度日志

**HTTP方法**: `PUT`
**URL模式**: `/api/v1/todos/{todo_id}/progress/{log_id}`
**认证**: 需要JWT令牌
**描述**: 修改指定进度日志的内容，可同时追加新附件

**路径参数**:
- `todo_id` (必需): 整数，任务ID
- `log_id` (必需): 整数，进度日志ID

**表单参数**:
- `content` (必需): 字符串，长度1-2000字符，进度内容
- `files` (可选): 文件数组，支持多文件上传

**成功响应示例**:
```json
{
  "id": 3,
  "todo_id": 1,
  "content": "完成核心代码编写",
  "created_at": "2024-01-15T15:00:00Z",
  "updated_at": "2024-01-15T16:00:00Z",
  "attachments": []
}
```

#### 删除单个附件

**HTTP方法**: `DELETE`
**URL模式**: `/api/v1/todos/{todo_id}/progress/{log_id}/attachments/{attachment_id}`
**认证**: 需要JWT令牌
**描述**: 软删除指定附件（标记为已删除，不删除物理文件，前端不再显示）

**路径参数**:
- `todo_id` (必需): 整数，任务ID
- `log_id` (必需): 整数，进度日志ID
- `attachment_id` (必需): 整数，附件ID

**成功响应示例**:
```json
{
  "success": true,
  "message": "附件已删除"
}
```

#### 附件拖拽排序

**HTTP方法**: `POST`
**URL模式**: `/api/v1/todos/{todo_id}/progress/{log_id}/attachments/reorder`
**认证**: 需要JWT令牌
**描述**: 批量更新同一进度日志内附件的sort_order字段

**路径参数**:
- `todo_id` (必需): 整数，任务ID
- `log_id` (必需): 整数，进度日志ID

**请求体参数**:
- `items` (必需): 数组，附件排序项列表

**成功响应示例**:
```json
{
  "success": true,
  "message": "附件排序已保存"
}
```

#### 下载/预览附件

**HTTP方法**: `GET`
**URL模式**: `/api/v1/todos/{todo_id}/progress/{log_id}/attachments/{attachment_id}`
**认证**: 需要JWT令牌
**描述**: 下载或内联预览指定附件

**路径参数**:
- `todo_id` (必需): 整数，任务ID
- `log_id` (必需): 整数，进度日志ID
- `attachment_id` (必需): 整数，附件ID

**查询参数**:
- `inline` (可选): 布尔值，默认false，true时尝试浏览器内联预览

**成功响应**: 文件流，支持内联预览和下载两种模式

#### 预览.doc文件（转换为HTML）

**HTTP方法**: `GET`
**URL模式**: `/api/v1/todos/{todo_id}/progress/{log_id}/attachments/{attachment_id}/doc-html`
**认证**: 需要JWT令牌
**描述**: 将.doc文件通过Word COM转换为HTML，用于前端在线预览

**路径参数**:
- `todo_id` (必需): 整数，任务ID
- `log_id` (必需): 整数，进度日志ID
- `attachment_id` (必需): 整数，附件ID

**成功响应**: HTML内容，用于浏览器内联预览

#### 获取本周工作报告

**HTTP方法**: `GET`
**URL模式**: `/api/v1/todos/weekly-report`
**认证**: 需要JWT令牌
**描述**: 返回本周进行中和已完成的任务数据，用于展示和生成周报

**成功响应示例**:
```json
{
  "week_start": "2024-01-15",
  "week_end": "2024-01-21",
  "active": [],
  "completed": []
}
```

**章节来源**
- [backend/api/v1/endpoints/auth.py:88-292](file://backend/api/v1/endpoints/auth.py#L88-L292)
- [backend/api/v1/endpoints/organizations.py:22-150](file://backend/api/v1/endpoints/organizations.py#L22-L150)
- [backend/api/v1/endpoints/roles.py:22-182](file://backend/api/v1/endpoints/roles.py#L22-L182)
- [backend/api/v1/endpoints/permissions.py:15-65](file://backend/api/v1/endpoints/permissions.py#L15-L65)
- [backend/api/v1/endpoints/users.py:54-253](file://backend/api/v1/endpoints/users.py#L54-L253)
- [backend/api/v1/endpoints/work_types.py:16-82](file://backend/api/v1/endpoints/work_types.py#L16-L82)
- [backend/api/v1/endpoints/ai_weekly_summary.py:25-90](file://backend/api/v1/endpoints/ai_weekly_summary.py#L25-L90)
- [backend/api/v1/endpoints/pdf_tools.py:39-240](file://backend/api/v1/endpoints/pdf_tools.py#L39-L240)
- [backend/api/v1/endpoints/quick_links.py:20-77](file://backend/api/v1/endpoints/quick_links.py#L20-L77)
- [backend/api/v1/endpoints/todos.py:94-800](file://backend/api/v1/endpoints/todos.py#L94-L800)

## 数据模型

### RBAC权限模型

```mermaid
erDiagram
USER {
bigint id PK
varchar username
varchar password_hash
varchar real_name
varchar phone
boolean is_active
boolean is_admin
bigint org_id FK
datetime created_at
}
ORGANIZATION {
bigint id PK
varchar name
varchar type
bigint parent_id FK
int sort_order
boolean is_active
datetime created_at
}
ROLE {
bigint id PK
varchar name
varchar code
varchar description
int sort_order
boolean is_active
datetime created_at
}
PERMISSION {
bigint id PK
varchar name
varchar code
varchar type
bigint parent_id FK
int sort_order
datetime created_at
}
USER_ROLE {
bigint user_id FK
bigint role_id FK
PK (user_id, role_id)
}
ROLE_PERMISSION {
bigint role_id FK
bigint permission_id FK
PK (role_id, permission_id)
}
ORGANIZATION ||--o{ USER : "包含"
USER ||--o{ USER_ROLE : "拥有"
ROLE ||--o{ ROLE_PERMISSION : "拥有"
PERMISSION ||--o{ ROLE_PERMISSION : "被拥有"
```

**图表来源**
- [backend/models/user.py](file://backend/models/user.py)
- [backend/models/organization.py](file://backend/models/organization.py)
- [backend/models/role.py](file://backend/models/role.py)
- [backend/models/permission.py](file://backend/models/permission.py)

### 任务管理模型

```mermaid
erDiagram
TODO {
bigint id PK
varchar text
boolean completed
int week_day
datetime completed_at
boolean hidden
varchar status
datetime started_at
int priority
bigint org_id FK
bigint work_type_id FK
bigint created_by FK
bigint assigned_to FK
datetime created_at
datetime updated_at
int version
}
PROGRESS_LOG {
bigint id PK
bigint todo_id FK
text content
datetime created_at
datetime updated_at
}
PROGRESS_LOG_ATTACHMENT {
bigint id PK
bigint log_id FK
varchar file_name
varchar file_path
varchar file_type
int sort_order
datetime created_at
}
WORK_TYPE {
bigint id PK
varchar name
boolean is_active
int sort_order
datetime created_at
}
USER ||--o{ TODO : "创建"
USER ||--o{ TODO : "负责"
ORGANIZATION ||--o{ TODO : "包含"
WORK_TYPE ||--o{ TODO : "分类"
TODO ||--o{ PROGRESS_LOG : "包含"
PROGRESS_LOG ||--o{ PROGRESS_LOG_ATTACHMENT : "包含"
```

**图表来源**
- [backend/models/todo.py](file://backend/models/todo.py)
- [backend/models/work_type.py](file://backend/models/work_type.py)

### Pydantic数据模型

系统使用Pydantic定义了完整的数据验证模型，确保请求和响应数据的完整性。**新增了完整的RBAC数据模型，包括用户、角色、权限、组织等实体的序列化模型**。

**章节来源**
- [backend/models/todo.py:11-81](file://backend/models/todo.py#L11-L81)
- [backend/models/organization.py](file://backend/models/organization.py)
- [backend/models/role.py](file://backend/models/role.py)
- [backend/models/permission.py](file://backend/models/permission.py)
- [backend/schemas/todo.py:1-130](file://backend/schemas/todo.py#L1-L130)

## 认证与授权

### 认证机制

系统采用JWT（JSON Web Token）进行身份认证，支持以下认证流程：

1. **验证码获取**: 用户访问登录页面前先获取验证码
2. **用户登录**: 提交用户名、密码、验证码，服务器验证后返回JWT令牌
3. **令牌刷新**: 使用refresh_token获取新的access_token
4. **权限验证**: 每个受保护的API请求都需要携带有效的JWT令牌

### 授权机制

系统实现了完整的RBAC（基于角色的访问控制）权限管理体系：

#### 权限层级
- **系统权限**: 系统级别的操作权限
- **业务权限**: 具体业务功能的操作权限
- **数据权限**: 针对具体数据的操作权限

#### 角色类型
- **管理员**: 拥有系统最高权限
- **部门管理者**: 拥有本部门数据的操作权限
- **普通用户**: 基本的业务操作权限

#### 权限控制点
- **API级别**: 基于JWT令牌的用户身份验证
- **业务级别**: 基于角色和权限的业务逻辑控制
- **数据级别**: 基于用户组织架构的数据访问控制

### 安全特性

1. **JWT令牌管理**: 支持access_token和refresh_token双令牌机制
2. **权限缓存**: 用户权限信息在会话期间缓存，提高性能
3. **频率限制**: 对验证码获取和登录操作实施频率限制
4. **文件安全**: PDF转换和文件上传实施安全检查
5. **CORS配置**: 支持跨域资源共享的安全配置

**章节来源**
- [backend/api/v1/endpoints/auth.py:100-153](file://backend/api/v1/endpoints/auth.py#L100-L153)
- [backend/core/app.py:96-111](file://backend/core/app.py#L96-L111)

## 错误处理

### HTTP状态码

| 状态码 | 描述 | 使用场景 |
|--------|------|----------|
| 200 | OK | GET请求成功 |
| 201 | Created | POST请求成功创建资源 |
| 204 | No Content | DELETE请求成功删除资源 |
| 400 | Bad Request | 请求参数验证失败 |
| 401 | Unauthorized | 未认证或令牌无效 |
| 403 | Forbidden | 权限不足 |
| 404 | Not Found | 资源不存在 |
| 409 | Conflict | 资源冲突（如用户名已存在） |
| 413 | Payload Too Large | 请求体过大 |
| 429 | Too Many Requests | 请求过于频繁 |
| 500 | Internal Server Error | 服务器内部错误 |
| 502 | Bad Gateway | 外部服务调用失败 |
| 503 | Service Unavailable | 服务不可用 |

### 错误响应格式

```json
{
  "success": false,
  "message": "错误描述",
  "error": "错误详情"
}
```

### 全局异常处理

应用实现了全局异常处理器，统一处理未捕获的异常，返回标准化的错误响应。

**章节来源**
- [backend/core/app.py:112-124](file://backend/core/app.py#L112-L124)

## 性能考虑

### 数据库优化
- **异步连接池**: 使用SQLAlchemy异步引擎，支持高并发
- **连接池配置**: pool_size=10, max_overflow=20
- **延迟加载**: 使用selectinload优化关联查询
- **批量操作**: 排序更新使用批量UPDATE减少查询次数
- **级联删除**: 进度日志删除时自动清理附件

### API优化
- **异步处理**: 所有API端点使用async/await
- **数据验证**: Pydantic模型提供快速数据验证
- **文件流传输**: 附件下载使用FileResponse直接传输文件流
- **MIME类型检测**: 自动识别文件类型决定下载或预览模式
- **权限缓存**: 用户权限信息在会话期间缓存

### 安全优化
- **频率限制**: 对敏感操作实施频率限制
- **文件大小限制**: 防止大文件占用存储空间
- **文件类型验证**: 严格的安全文件类型白名单
- **CORS配置**: 安全的跨域资源共享配置

### 前端优化
- **HTTP客户端**: 使用Axios统一处理请求和响应
- **错误处理**: 响应拦截器统一处理错误
- **类型安全**: TypeScript提供编译时类型检查
- **文件预览**: 支持PDF、图片等文件的内联预览

**章节来源**
- [backend/core/database.py:10-26](file://backend/core/database.py#L10-L26)
- [backend/api/v1/endpoints/pdf_tools.py:77-96](file://backend/api/v1/endpoints/pdf_tools.py#L77-L96)

## 客户端实现指南

### 前端集成

#### HTTP客户端配置
```typescript
const http = axios.create({
  baseURL: '/api/v1',
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// 添加JWT令牌拦截器
http.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});
```

#### 认证流程
```typescript
// 登录
export async function login(username: string, password: string, captchaId: string, captchaText: string) {
  const { data } = await http.post('/auth/login', {
    username,
    password,
    captcha_id: captchaId,
    captcha_text: captchaText
  });
  
  // 存储令牌
  localStorage.setItem('access_token', data.access_token);
  localStorage.setItem('refresh_token', data.refresh_token);
  
  return data;
}

// 刷新令牌
export async function refreshToken() {
  const refreshToken = localStorage.getItem('refresh_token');
  if (!refreshToken) return null;
  
  try {
    const { data } = await http.post('/auth/refresh', { refresh_token: refreshToken });
    localStorage.setItem('access_token', data.access_token);
    return data.access_token;
  } catch (error) {
    // 刷新失败，清除本地存储
    localStorage.removeItem('access_token');
    localStorage.removeItem('refresh_token');
    return null;
  }
}
```

#### RBAC权限检查
```typescript
// 检查用户权限
export function hasPermission(permission: string): boolean {
  const user = getUserFromStorage();
  return user?.permissions?.includes(permission) || false;
}

// 检查角色
export function hasRole(role: string): boolean {
  const user = getUserFromStorage();
  return user?.role_names?.includes(role) || false;
}

// 权限装饰器
export function requirePermission(permission: string) {
  return function(target: any, propertyKey: string, descriptor: PropertyDescriptor) {
    const originalMethod = descriptor.value;
    
    descriptor.value = function(...args: any[]) {
      if (!hasPermission(permission)) {
        throw new Error('权限不足');
      }
      return originalMethod.apply(this, args);
    };
    
    return descriptor;
  };
}
```

#### 文件上传处理
```typescript
// PDF转换
export async function convertToPdf(file: File, options: ConvertOptions = {}) {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('encrypt', options.encrypt ? 'true' : 'false');
  formData.append('disallow_copy', options.disallowCopy ? 'true' : 'false');
  if (options.password) {
    formData.append('password', options.password);
  }
  
  const response = await http.post('/pdf/convert', formData, {
    responseType: 'blob'
  });
  
  return response.data;
}

// 附件上传
export async function uploadAttachment(todoId: number, content: string, files: File[]) {
  const formData = new FormData();
  formData.append('content', content);
  files.forEach(file => {
    formData.append('files', file);
  });
  
  const { data } = await http.post(`/todos/${todoId}/progress`, formData, {
    headers: {
      'Content-Type': 'multipart/form-data'
    }
  });
  
  return data;
}
```

### 最佳实践

1. **错误处理**: 始终检查API响应状态，处理401、403等权限错误
2. **令牌管理**: 实现自动刷新机制，处理令牌过期
3. **权限控制**: 在前端也进行基本的权限检查
4. **数据验证**: 在客户端也进行基本的数据验证
5. **缓存策略**: 实现适当的本地缓存机制
6. **重试机制**: 对网络请求实现指数退避重试
7. **超时设置**: 合理设置请求超时时间
8. **文件安全**: 在客户端验证文件类型和大小
9. **内存管理**: 大文件上传时注意内存使用
10. **用户体验**: 提供上传进度反馈和取消功能

**章节来源**
- [frontend/src/api/auth.ts](file://frontend/src/api/auth.ts)
- [frontend/src/api/http.ts:1-24](file://frontend/src/api/http.ts#L1-L24)
- [frontend/src/api/userManage.ts](file://frontend/src/api/userManage.ts)
- [frontend/src/api/organization.ts](file://frontend/src/api/organization.ts)
- [frontend/src/api/role.ts](file://frontend/src/api/role.ts)
- [frontend/src/api/permission.ts](file://frontend/src/api/permission.ts)
- [frontend/src/api/pdf.ts](file://frontend/src/api/pdf.ts)
- [frontend/src/api/todo.ts:1-66](file://frontend/src/api/todo.ts#L1-L66)

## 故障排除

### 常见问题

#### 认证相关问题
- **症状**: 401错误，令牌无效
- **解决方案**: 检查令牌格式和有效期，必要时刷新令牌

#### 权限相关问题
- **症状**: 403错误，权限不足
- **解决方案**: 检查用户角色和权限配置

#### 数据库连接问题
- **症状**: 500错误，数据库连接失败
- **解决方案**: 检查数据库配置和连接字符串

#### 文件上传问题
- **症状**: 400错误，文件类型不支持或文件过大
- **解决方案**: 检查文件类型白名单和大小限制

#### PDF转换问题
- **症状**: 500错误，转换失败
- **解决方案**: 检查PDF转换服务和文件格式

#### CORS跨域问题
- **症状**: 浏览器控制台显示CORS错误
- **解决方案**: 检查CORS配置和允许的源

### 调试技巧

1. **查看网络请求**: 使用浏览器开发者工具监控API请求
2. **启用调试模式**: 设置`debug=True`获取详细错误信息
3. **检查日志**: 查看服务器日志获取错误堆栈
4. **单元测试**: 编写测试用例验证API行为
5. **权限验证**: 使用权限检查工具验证RBAC配置
6. **文件权限**: 确保上传目录具有正确的读写权限

**章节来源**
- [backend/core/config.py:6-47](file://backend/core/config.py#L6-L47)
- [backend/core/app.py:112-124](file://backend/core/app.py#L112-L124)

## 结论

本API文档详细介绍了待办事项管理系统的完整接口规范，包括基础CRUD操作、批量排序更新、进度日志管理、**新增的附件管理功能**以及AI周报生成功能。**系统现已扩展为完整的RBAC权限管理体系，支持认证、组织、角色、权限、用户管理等企业级功能**。

### 主要特性
- **完整的RESTful设计**: 符合HTTP标准和REST原则
- **异步架构**: 支持高并发和高性能
- **数据验证**: 使用Pydantic确保数据完整性
- **错误处理**: 统一的错误响应格式
- **类型安全**: 前后端都提供类型定义
- **附件管理**: 支持多文件上传、下载、预览和删除
- **文件安全**: 类型白名单和大小限制
- **RBAC权限管理**: 完整的企业级权限控制体系
- **JWT认证**: 安全的令牌认证机制
- **PDF工具**: 支持文件格式转换和安全处理

### RBAC权限管理功能亮点
- **多层级权限**: 支持系统权限、业务权限、数据权限
- **灵活的角色管理**: 支持角色创建、更新、删除和权限分配
- **细粒度的权限控制**: 基于JWT令牌的实时权限验证
- **组织架构集成**: 权限与组织架构紧密结合
- **权限缓存**: 提高权限检查性能
- **安全的令牌管理**: 支持令牌刷新和频率限制

### PDF工具功能亮点
- **多格式支持**: 支持Word、Excel、PDF等多种格式转换
- **安全处理**: 支持文件加密和内容复制限制
- **异步处理**: CPU密集型转换操作异步执行
- **临时文件管理**: 自动清理转换过程中的临时文件
- **中文文件名支持**: RFC 5987编码支持中文文件名显示

### 建议改进
1. **增强安全性**: 实现更严格的令牌管理和权限验证
2. **性能优化**: 实现缓存和连接池优化
3. **监控告警**: 添加API监控和性能指标
4. **文档完善**: 自动生成OpenAPI文档
5. **文件扫描**: 添加病毒扫描和恶意文件检测
6. **CDN集成**: 支持云存储和CDN加速
7. **审计日志**: 添加完整的操作审计功能
8. **多租户支持**: 扩展为支持多租户的架构