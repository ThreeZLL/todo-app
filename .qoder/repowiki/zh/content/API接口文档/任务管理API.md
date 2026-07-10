# 任务管理API

<cite>
**本文引用的文件**
- [backend/api/v1/endpoints/todos.py](file://backend/api/v1/endpoints/todos.py)
- [backend/crud/todo.py](file://backend/crud/todo.py)
- [backend/models/todo.py](file://backend/models/todo.py)
- [backend/schemas/todo.py](file://backend/schemas/todo.py)
- [backend/core/access.py](file://backend/core/access.py)
- [backend/core/exceptions.py](file://backend/core/exceptions.py)
- [backend/core/deps.py](file://backend/core/deps.py)
- [backend/core/app.py](file://backend/core/app.py)
- [backend/core/config.py](file://backend/core/config.py)
- [backend/core/database.py](file://backend/core/database.py)
- [frontend/src/api/todo.ts](file://frontend/src/api/todo.ts)
- [frontend/src/api/http.ts](file://frontend/src/api/http.ts)
- [frontend/src/types/todo.ts](file://frontend/src/types/todo.ts)
- [main.py](file://main.py)
</cite>

## 更新摘要
**变更内容**
- 新增乐观锁支持，防止并发更新冲突
- 实现部门级访问控制和RBAC权限系统
- 增强任务分配功能，支持多负责人管理
- 完善附件管理系统，支持文件上传、下载和排序
- 新增工作类型管理和操作日志功能
- 更新认证机制，支持JWT令牌验证

## 目录
1. [简介](#简介)
2. [项目结构](#项目结构)
3. [核心组件](#核心组件)
4. [架构总览](#架构总览)
5. [详细接口文档](#详细接口文档)
6. [依赖关系分析](#依赖关系分析)
7. [性能与并发特性](#性能与并发特性)
8. [故障排查指南](#故障排查指南)
9. [结论](#结论)

## 简介
本文件为任务管理相关的API接口文档，覆盖以下核心接口：
- GET /api/v1/todos：获取所有任务
- POST /api/v1/todos：创建任务
- PUT /api/v1/todos/{id}：更新任务
- DELETE /api/v1/todos/{id}：删除任务
- PUT /api/v1/todos/{id}/assignees：设置任务负责人
- GET /api/v1/todos/{id}/department-members：获取部门成员
- PUT /api/v1/todos/{id}/return-to-pending：退回待实施
- POST /api/v1/todos/reorder：批量更新排序优先级
- POST /api/v1/todos/{id}/progress：添加任务进度日志
- PUT /api/v1/todos/{id}/progress/{log_id}：更新任务进度日志
- DELETE /api/v1/todos/{id}/progress/{log_id}/attachments/{attachment_id}：删除附件
- POST /api/v1/todos/{id}/progress/{log_id}/attachments/reorder：附件排序
- GET /api/v1/todos/{id}/progress/{log_id}/attachments/{attachment_id}：下载/预览附件
- GET /api/v1/weekly-report：获取本周工作报告
- POST /api/v1/weekly-summary：AI生成周工作总结

文档包含请求参数、响应格式、状态码说明、错误处理、数据验证规则、业务约束、调用示例与调试技巧。

## 项目结构
后端采用FastAPI + SQLAlchemy异步ORM，按领域分层组织：
- 核心层：应用工厂、配置、数据库连接、权限控制
- API层：v1版本路由与端点，包含任务管理、权限控制、工作类型管理
- 业务层：CRUD操作封装，支持乐观锁、附件管理、操作日志
- 模型层：SQLAlchemy ORM模型，包含任务、进度日志、附件、操作日志
- 模式层：Pydantic数据校验模型，支持版本控制和权限验证
- 前端层：Axios封装的HTTP客户端与类型定义

```mermaid
graph TB
subgraph "前端"
FE_HTTP["frontend/src/api/http.ts<br/>Axios封装"]
FE_API["frontend/src/api/todo.ts<br/>API封装"]
FE_TYPES["frontend/src/types/todo.ts<br/>类型定义"]
end
subgraph "后端"
APP["backend/core/app.py<br/>应用工厂"]
CFG["backend/core/config.py<br/>配置"]
DB["backend/core/database.py<br/>异步数据库"]
ACCESS["backend/core/access.py<br/>权限控制"]
EXCEPTIONS["backend/core/exceptions.py<br/>异常处理"]
DEPS["backend/core/deps.py<br/>依赖注入"]
MODELS["backend/models/todo.py<br/>ORM模型"]
SCHEMAS["backend/schemas/todo.py<br/>数据模式"]
CRUD["backend/crud/todo.py<br/>CRUD封装"]
ROUTER["backend/api/v1/endpoints/todos.py<br/>路由与端点"]
end
FE_HTTP --> FE_API
FE_API --> FE_TYPES
FE_API --> FE_HTTP
APP --> ROUTER
ROUTER --> CRUD
CRUD --> MODELS
CRUD --> SCHEMAS
ROUTER --> ACCESS
ROUTER --> EXCEPTIONS
ROUTER --> DEPS
CRUD --> ACCESS
CRUD --> EXCEPTIONS
ROUTER --> DB
APP --> CFG
DB --> CFG
```

**图表来源**
- [backend/core/app.py:13-78](file://backend/core/app.py#L13-L78)
- [backend/api/v1/endpoints/todos.py:17-43](file://backend/api/v1/endpoints/todos.py#L17-L43)
- [backend/crud/todo.py:13-24](file://backend/crud/todo.py#L13-L24)
- [backend/models/todo.py:19-180](file://backend/models/todo.py#L19-L180)
- [backend/schemas/todo.py:67-122](file://backend/schemas/todo.py#L67-L122)
- [backend/core/access.py:17-60](file://backend/core/access.py#L17-L60)
- [backend/core/exceptions.py:4-19](file://backend/core/exceptions.py#L4-L19)
- [backend/core/deps.py:16-66](file://backend/core/deps.py#L16-L66)

**章节来源**
- [backend/core/app.py:13-78](file://backend/core/app.py#L13-L78)
- [backend/api/v1/endpoints/todos.py:17-43](file://backend/api/v1/endpoints/todos.py#L17-L43)
- [backend/crud/todo.py:13-24](file://backend/crud/todo.py#L13-L24)
- [backend/models/todo.py:19-180](file://backend/models/todo.py#L19-L180)
- [backend/schemas/todo.py:67-122](file://backend/schemas/todo.py#L67-L122)
- [backend/core/access.py:17-60](file://backend/core/access.py#L17-L60)
- [backend/core/exceptions.py:4-19](file://backend/core/exceptions.py#L4-L19)
- [backend/core/deps.py:16-66](file://backend/core/deps.py#L16-L66)

## 核心组件
- **应用工厂与路由注册**：集中注册CORS、路由、全局异常处理、健康检查与静态文件服务。
- **认证与权限控制**：JWT令牌验证，基于RBAC的部门级访问控制，支持管理员、部门管理者、任务负责人三种角色。
- **数据库依赖注入**：提供异步会话，自动提交/回滚事务。
- **乐观锁机制**：通过version字段防止并发更新冲突，支持VersionConflictError异常处理。
- **CRUD封装**：封装数据库读写逻辑，支持附件管理、操作日志、软删除。
- **数据模式**：使用Pydantic进行请求/响应数据校验与序列化，支持版本控制。
- **ORM模型**：定义todos、progress_logs、progress_log_attachments、todo_operation_logs表结构及关系。
- **前端HTTP封装**：统一baseURL、超时、错误拦截，支持文件上传和下载。

**章节来源**
- [backend/core/app.py:13-78](file://backend/core/app.py#L13-L78)
- [backend/core/deps.py:16-66](file://backend/core/deps.py#L16-L66)
- [backend/core/access.py:17-60](file://backend/core/access.py#L17-L60)
- [backend/core/exceptions.py:4-19](file://backend/core/exceptions.py#L4-L19)
- [backend/crud/todo.py:13-24](file://backend/crud/todo.py#L13-L24)
- [backend/schemas/todo.py:67-122](file://backend/schemas/todo.py#L67-L122)
- [backend/models/todo.py:19-180](file://backend/models/todo.py#L19-L180)
- [frontend/src/api/http.ts:1-23](file://frontend/src/api/http.ts#L1-L23)

## 架构总览
后端采用分层架构，API端点通过依赖注入获取数据库会话和当前用户，调用CRUD层完成业务逻辑，最终返回Pydantic模型序列化的JSON响应。前端通过Axios封装统一访问/api/v1前缀，支持文件上传和下载。

```mermaid
sequenceDiagram
participant FE as "前端"
participant HTTP as "HTTP客户端"
participant AUTH as "认证中间件"
participant API as "FastAPI路由"
participant ACCESS as "权限控制"
participant CRUD as "CRUD层"
participant DB as "数据库"
FE->>HTTP : 发送请求
HTTP->>AUTH : 验证JWT令牌
AUTH->>API : 注入当前用户
API->>ACCESS : 检查访问权限
ACCESS->>CRUD : 调用业务方法
CRUD->>DB : 执行SQL
DB-->>CRUD : 返回结果
CRUD-->>API : Pydantic模型
API-->>HTTP : JSON响应
HTTP-->>FE : 响应数据
```

**图表来源**
- [backend/api/v1/endpoints/todos.py:45-49](file://backend/api/v1/endpoints/todos.py#L45-L49)
- [backend/core/deps.py:16-66](file://backend/core/deps.py#L16-L66)
- [backend/core/access.py:17-60](file://backend/core/access.py#L17-L60)
- [backend/crud/todo.py:243-321](file://backend/crud/todo.py#L243-L321)
- [backend/core/database.py:34-46](file://backend/core/database.py#L34-L46)
- [frontend/src/api/http.ts:5-11](file://frontend/src/api/http.ts#L5-L11)

## 详细接口文档

### 通用约定
- **基础URL**：/api/v1
- **Content-Type**：application/json
- **认证**：JWT Bearer Token，支持管理员、部门管理者、任务负责人三种角色
- **CORS**：开发环境允许任意来源，生产环境限制为前端地址
- **权限控制**：基于RBAC的部门级访问控制

**章节来源**
- [backend/core/deps.py:16-66](file://backend/core/deps.py#L16-L66)
- [backend/core/access.py:17-60](file://backend/core/access.py#L17-L60)
- [backend/core/app.py:28-34](file://backend/core/app.py#L28-L34)
- [frontend/src/api/http.ts:5-11](file://frontend/src/api/http.ts#L5-L11)

### GET /api/v1/todos
- **功能**：获取所有待办事项，按优先级与创建时间升序排列
- **认证**：是（需要有效JWT令牌）
- **权限**：管理员可查看全部，部门管理者可查看本部门，任务负责人仅查看自己负责的任务
- **请求参数**：无
- **成功响应**：数组，元素为TodoResponse对象
- **状态码**：
  - 200 OK：成功
  - 401 未认证：令牌无效或缺失
  - 500 服务器内部错误：未捕获异常
- **错误处理**：
  - 401：令牌无效或已过期
  - 500：数据库异常
- **数据验证与业务约束**：
  - 返回包含进度日志列表、负责人、创建人、工作类型
  - 排序规则：priority升序，created_at升序
  - 支持软删除任务过滤
- **请求示例（curl）**
  - `curl -H "Authorization: Bearer YOUR_TOKEN" http://localhost:8000/api/v1/todos`
- **响应示例（简化）**
  - `[
      {
        "id": 1,
        "text": "示例任务",
        "completed": false,
        "week_day": 1,
        "completed_at": null,
        "hidden": false,
        "status": "pending",
        "started_at": null,
        "priority": 1,
        "version": 1,
        "org_id": null,
        "created_by": null,
        "assignees": [],
        "work_type_id": null,
        "progress_logs": []
      }
    ]`
- **调试技巧**：
  - 使用浏览器Swagger UI查看交互式文档：/api/docs
  - 检查JWT令牌有效性
  - 在debug模式下观察SQL日志

**章节来源**
- [backend/api/v1/endpoints/todos.py:94-123](file://backend/api/v1/endpoints/todos.py#L94-L123)
- [backend/crud/todo.py:119-151](file://backend/crud/todo.py#L119-L151)
- [backend/schemas/todo.py:100-122](file://backend/schemas/todo.py#L100-L122)

### POST /api/v1/todos
- **功能**：创建新的待办事项，初始状态为pending
- **认证**：是（需要有效JWT令牌）
- **权限**：所有有权限的用户
- **请求体**：TodoCreate
  - text: string，必填，长度1-500
  - work_type_id: integer，可选，>0
- **成功响应**：TodoResponse
- **状态码**：
  - 201 Created：成功创建
  - 400 Bad Request：工作类型不存在或已停用
  - 401 未认证：令牌无效或缺失
  - 403 Forbidden：无权限设置工作类型
  - 422 Unprocessable Entity：请求体校验失败
  - 500 服务器内部错误：未捕获异常
- **错误处理**：
  - 400：工作类型不存在或已停用
  - 401：令牌无效或缺失
  - 403：无权限设置工作类型
  - 422：Pydantic校验失败
  - 500：数据库异常
- **数据验证与业务约束**：
  - 文本去首尾空格
  - 初始状态：pending
  - 自动设置部门归属和创建人
  - 非管理员设置work_type_id需要todo:view_dept权限
- **请求示例（curl）**
  - `curl -X POST http://localhost:8000/api/v1/todos -H "Authorization: Bearer YOUR_TOKEN" -H "Content-Type: application/json" -d '{"text":"学习API文档","work_type_id":1}'`
- **响应示例（简化）**
  - `{
      "id": 2,
      "text": "学习API文档",
      "completed": false,
      "week_day": null,
      "completed_at": null,
      "hidden": false,
      "status": "pending",
      "started_at": null,
      "priority": 1,
      "version": 1,
      "org_id": null,
      "created_by": null,
      "assignees": [],
      "work_type_id": 1,
      "progress_logs": []
    }`
- **调试技巧**：
  - 检查text长度与字符集
  - 确认工作类型存在且启用
  - 确认数据库连接池可用

**章节来源**
- [backend/api/v1/endpoints/todos.py:126-145](file://backend/api/v1/endpoints/todos.py#L126-L145)
- [backend/crud/todo.py:207-241](file://backend/crud/todo.py#L207-L241)
- [backend/schemas/todo.py:82-86](file://backend/schemas/todo.py#L82-L86)

### PUT /api/v1/todos/{id}
- **功能**：按字段部分更新待办事项，支持乐观锁
- **认证**：是（需要有效JWT令牌）
- **权限**：管理员可全部操作，部门管理者可操作本部门任务，任务负责人可编辑进度/状态/周几
- **路径参数**：
  - id: integer，必填，>0
- **请求体**：TodoUpdate（可选字段）
  - text: string，长度1-500
  - completed: boolean
  - week_day: integer，范围1-8
  - hidden: boolean
  - status: string，枚举值pending|active
  - priority: integer，>=1
  - work_type_id: integer，可选，>0
  - expected_version: integer，可选，用于乐观锁校验
- **成功响应**：TodoResponse
- **状态码**：
  - 200 OK：成功更新
  - 400 Bad Request：工作类型不存在或已停用
  - 401 未认证：令牌无效或缺失
  - 403 Forbidden：无权限执行此操作
  - 404 Not Found：任务不存在
  - 409 Conflict：乐观锁冲突
  - 422 Unprocessable Entity：请求体校验失败
  - 500 服务器内部错误：未捕获异常
- **错误处理**：
  - 400：工作类型不存在或已停用
  - 401：令牌无效或缺失
  - 403：无权限执行此操作
  - 404：任务不存在
  - 409：乐观锁冲突
  - 422：字段校验失败
  - 500：数据库异常
- **数据验证与业务约束**：
  - 文本去首尾空格
  - completed=true时设置completed_at为当前时间
  - status设为active且started_at为空时设置started_at为当前时间
  - week_day为1-8或null
  - 支持乐观锁：expected_version与数据库version比较
  - 非管理员设置work_type_id需要todo:edit_text权限
- **请求示例（curl）**
  - `curl -X PUT http://localhost:8000/api/v1/todos/1 -H "Authorization: Bearer YOUR_TOKEN" -H "Content-Type: application/json" -d '{"completed":true,"priority":2,"expected_version":1}'`
- **响应示例（简化）**
  - `{
      "id": 1,
      "text": "示例任务",
      "completed": true,
      "week_day": 1,
      "completed_at": "2025-04-05T12:00:00Z",
      "hidden": false,
      "status": "active",
      "started_at": "2025-04-05T11:00:00Z",
      "priority": 2,
      "version": 2,
      "org_id": null,
      "created_by": null,
      "assignees": [],
      "work_type_id": null,
      "progress_logs": []
    }`
- **调试技巧**：
  - 使用Swagger UI测试不同字段组合
  - 检查状态机转换（pending->active）
  - 处理乐观锁冲突时使用返回的current_data刷新界面

**章节来源**
- [backend/api/v1/endpoints/todos.py:148-220](file://backend/api/v1/endpoints/todos.py#L148-L220)
- [backend/crud/todo.py:243-321](file://backend/crud/todo.py#L243-L321)
- [backend/schemas/todo.py:88-98](file://backend/schemas/todo.py#L88-L98)

### DELETE /api/v1/todos/{id}
- **功能**：删除指定待办事项（软删除，标记hidden并记录删除时间）
- **认证**：是（需要有效JWT令牌）
- **权限**：管理员和部门管理者可操作
- **路径参数**：
  - id: integer，必填，>0
- **成功响应**：无内容
- **状态码**：
  - 204 No Content：删除成功
  - 401 未认证：令牌无效或缺失
  - 403 Forbidden：无权限删除此任务
  - 404 Not Found：任务不存在
  - 500 服务器内部错误：未捕获异常
- **错误处理**：
  - 401：令牌无效或缺失
  - 403：无权限删除此任务
  - 404：任务不存在
  - 500：数据库异常
- **数据验证与业务约束**：
  - 不存在的任务返回404
  - 软删除：设置hidden=true，记录deleted_at和deleted_by
- **请求示例（curl）**
  - `curl -X DELETE http://localhost:8000/api/v1/todos/1 -H "Authorization: Bearer YOUR_TOKEN"`
- **响应示例（简化）**
  - 无响应体
- **调试技巧**：
  - 删除后确认关联进度日志也被软删除

**章节来源**
- [backend/api/v1/endpoints/todos.py:222-252](file://backend/api/v1/endpoints/todos.py#L222-L252)
- [backend/crud/todo.py:323-336](file://backend/crud/todo.py#L323-L336)

### PUT /api/v1/todos/{id}/assignees
- **功能**：设置任务负责人列表（全量替换）
- **认证**：是（需要有效JWT令牌）
- **权限**：管理员和部门负责人可操作
- **路径参数**：
  - id: integer，>0
- **请求体**：AssigneeUpdate
  - user_ids: array，负责人用户ID列表
- **成功响应**：TodoResponse
- **状态码**：
  - 200 OK：成功
  - 400 Bad Request：任务未归属部门或部分用户不属于本部门
  - 401 未认证：令牌无效或缺失
  - 403 Forbidden：无权限修改任务负责人
  - 404 Not Found：任务不存在
  - 500 服务器内部错误：未捕获异常
- **错误处理**：
  - 400：任务未归属部门或部分用户不属于本部门
  - 401：令牌无效或缺失
  - 403：无权限修改任务负责人
  - 404：任务不存在
  - 500：数据库异常
- **数据验证与业务约束**：
  - 仅管理员和部门负责人可操作
  - 负责人必须属于任务所属部门
  - 支持多负责人设置
- **请求示例（curl）**
  - `curl -X PUT http://localhost:8000/api/v1/todos/1/assignees -H "Authorization: Bearer YOUR_TOKEN" -H "Content-Type: application/json" -d '{"user_ids":[1,2,3]}'`
- **响应示例（简化）**
  - `{...}`（包含更新后的负责人列表）
- **调试技巧**：
  - 确认任务已设置部门归属
  - 检查用户是否都属于同一部门

**章节来源**
- [backend/api/v1/endpoints/todos.py:266-306](file://backend/api/v1/endpoints/todos.py#L266-L306)
- [backend/crud/todo.py:386-434](file://backend/crud/todo.py#L386-L434)
- [backend/schemas/todo.py:77-80](file://backend/schemas/todo.py#L77-L80)

### GET /api/v1/todos/{id}/department-members
- **功能**：获取任务所属部门成员，用于多选负责人
- **认证**：是（需要有效JWT令牌）
- **权限**：管理员和部门负责人可操作
- **路径参数**：
  - id: integer，>0
- **成功响应**：数组，元素为UserBrief对象
- **状态码**：
  - 200 OK：成功
  - 401 未认证：令牌无效或缺失
  - 403 Forbidden：无权限选择任务负责人
  - 404 Not Found：任务不存在
  - 500 服务器内部错误：未捕获异常
- **错误处理**：
  - 401：令牌无效或缺失
  - 403：无权限选择任务负责人
  - 404：任务不存在
  - 500：数据库异常
- **数据验证与业务约束**：
  - 仅管理员和部门负责人可操作
  - 任务必须有部门归属
- **请求示例（curl）**
  - `curl http://localhost:8000/api/v1/todos/1/department-members -H "Authorization: Bearer YOUR_TOKEN"`
- **响应示例（简化）**
  - `[
      {
        "id": 1,
        "username": "admin",
        "real_name": "管理员"
      }
    ]`
- **调试技巧**：
  - 确认任务已设置部门归属
  - 检查部门成员是否活跃

**章节来源**
- [backend/api/v1/endpoints/todos.py:309-337](file://backend/api/v1/endpoints/todos.py#L309-L337)
- [backend/crud/todo.py:452-470](file://backend/crud/todo.py#L452-L470)
- [backend/schemas/todo.py:68-75](file://backend/schemas/todo.py#L68-L75)

### PUT /api/v1/todos/{id}/return-to-pending
- **功能**：将未填写进度日志的进行中任务退回待实施
- **认证**：是（需要有效JWT令牌）
- **权限**：管理员和部门负责人可操作
- **路径参数**：
  - id: integer，>0
- **成功响应**：TodoResponse
- **状态码**：
  - 200 OK：成功
  - 400 Bad Request：只有进行中的任务可以退回或已有进度日志
  - 401 未认证：令牌无效或缺失
  - 403 Forbidden：无权限退回该任务
  - 404 Not Found：任务不存在
  - 500 服务器内部错误：未捕获异常
- **错误处理**：
  - 400：只有进行中的任务可以退回或已有进度日志
  - 401：令牌无效或缺失
  - 403：无权限退回该任务
  - 404：任务不存在
  - 500：数据库异常
- **数据验证与业务约束**：
  - 仅管理员和部门负责人可操作
  - 任务必须处于active状态且无进度日志
  - 自动清除状态相关字段
- **请求示例（curl）**
  - `curl -X PUT http://localhost:8000/api/v1/todos/1/return-to-pending -H "Authorization: Bearer YOUR_TOKEN"`
- **响应示例（简化）**
  - `{...}`（包含退回后的任务状态）
- **调试技巧**：
  - 确认任务确实处于进行中且无进度日志

**章节来源**
- [backend/api/v1/endpoints/todos.py:339-367](file://backend/api/v1/endpoints/todos.py#L339-L367)
- [backend/crud/todo.py:437-450](file://backend/crud/todo.py#L437-L450)

### POST /api/v1/todos/reorder
- **功能**：批量更新排序优先级
- **认证**：是（需要有效JWT令牌）
- **权限**：所有有权限的用户
- **请求体**：数组，元素为ReorderItem
  - id: integer，>0
  - priority: integer，>=1
- **成功响应**：APIResponse
  - success: true
  - message: "排序已保存"
- **状态码**：
  - 200 OK：成功
  - 401 未认证：令牌无效或缺失
  - 422 Unprocessable Entity：请求体校验失败
  - 500 服务器内部错误：未捕获异常
- **错误处理**：
  - 401：令牌无效或缺失
  - 422：字段校验失败
  - 500：数据库异常
- **数据验证与业务约束**：
  - 批量UPDATE，避免多次往返
  - 支持跨任务批量重排
- **请求示例（curl）**
  - `curl -X POST http://localhost:8000/api/v1/todos/reorder -H "Authorization: Bearer YOUR_TOKEN" -H "Content-Type: application/json" -d '[{"id":1,"priority":3},{"id":2,"priority":1}]'`
- **响应示例（简化）**
  - `{"success":true,"message":"排序已保存","data":null,"error":null}`
- **调试技巧**：
  - 一次提交多个重排项，减少网络开销

**章节来源**
- [backend/api/v1/endpoints/todos.py:254-264](file://backend/api/v1/endpoints/todos.py#L254-L264)
- [backend/crud/todo.py:364-384](file://backend/crud/todo.py#L364-L384)
- [backend/schemas/todo.py:131-135](file://backend/schemas/todo.py#L131-L135)

### POST /api/v1/todos/{id}/progress
- **功能**：为指定待办事项新增一条进度日志，支持文件上传
- **认证**：是（需要有效JWT令牌）
- **权限**：继承任务访问权限（负责人可编辑进度）
- **路径参数**：
  - id: integer，>0
- **请求体**：multipart/form-data
  - content: string，必填，长度1-10000
  - files: array，可选，多个文件
- **成功响应**：ProgressLogResponse
- **状态码**：
  - 201 Created：成功
  - 400 Bad Request：文件类型不支持或文件过大
  - 401 未认证：令牌无效或缺失
  - 403 Forbidden：无权限记录进度日志
  - 404 Not Found：任务不存在
  - 500 服务器内部错误：未捕获异常
- **错误处理**：
  - 400：文件类型不支持或文件过大
  - 401：令牌无效或缺失
  - 403：无权限记录进度日志
  - 404：任务不存在
  - 500：数据库异常
- **数据验证与业务约束**：
  - 文本去首尾空格
  - 支持PDF、DOC、XLS、图片等文件类型
  - 文件大小限制由配置决定
  - 自动关联到目标任务
- **请求示例（curl）**
  - `curl -X POST http://localhost:8000/api/v1/todos/1/progress -H "Authorization: Bearer YOUR_TOKEN" -F "content=完成需求分析" -F "files=@file.pdf"`
- **响应示例（简化）**
  - `{"id":1,"todo_id":1,"content":"完成需求分析","created_at":"2025-04-05T12:00:00Z","attachments":[]}`
- **调试技巧**：
  - 检查任务是否存在再添加日志
  - 确认文件类型在允许列表中

**章节来源**
- [backend/api/v1/endpoints/todos.py:368-414](file://backend/api/v1/endpoints/todos.py#L368-L414)
- [backend/crud/todo.py:474-529](file://backend/crud/todo.py#L474-L529)
- [backend/schemas/todo.py:31-64](file://backend/schemas/todo.py#L31-L64)

### PUT /api/v1/todos/{id}/progress/{log_id}
- **功能**：修改指定进度日志的内容，支持追加新附件
- **认证**：是（需要有效JWT令牌）
- **权限**：继承任务访问权限（负责人可编辑进度）
- **路径参数**：
  - id: integer，>0
  - log_id: integer，>0
- **请求体**：multipart/form-data
  - content: string，必填，长度1-10000
  - files: array，可选，多个新文件
- **成功响应**：ProgressLogResponse
- **状态码**：
  - 200 OK：成功
  - 400 Bad Request：文件类型不支持或文件过大
  - 401 未认证：令牌无效或缺失
  - 403 Forbidden：无权限编辑此任务的进度日志
  - 404 Not Found：进度日志不存在或不属于该任务
  - 500 服务器内部错误：未捕获异常
- **错误处理**：
  - 400：文件类型不支持或文件过大
  - 401：令牌无效或缺失
  - 403：无权限编辑此任务的进度日志
  - 404：日志不存在或跨任务
  - 500：数据库异常
- **数据验证与业务约束**：
  - 校验日志属于目标任务
  - 文本去首尾空格
  - 支持追加新附件
- **请求示例（curl）**
  - `curl -X PUT http://localhost:8000/api/v1/todos/1/progress/1 -H "Authorization: Bearer YOUR_TOKEN" -F "content=修正设计缺陷" -F "files=@fix.pdf"`
- **响应示例（简化）**
  - `{"id":1,"todo_id":1,"content":"修正设计缺陷","created_at":"2025-04-05T12:00:00Z","attachments":[]}`
- **调试技巧**：
  - 更新前先查询日志详情，确保归属正确

**章节来源**
- [backend/api/v1/endpoints/todos.py:416-462](file://backend/api/v1/endpoints/todos.py#L416-L462)
- [backend/crud/todo.py:531-586](file://backend/crud/todo.py#L531-L586)
- [backend/schemas/todo.py:36-40](file://backend/schemas/todo.py#L36-L40)

### DELETE /api/v1/todos/{id}/progress/{log_id}/attachments/{attachment_id}
- **功能**：软删除指定附件（标记为已删除，不删除物理文件）
- **认证**：是（需要有效JWT令牌）
- **权限**：继承任务访问权限（负责人可编辑其他字段）
- **路径参数**：
  - id: integer，>0
  - log_id: integer，>0
  - attachment_id: integer，>0
- **成功响应**：APIResponse
- **状态码**：
  - 200 OK：成功
  - 401 未认证：令牌无效或缺失
  - 403 Forbidden：无权限删除此附件
  - 404 Not Found：附件不存在
  - 500 服务器内部错误：未捕获异常
- **错误处理**：
  - 401：令牌无效或缺失
  - 403：无权限删除此附件
  - 404：附件不存在
  - 500：数据库异常
- **数据验证与业务约束**：
  - 附件必须属于指定进度日志
  - 软删除：设置is_deleted=true，不删除物理文件
- **请求示例（curl）**
  - `curl -X DELETE http://localhost:8000/api/v1/todos/1/progress/1/attachments/1 -H "Authorization: Bearer YOUR_TOKEN"`
- **响应示例（简化）**
  - `{"success":true,"message":"附件已删除","data":null,"error":null}`
- **调试技巧**：
  - 确认附件确实属于目标日志

**章节来源**
- [backend/api/v1/endpoints/todos.py:464-502](file://backend/api/v1/endpoints/todos.py#L464-L502)
- [backend/crud/todo.py:588-612](file://backend/crud/todo.py#L588-L612)

### POST /api/v1/todos/{id}/progress/{log_id}/attachments/reorder
- **功能**：批量更新同一进度日志内附件的sort_order
- **认证**：是（需要有效JWT令牌）
- **权限**：继承任务访问权限（负责人可编辑其他字段）
- **路径参数**：
  - id: integer，>0
  - log_id: integer，>0
- **请求体**：数组，元素为AttachmentReorderItem
  - id: integer，>0
  - sort_order: integer，>=0
- **成功响应**：APIResponse
- **状态码**：
  - 200 OK：成功
  - 401 未认证：令牌无效或缺失
  - 403 Forbidden：无权调整附件排序
  - 404 Not Found：任务不存在
  - 500 服务器内部错误：未捕获异常
- **错误处理**：
  - 401：令牌无效或缺失
  - 403：无权调整附件排序
  - 404：任务不存在
  - 500：数据库异常
- **数据验证与业务约束**：
  - 仅能调整指定日志内的附件
  - 批量UPDATE，避免多次往返
- **请求示例（curl）**
  - `curl -X POST http://localhost:8000/api/v1/todos/1/progress/1/attachments/reorder -H "Authorization: Bearer YOUR_TOKEN" -H "Content-Type: application/json" -d '[{"id":1,"sort_order":1},{"id":2,"sort_order":2}]'`
- **响应示例（简化）**
  - `{"success":true,"message":"附件排序已保存","data":null,"error":null}`
- **调试技巧**：
  - 确保所有附件都属于同一个进度日志

**章节来源**
- [backend/api/v1/endpoints/todos.py:504-526](file://backend/api/v1/endpoints/todos.py#L504-L526)
- [backend/crud/todo.py:635-662](file://backend/crud/todo.py#L635-L662)
- [backend/schemas/todo.py:137-141](file://backend/schemas/todo.py#L137-L141)

### GET /api/v1/todos/{id}/progress/{log_id}/attachments/{attachment_id}
- **功能**：下载或内联预览指定附件
- **认证**：是（需要有效JWT令牌）
- **权限**：继承任务访问权限（负责人可查看）
- **路径参数**：
  - id: integer，>0
  - log_id: integer，>0
  - attachment_id: integer，>0
- **查询参数**：
  - inline: boolean，可选，true时尝试浏览器内联预览
- **成功响应**：FileResponse
- **状态码**：
  - 200 OK：成功
  - 401 未认证：令牌无效或缺失
  - 403 Forbidden：无权访问此附件
  - 404 Not Found：附件不存在或文件已丢失
  - 500 服务器内部错误：未捕获异常
- **错误处理**：
  - 401：令牌无效或缺失
  - 403：无权访问此附件
  - 404：附件不存在或文件已丢失
  - 500：数据库异常
- **数据验证与业务约束**：
  - 附件必须属于指定进度日志
  - 支持PDF、图片等内联预览
  - 中文文件名RFC 5987编码
- **请求示例（curl）**
  - `curl -O http://localhost:8000/api/v1/todos/1/progress/1/attachments/1?inline=true -H "Authorization: Bearer YOUR_TOKEN"`
- **响应示例（简化）**
  - 二进制文件流
- **调试技巧**：
  - 确认文件存在且未被软删除
  - 检查文件类型是否支持内联预览

**章节来源**
- [backend/api/v1/endpoints/todos.py:528-573](file://backend/api/v1/endpoints/todos.py#L528-L573)
- [backend/crud/todo.py:614-633](file://backend/crud/todo.py#L614-L633)

### GET /api/v1/weekly-report
- **功能**：获取本周进行中和已完成的任务数据，用于展示和生成周报
- **认证**：是（需要有效JWT令牌）
- **权限**：所有有权限的用户
- **请求参数**：无
- **成功响应**：WeeklyReportResponse
  - week_start: string（YYYY-MM-DD）
  - week_end: string（YYYY-MM-DD）
  - active: list[WeeklyTodoItem]
  - completed: list[WeeklyTodoItem]
- **状态码**：
  - 200 OK：成功
  - 401 未认证：令牌无效或缺失
  - 500 服务器内部错误：未捕获异常
- **错误处理**：
  - 401：令牌无效或缺失
  - 500：数据库异常
- **数据验证与业务约束**：
  - active：status=active且未完成
  - completed：本周完成的任务
  - 包含进度日志详情
- **请求示例（curl）**
  - `curl http://localhost:8000/api/v1/weekly-report -H "Authorization: Bearer YOUR_TOKEN"`
- **响应示例（简化）**
  - `{
      "week_start": "2025-04-01",
      "week_end": "2025-04-07",
      "active": [
        {
          "id": 1,
          "text": "示例任务",
          "week_day": 1,
          "week_day_label": "周一",
          "started_at": "2025-04-05T11:00:00Z",
          "progress_logs": []
        }
      ],
      "completed": []
    }`
- **调试技巧**：
  - 检查本周起止日期计算逻辑

**章节来源**
- [backend/api/v1/endpoints/todos.py:575-580](file://backend/api/v1/endpoints/todos.py#L575-L580)
- [backend/crud/todo.py:664-722](file://backend/crud/todo.py#L664-L722)
- [backend/schemas/todo.py:158-165](file://backend/schemas/todo.py#L158-L165)

### POST /api/v1/weekly-summary
- **功能**：调用DeepSeek API，基于周报数据生成专业的工作总结
- **认证**：是（需要有效JWT令牌）
- **权限**：所有有权限的用户
- **请求体**：WeeklySummaryRequest
  - report_text: string，必填，长度>=1
  - custom_prompt: string，可选，自定义AI提示词
- **成功响应**：WeeklySummaryResponse
  - summary: string
- **状态码**：
  - 200 OK：成功
  - 400 Bad Request：report_text为空
  - 401 未认证：令牌无效或缺失
  - 503 Service Unavailable：未配置API Key
  - 502 Bad Gateway：AI服务调用失败
  - 500 服务器内部错误：未捕获异常
- **错误处理**：
  - 400：report_text为空
  - 401：令牌无效或缺失
  - 503：未配置DeepSeek API Key
  - 502：AI服务不可达或返回错误
  - 500：其他异常
- **数据验证与业务约束**：
  - report_text必须提供
  - 支持自定义提示词
  - 需要在配置中设置deepseek_api_key与deepseek_api_url
- **请求示例（curl）**
  - `curl -X POST http://localhost:8000/api/v1/weekly-summary -H "Authorization: Bearer YOUR_TOKEN" -H "Content-Type: application/json" -d '{"report_text":"本周进行中：示例任务...","custom_prompt":"请生成更专业的总结"}'`
- **响应示例（简化）**
  - `{"summary":"本周工作完成情况良好，建议下周一继续推进..."}`
- **调试技巧**：
  - 确认.env中配置了DEEPSEEK_API_KEY与DEEPSEEK_API_URL
  - 检查网络连通性与超时设置

**章节来源**
- [backend/api/v1/endpoints/todos.py:992-1052](file://backend/api/v1/endpoints/todos.py#L992-L1052)
- [backend/core/config.py:19-21](file://backend/core/config.py#L19-L21)

## 依赖关系分析

```mermaid
classDiagram
class Todo {
+int id
+string text
+bool completed
+int week_day
+datetime completed_at
+bool hidden
+datetime deleted_at
+int deleted_by
+string status
+datetime started_at
+int priority
+int version
+int org_id
+int created_by
+string task_no
+datetime created_at
+WorkType work_type
+User creator
+User[] assignees
+ProgressLog[] progress_logs
+TodoOperationLog[] operation_logs
}
class ProgressLog {
+int id
+int todo_id
+string content
+datetime created_at
+datetime updated_at
+ProgressLogAttachment[] attachments
}
class ProgressLogAttachment {
+int id
+int log_id
+string file_name
+string file_path
+string file_type
+bool is_deleted
+int sort_order
+datetime created_at
}
class TodoOperationLog {
+int id
+int todo_id
+int operator_id
+string action
+string action_label
+string before_text
+string after_text
+datetime created_at
}
class TodoAssignee {
+int todo_id
+int user_id
+datetime assigned_at
}
class TodoCreate {
+string text
+int work_type_id
}
class TodoUpdate {
+string text
+bool completed
+int week_day
+bool hidden
+string status
+int priority
+int work_type_id
+int expected_version
}
class TodoResponse {
+int id
+string text
+bool completed
+int week_day
+datetime completed_at
+bool hidden
+datetime deleted_at
+int deleted_by
+string status
+datetime started_at
+int priority
+int version
+int org_id
+int created_by
+UserBrief creator
+UserBrief[] assignees
+int work_type_id
+WorkTypeResponse work_type
+ProgressLogResponse[] progress_logs
}
class ProgressLogCreate {
+string content
}
class ProgressLogUpdate {
+string content
}
class ProgressLogResponse {
+int id
+int todo_id
+string content
+datetime created_at
+datetime updated_at
+AttachmentResponse[] attachments
}
class AssigneeUpdate {
+int[] user_ids
}
class UserBrief {
+int id
+string username
+string real_name
}
class AttachmentResponse {
+int id
+int log_id
+string file_name
+string file_type
+int sort_order
+datetime created_at
}
class ReorderItem {
+int id
+int priority
}
class AttachmentReorderItem {
+int id
+int sort_order
}
class WeeklyReportResponse {
+string week_start
+string week_end
+WeeklyTodoItem[] active
+WeeklyTodoItem[] completed
}
class WeeklyTodoItem {
+int id
+string text
+int week_day
+string week_day_label
+datetime started_at
+datetime completed_at
+ProgressLogResponse[] progress_logs
}
class APIResponse {
+bool success
+string message
+dict data
+string error
}
class VersionConflictError {
+object current
+string message
}
Todo "1" o-- "many" ProgressLog : "back_populates"
Todo "1" o-- "many" TodoOperationLog : "back_populates"
Todo "1" o-- "many" TodoAssignee : "secondary"
ProgressLog "1" o-- "many" ProgressLogAttachment : "back_populates"
TodoResponse --> ProgressLogResponse : "包含"
TodoResponse --> UserBrief : "包含"
WeeklyReportResponse --> WeeklyTodoItem : "包含"
VersionConflictError ..> Todo : "返回最新对象"
```

**图表来源**
- [backend/models/todo.py:36-180](file://backend/models/todo.py#L36-L180)
- [backend/schemas/todo.py:82-185](file://backend/schemas/todo.py#L82-L185)
- [backend/core/exceptions.py:4-19](file://backend/core/exceptions.py#L4-L19)

**章节来源**
- [backend/models/todo.py:36-180](file://backend/models/todo.py#L36-L180)
- [backend/schemas/todo.py:82-185](file://backend/schemas/todo.py#L82-L185)
- [backend/core/exceptions.py:4-19](file://backend/core/exceptions.py#L4-L19)

## 性能与并发特性
- **异步数据库**：使用SQLAlchemy异步引擎与会话，提升I/O密集型场景性能
- **连接池**：默认pool_size=10，max_overflow=20，适合中等并发
- **批量更新**：reorder接口使用批量UPDATE，避免N次往返
- **关系加载**：使用selectinload预加载进度日志、附件、负责人等，减少N+1查询
- **事务管理**：依赖注入自动提交/回滚，保证一致性
- **乐观锁**：通过version字段防止并发更新冲突，支持VersionConflictError异常
- **软删除**：使用hidden字段标记删除，避免物理删除影响关联数据
- **文件缓存**：附件上传后使用UUID命名，避免重复文件名冲突

**章节来源**
- [backend/core/database.py:10-26](file://backend/core/database.py#L10-L26)
- [backend/crud/todo.py:134-151](file://backend/crud/todo.py#L134-L151)
- [backend/crud/todo.py:364-384](file://backend/crud/todo.py#L364-L384)
- [backend/core/exceptions.py:4-19](file://backend/core/exceptions.py#L4-L19)

## 故障排查指南
- **401 未认证**
  - 检查JWT令牌格式和有效期
  - 确认令牌类型为access token
  - 验证用户状态为活跃
- **403 Forbidden**
  - 检查用户权限级别和部门归属
  - 确认任务是否属于用户可见范围
  - 验证具体操作权限（todo:view_dept、todo:edit_text等）
- **404 Not Found**
  - 检查任务ID是否存在
  - 更新进度日志时确认日志属于目标任务
  - 确认附件未被软删除
- **409 Conflict（乐观锁）**
  - 使用返回的current_data刷新界面
  - 重新获取最新数据后重试
  - 检查expected_version是否正确传递
- **422 Unprocessable Entity**
  - 校验请求体字段长度与范围
  - 确认枚举值符合要求
  - 检查文件类型和大小限制
- **500 Internal Server Error**
  - 查看服务器日志
  - 检查数据库连接与权限
  - 验证文件存储路径权限
- **503 Service Unavailable（AI周报）**
  - 确认DEEPSEEK_API_KEY与DEEPSEEK_API_URL已配置
- **502 Bad Gateway（AI周报）**
  - 检查网络连通性与AI服务可用性
- **前端调试**
  - 使用浏览器控制台查看Axios拦截器错误信息
  - 在Swagger UI中直接测试接口
  - 检查文件上传是否正确设置multipart/form-data

**章节来源**
- [backend/api/v1/endpoints/todos.py:165-219](file://backend/api/v1/endpoints/todos.py#L165-L219)
- [backend/api/v1/endpoints/todos.py:384-413](file://backend/api/v1/endpoints/todos.py#L384-L413)
- [backend/api/v1/endpoints/todos.py:998-1051](file://backend/api/v1/endpoints/todos.py#L998-L1051)
- [backend/core/deps.py:32-65](file://backend/core/deps.py#L32-L65)
- [backend/core/access.py:17-60](file://backend/core/access.py#L17-L60)
- [frontend/src/api/http.ts:14-21](file://frontend/src/api/http.ts#L14-L21)

## 结论
本任务管理API经过增强后，提供了完整的待办事项生命周期管理能力，包含任务 CRUD、进度日志、排序重排、周报数据与AI总结生成功能。新增的关键特性包括：

**核心增强功能**：
- **乐观锁支持**：通过version字段和expected_version参数防止并发更新冲突
- **部门级访问控制**：基于RBAC的权限系统，支持管理员、部门管理者、任务负责人三级权限
- **任务分配管理**：支持多负责人设置和部门成员选择
- **附件管理增强**：完整的文件上传、下载、预览、排序功能
- **操作日志记录**：跟踪所有任务变更历史
- **软删除机制**：支持任务恢复和历史追踪

**技术优势**：
- 清晰的分层架构、严格的参数校验与完善的错误处理
- 支持JWT认证和RBAC权限控制
- 异步数据库和批量操作优化性能
- 完整的文件处理和存储机制

建议在生产环境中启用完整的认证与授权机制，配置适当的文件存储路径权限，并根据业务规模调整数据库连接池参数。同时，建议前端实现乐观锁冲突的自动处理和权限不足的友好提示。