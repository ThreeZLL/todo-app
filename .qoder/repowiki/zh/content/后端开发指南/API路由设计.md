# API路由设计

<cite>
**本文档引用的文件**
- [main.py](file://main.py)
- [backend/core/app.py](file://backend/core/app.py)
- [backend/core/config.py](file://backend/core/config.py)
- [backend/core/database.py](file://backend/core/database.py)
- [backend/api/v1/endpoints/todos.py](file://backend/api/v1/endpoints/todos.py)
- [backend/crud/todo.py](file://backend/crud/todo.py)
- [backend/models/todo.py](file://backend/models/todo.py)
- [backend/schemas/todo.py](file://backend/schemas/todo.py)
- [frontend/src/api/todo.ts](file://frontend/src/api/todo.ts)
- [frontend/src/api/http.ts](file://frontend/src/api/http.ts)
- [frontend/src/types/todo.ts](file://frontend/src/types/todo.ts)
</cite>

## 目录
1. [简介](#简介)
2. [项目结构](#项目结构)
3. [核心组件](#核心组件)
4. [架构总览](#架构总览)
5. [详细组件分析](#详细组件分析)
6. [依赖关系分析](#依赖关系分析)
7. [性能考虑](#性能考虑)
8. [故障排除指南](#故障排除指南)
9. [结论](#结论)
10. [附录](#附录)

## 简介
本文件面向API路由设计，围绕FastAPI应用的路由装饰器、HTTP方法映射、路径参数处理、路由分组与命名空间管理、依赖注入系统（数据库连接与认证授权）、请求响应数据绑定（Pydantic模型与验证）、错误处理与状态码管理、异步路由实现模式（数据库与外部API调用）、以及RESTful设计原则的应用进行系统性说明。文档同时结合本项目的实际代码示例，提供最佳实践指导与可视化图示。

## 项目结构
本项目采用前后端分离架构，后端使用FastAPI + SQLAlchemy异步ORM，前端使用Vue + TypeScript + Axios。后端通过应用工厂模式创建并配置应用，统一注册路由、中间件与异常处理器，并提供健康检查与静态文件服务；前端通过Axios封装统一访问后端API。

```mermaid
graph TB
subgraph "后端"
A["main.py<br/>应用入口"]
B["backend/core/app.py<br/>应用工厂"]
C["backend/core/config.py<br/>配置"]
D["backend/core/database.py<br/>数据库连接"]
E["backend/api/v1/endpoints/todos.py<br/>路由定义"]
F["backend/crud/todo.py<br/>CRUD"]
G["backend/models/todo.py<br/>ORM模型"]
H["backend/schemas/todo.py<br/>Pydantic模型"]
end
subgraph "前端"
P["frontend/src/api/http.ts<br/>HTTP客户端"]
Q["frontend/src/api/todo.ts<br/>API封装"]
R["frontend/src/types/todo.ts<br/>类型定义"]
end
A --> B
B --> C
B --> D
B --> E
E --> F
F --> G
F --> H
P --> Q
Q --> R
```

**图表来源**
- [main.py:1-18](file://main.py#L1-L18)
- [backend/core/app.py:1-78](file://backend/core/app.py#L1-L78)
- [backend/core/config.py:1-45](file://backend/core/config.py#L1-L45)
- [backend/core/database.py:1-47](file://backend/core/database.py#L1-L47)
- [backend/api/v1/endpoints/todos.py:1-212](file://backend/api/v1/endpoints/todos.py#L1-L212)
- [backend/crud/todo.py:1-244](file://backend/crud/todo.py#L1-L244)
- [backend/models/todo.py:1-53](file://backend/models/todo.py#L1-L53)
- [backend/schemas/todo.py:1-116](file://backend/schemas/todo.py#L1-L116)
- [frontend/src/api/http.ts:1-24](file://frontend/src/api/http.ts#L1-L24)
- [frontend/src/api/todo.ts:1-66](file://frontend/src/api/todo.ts#L1-L66)
- [frontend/src/types/todo.ts:1-66](file://frontend/src/types/todo.ts#L1-L66)

**章节来源**
- [main.py:1-18](file://main.py#L1-L18)
- [backend/core/app.py:1-78](file://backend/core/app.py#L1-L78)

## 核心组件
- 应用工厂与路由注册：通过应用工厂集中注册路由、中间件、异常处理器与静态文件服务，确保模块化与可扩展性。
- 路由分组与命名空间：使用APIRouter的prefix与tags实现版本化与功能分组，便于文档生成与维护。
- 依赖注入系统：通过get_db提供AsyncSession，自动管理事务生命周期，支持数据库连接池与回滚。
- 数据绑定与验证：使用Pydantic模型进行请求/响应数据绑定与字段级验证，保证数据一致性。
- 错误处理与状态码：统一异常处理与HTTP状态码语义化使用，结合前端拦截器进行错误提示。
- 异步路由实现：数据库操作与外部API调用均采用异步模式，提升并发性能与用户体验。

**章节来源**
- [backend/core/app.py:13-78](file://backend/core/app.py#L13-L78)
- [backend/api/v1/endpoints/todos.py:27-212](file://backend/api/v1/endpoints/todos.py#L27-L212)
- [backend/core/database.py:34-47](file://backend/core/database.py#L34-L47)
- [backend/schemas/todo.py:1-116](file://backend/schemas/todo.py#L1-L116)

## 架构总览
下图展示了从客户端请求到数据库与外部服务的完整流程，包括路由装饰器、依赖注入、CRUD层与模型映射。

```mermaid
sequenceDiagram
participant FE as "前端"
participant API as "FastAPI路由"
participant DEP as "依赖注入(get_db)"
participant CRUD as "CRUD层"
participant DB as "数据库"
participant AI as "DeepSeek API"
FE->>API : "HTTP请求"
API->>DEP : "获取AsyncSession"
DEP-->>API : "返回会话"
API->>CRUD : "调用业务逻辑"
CRUD->>DB : "异步SQL操作"
DB-->>CRUD : "返回结果"
alt "需要AI摘要"
API->>AI : "调用外部API"
AI-->>API : "返回摘要"
end
API-->>FE : "JSON响应"
```

**图表来源**
- [backend/api/v1/endpoints/todos.py:32-212](file://backend/api/v1/endpoints/todos.py#L32-L212)
- [backend/core/database.py:34-47](file://backend/core/database.py#L34-L47)
- [backend/crud/todo.py:23-244](file://backend/crud/todo.py#L23-L244)

## 详细组件分析

### 路由装饰器与HTTP方法映射
- 使用APIRouter装饰器定义路由，支持GET/POST/PUT/DELETE等HTTP方法。
- 路径参数通过形参自动解析，如{id}会被解析为整数类型。
- 响应模型通过response_model指定，自动进行序列化与文档生成。
- 状态码通过status_code明确设置，如201/204等，体现REST语义。

```mermaid
flowchart TD
Start(["请求进入"]) --> Method{"HTTP方法"}
Method --> |GET| GetTodos["查询所有待办事项"]
Method --> |POST| CreateTodo["创建待办事项"]
Method --> |PUT| UpdateTodo["更新待办事项"]
Method --> |DELETE| DeleteTodo["删除待办事项"]
Method --> |POST| Reorder["批量重排优先级"]
Method --> |POST| AddProgress["添加进度日志"]
Method --> |PUT| UpdateProgress["更新进度日志"]
Method --> |GET| WeeklyReport["获取周报数据"]
Method --> |POST| WeeklySummary["AI生成周报总结"]
GetTodos --> End(["返回响应"])
CreateTodo --> End
UpdateTodo --> End
DeleteTodo --> End
Reorder --> End
AddProgress --> End
UpdateProgress --> End
WeeklyReport --> End
WeeklySummary --> End
```

**图表来源**
- [backend/api/v1/endpoints/todos.py:32-212](file://backend/api/v1/endpoints/todos.py#L32-L212)

**章节来源**
- [backend/api/v1/endpoints/todos.py:32-212](file://backend/api/v1/endpoints/todos.py#L32-L212)

### 路由分组与命名空间管理
- 主路由：/api/v1/todos，包含待办事项相关接口。
- 周报路由：/api/v1，独立前缀，包含周报数据与AI摘要生成。
- tags用于分类与文档生成，便于Swagger/Redoc展示。
- 版本控制：通过前缀/api/v1实现版本隔离，便于后续升级。

```mermaid
graph LR
Todos["/api/v1/todos<br/>待办事项路由组"]
Weekly["/api/v1<br/>周报路由组"]
Todos --> TGet["GET /"]
Todos --> TPost["POST /"]
Todos --> TPut["PUT /{id}"]
Todos --> TDelete["DELETE /{id}"]
Todos --> TReorder["POST /reorder"]
Todos --> TAddLog["POST /{id}/progress"]
Todos --> TUpdateLog["PUT /{id}/progress/{log_id}"]
Weekly --> WReport["GET /weekly-report"]
Weekly --> WSummary["POST /weekly-summary"]
```

**图表来源**
- [backend/api/v1/endpoints/todos.py:27-212](file://backend/api/v1/endpoints/todos.py#L27-L212)

**章节来源**
- [backend/api/v1/endpoints/todos.py:27-212](file://backend/api/v1/endpoints/todos.py#L27-L212)

### 依赖注入系统（数据库连接管理）
- get_db提供AsyncSession，使用异步上下文管理器自动开启/提交/回滚事务。
- 连接池配置在数据库模块中定义，支持池大小与回收策略。
- 通过Annotated依赖类型声明DbDep，简化路由函数签名。

```mermaid
classDiagram
class DatabaseModule {
+engine
+AsyncSessionLocal
+get_db() AsyncGenerator
}
class TodoRouter {
+get_todos(DbDep)
+create_todo(data, DbDep)
+update_todo(id, data, DbDep)
+delete_todo(id, DbDep)
+reorder_todos(items, DbDep)
+add_progress(id, data, DbDep)
+update_progress(id, log_id, data, DbDep)
}
DatabaseModule <.. TodoRouter : "依赖注入"
```

**图表来源**
- [backend/core/database.py:34-47](file://backend/core/database.py#L34-L47)
- [backend/api/v1/endpoints/todos.py:29-212](file://backend/api/v1/endpoints/todos.py#L29-L212)

**章节来源**
- [backend/core/database.py:10-47](file://backend/core/database.py#L10-L47)
- [backend/api/v1/endpoints/todos.py:29-41](file://backend/api/v1/endpoints/todos.py#L29-L41)

### 认证授权与安全中间件
- CORS中间件允许跨域请求，开发环境允许任意源，生产环境限制为前端域名。
- 健康检查接口提供服务状态监控。
- 前端通过Axios统一设置baseURL与错误拦截，保障一致的API体验。

```mermaid
sequenceDiagram
participant Browser as "浏览器"
participant FastAPI as "FastAPI应用"
participant CORS as "CORS中间件"
participant Handler as "路由处理器"
Browser->>FastAPI : "OPTIONS/GET/POST 请求"
FastAPI->>CORS : "检查跨域策略"
CORS-->>FastAPI : "允许/拒绝"
FastAPI->>Handler : "转发请求"
Handler-->>Browser : "响应"
```

**图表来源**
- [backend/core/app.py:28-34](file://backend/core/app.py#L28-L34)
- [frontend/src/api/http.ts:5-11](file://frontend/src/api/http.ts#L5-L11)

**章节来源**
- [backend/core/app.py:28-34](file://backend/core/app.py#L28-L34)
- [frontend/src/api/http.ts:1-24](file://frontend/src/api/http.ts#L1-L24)

### 请求响应数据绑定与验证
- Pydantic模型定义请求/响应结构，包含字段长度、范围、正则等约束。
- TodoCreate/TodoUpdate/TodoResponse分别用于创建、部分更新与响应。
- ProgressLogCreate/Update/Response用于进度日志的增删改查。
- WeeklyReportResponse/WeeklySummaryRequest/Response用于周报与AI摘要。

```mermaid
classDiagram
class TodoCreate {
+text : str
}
class TodoUpdate {
+text : str?
+completed : bool?
+week_day : int?
+hidden : bool?
+status : "pending|active"?
+priority : int?
}
class TodoResponse {
+id : int
+text : str
+completed : bool
+week_day : int?
+completed_at : datetime?
+hidden : bool
+status : "pending|active"
+started_at : datetime?
+priority : int
+progress_logs : list[ProgressLogResponse]
}
class ProgressLogCreate {
+content : str
}
class ProgressLogUpdate {
+content : str
}
class ProgressLogResponse {
+id : int
+todo_id : int
+content : str
+created_at : datetime
}
class WeeklyReportResponse {
+week_start : str
+week_end : str
+active : list[WeeklyTodoItem]
+completed : list[WeeklyTodoItem]
}
class WeeklySummaryRequest {
+report_text : str
}
class WeeklySummaryResponse {
+summary : str
}
TodoUpdate --> TodoResponse : "部分更新映射"
ProgressLogCreate --> ProgressLogResponse : "创建映射"
ProgressLogUpdate --> ProgressLogResponse : "更新映射"
```

**图表来源**
- [backend/schemas/todo.py:36-116](file://backend/schemas/todo.py#L36-L116)

**章节来源**
- [backend/schemas/todo.py:1-116](file://backend/schemas/todo.py#L1-L116)

### 错误处理与状态码管理
- 全局异常处理器捕获未处理异常，返回统一JSON格式错误响应。
- 路由层使用HTTPException抛出404/503/502等语义化状态码。
- 前端Axios拦截器统一处理响应错误，提取错误信息并输出日志。

```mermaid
flowchart TD
A["路由处理"] --> B{"业务异常?"}
B --> |是| C["抛出HTTPException(status)"]
B --> |否| D["正常返回响应"]
C --> E["全局异常处理器"]
E --> F["统一JSON错误响应"]
D --> G["FastAPI序列化响应"]
F --> H["前端拦截器处理"]
G --> H
```

**图表来源**
- [backend/core/app.py:40-51](file://backend/core/app.py#L40-L51)
- [backend/api/v1/endpoints/todos.py:67-88](file://backend/api/v1/endpoints/todos.py#L67-L88)
- [frontend/src/api/http.ts:13-21](file://frontend/src/api/http.ts#L13-L21)

**章节来源**
- [backend/core/app.py:40-51](file://backend/core/app.py#L40-L51)
- [backend/api/v1/endpoints/todos.py:67-88](file://backend/api/v1/endpoints/todos.py#L67-L88)
- [frontend/src/api/http.ts:13-21](file://frontend/src/api/http.ts#L13-L21)

### 异步路由实现模式
- 数据库操作：使用SQLAlchemy异步引擎与AsyncSession，所有CRUD函数均为async。
- 外部API调用：AI摘要生成通过urllib发起HTTP请求，设置超时与错误处理。
- 事务管理：依赖注入中自动提交/回滚，确保数据一致性。

```mermaid
sequenceDiagram
participant Router as "路由处理器"
participant DB as "AsyncSession"
participant Engine as "异步引擎"
participant AI as "外部AI服务"
Router->>DB : "执行异步查询/更新"
DB->>Engine : "发送SQL"
Engine-->>DB : "返回结果"
Router->>AI : "POST 摘要请求"
AI-->>Router : "返回摘要内容"
Router-->>Router : "返回响应"
```

**图表来源**
- [backend/core/database.py:10-26](file://backend/core/database.py#L10-L26)
- [backend/api/v1/endpoints/todos.py:167-212](file://backend/api/v1/endpoints/todos.py#L167-L212)

**章节来源**
- [backend/core/database.py:10-47](file://backend/core/database.py#L10-L47)
- [backend/api/v1/endpoints/todos.py:167-212](file://backend/api/v1/endpoints/todos.py#L167-L212)

### RESTful设计原则应用
- 资源命名：todos为复数名词，符合REST资源命名规范。
- 动词使用：使用标准HTTP动词进行资源操作（GET/POST/PUT/DELETE）。
- URL结构：层次清晰，父子资源通过路径关联（/todos/{id}/progress/{log_id}）。
- 状态码语义化：200/201/204/404/502/503等，准确表达操作结果。
- 响应一致性：统一使用Pydantic模型，确保数据结构稳定。

**章节来源**
- [backend/api/v1/endpoints/todos.py:32-212](file://backend/api/v1/endpoints/todos.py#L32-L212)
- [backend/schemas/todo.py:1-116](file://backend/schemas/todo.py#L1-L116)

## 依赖关系分析
- 应用工厂依赖配置与数据库模块，注册路由与中间件。
- 路由层依赖CRUD层与Pydantic模型，通过依赖注入获取数据库会话。
- CRUD层依赖ORM模型与数据库引擎，执行SQL操作。
- 前端通过HTTP客户端封装统一访问后端API。

```mermaid
graph TB
App["backend/core/app.py"] --> Config["backend/core/config.py"]
App --> DB["backend/core/database.py"]
App --> Router["backend/api/v1/endpoints/todos.py"]
Router --> CRUD["backend/crud/todo.py"]
CRUD --> Models["backend/models/todo.py"]
CRUD --> Schemas["backend/schemas/todo.py"]
FrontHTTP["frontend/src/api/http.ts"] --> FrontAPI["frontend/src/api/todo.ts"]
FrontAPI --> Types["frontend/src/types/todo.ts"]
```

**图表来源**
- [backend/core/app.py:13-78](file://backend/core/app.py#L13-L78)
- [backend/api/v1/endpoints/todos.py:10-25](file://backend/api/v1/endpoints/todos.py#L10-L25)
- [backend/crud/todo.py:9-16](file://backend/crud/todo.py#L9-L16)
- [frontend/src/api/http.ts:1-24](file://frontend/src/api/http.ts#L1-L24)
- [frontend/src/api/todo.ts:1-66](file://frontend/src/api/todo.ts#L1-L66)

**章节来源**
- [backend/core/app.py:13-78](file://backend/core/app.py#L13-L78)
- [backend/api/v1/endpoints/todos.py:10-25](file://backend/api/v1/endpoints/todos.py#L10-L25)
- [backend/crud/todo.py:9-16](file://backend/crud/todo.py#L9-L16)

## 性能考虑
- 异步数据库连接：使用SQLAlchemy异步引擎与连接池，减少阻塞，提升并发能力。
- 批量更新：优先使用批量UPDATE而非逐条查询，降低数据库压力。
- 查询优化：使用selectinload预加载关联数据，避免N+1查询问题。
- 外部API调用：设置合理超时与错误处理，避免阻塞主请求线程。
- 前端缓存：在前端层面合理缓存API响应，减少重复请求。

## 故障排除指南
- 数据库连接失败：检查数据库URL配置与连接池参数，确认网络连通性。
- 404未找到：确认资源ID是否存在，检查路由参数类型与范围。
- 503服务不可用：确认外部AI服务密钥配置，检查API地址与权限。
- 502网关错误：外部服务异常或超时，检查网络与服务可用性。
- CORS跨域问题：确认CORS中间件配置与允许的源列表。

**章节来源**
- [backend/core/config.py:12-41](file://backend/core/config.py#L12-L41)
- [backend/api/v1/endpoints/todos.py:169-173](file://backend/api/v1/endpoints/todos.py#L169-L173)
- [backend/core/app.py:28-34](file://backend/core/app.py#L28-L34)

## 结论
本项目通过FastAPI实现了模块化、可扩展的API路由设计，结合依赖注入、Pydantic数据绑定与异步数据库操作，提供了高性能、易维护的后端服务。路由分组与命名空间管理确保了版本演进的平滑过渡，而RESTful设计原则的应用使API具备良好的语义化与一致性。配合前端Axios封装与统一错误处理，整体用户体验得到显著提升。

## 附录
- 配置文件位置：backend/core/config.py
- 应用入口：main.py
- 路由定义：backend/api/v1/endpoints/todos.py
- 数据模型：backend/models/todo.py
- Pydantic模型：backend/schemas/todo.py
- CRUD层：backend/crud/todo.py
- 数据库连接：backend/core/database.py
- 前端HTTP封装：frontend/src/api/http.ts
- 前端API封装：frontend/src/api/todo.ts
- 前端类型定义：frontend/src/types/todo.ts