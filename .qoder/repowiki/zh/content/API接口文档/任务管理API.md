# 任务管理API

<cite>
**本文引用的文件**
- [backend/api/v1/endpoints/todos.py](file://backend/api/v1/endpoints/todos.py)
- [backend/crud/todo.py](file://backend/crud/todo.py)
- [backend/models/todo.py](file://backend/models/todo.py)
- [backend/schemas/todo.py](file://backend/schemas/todo.py)
- [backend/core/app.py](file://backend/core/app.py)
- [backend/core/config.py](file://backend/core/config.py)
- [backend/core/database.py](file://backend/core/database.py)
- [frontend/src/api/todo.ts](file://frontend/src/api/todo.ts)
- [frontend/src/api/http.ts](file://frontend/src/api/http.ts)
- [frontend/src/types/todo.ts](file://frontend/src/types/todo.ts)
- [main.py](file://main.py)
</cite>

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
- POST /api/v1/todos/reorder：批量更新排序优先级
- POST /api/v1/todos/{id}/progress：添加任务进度日志
- PUT /api/v1/todos/{id}/progress/{log_id}：更新任务进度日志
- GET /api/v1/weekly-report：获取本周工作报告
- POST /api/v1/weekly-summary：AI生成周工作总结

文档包含请求参数、响应格式、状态码说明、错误处理、数据验证规则、业务约束、调用示例与调试技巧。

## 项目结构
后端采用FastAPI + SQLAlchemy异步ORM，按领域分层组织：
- 核心层：应用工厂、配置、数据库连接
- API层：v1版本路由与端点
- 业务层：CRUD操作封装
- 模型层：SQLAlchemy ORM模型
- 模式层：Pydantic数据校验模型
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
ROUTER --> DB
APP --> CFG
DB --> CFG
```

图表来源
- [backend/core/app.py:13-78](file://backend/core/app.py#L13-L78)
- [backend/api/v1/endpoints/todos.py:27-212](file://backend/api/v1/endpoints/todos.py#L27-L212)
- [backend/crud/todo.py:1-244](file://backend/crud/todo.py#L1-L244)
- [backend/models/todo.py:11-53](file://backend/models/todo.py#L11-L53)
- [backend/schemas/todo.py:1-116](file://backend/schemas/todo.py#L1-L116)
- [backend/core/database.py:10-46](file://backend/core/database.py#L10-L46)
- [backend/core/config.py:6-45](file://backend/core/config.py#L6-L45)
- [frontend/src/api/http.ts:1-23](file://frontend/src/api/http.ts#L1-L23)
- [frontend/src/api/todo.ts:1-66](file://frontend/src/api/todo.ts#L1-L66)
- [frontend/src/types/todo.ts:1-66](file://frontend/src/types/todo.ts#L1-L66)

章节来源
- [backend/core/app.py:13-78](file://backend/core/app.py#L13-L78)
- [backend/api/v1/endpoints/todos.py:27-212](file://backend/api/v1/endpoints/todos.py#L27-L212)
- [backend/crud/todo.py:1-244](file://backend/crud/todo.py#L1-L244)
- [backend/models/todo.py:11-53](file://backend/models/todo.py#L11-L53)
- [backend/schemas/todo.py:1-116](file://backend/schemas/todo.py#L1-L116)
- [backend/core/database.py:10-46](file://backend/core/database.py#L10-L46)
- [backend/core/config.py:6-45](file://backend/core/config.py#L6-L45)
- [frontend/src/api/http.ts:1-23](file://frontend/src/api/http.ts#L1-L23)
- [frontend/src/api/todo.ts:1-66](file://frontend/src/api/todo.ts#L1-L66)
- [frontend/src/types/todo.ts:1-66](file://frontend/src/types/todo.ts#L1-L66)

## 核心组件
- 应用工厂与路由注册：集中注册CORS、路由、全局异常处理、健康检查与静态文件服务。
- 数据库依赖注入：提供异步会话，自动提交/回滚事务。
- CRUD封装：封装数据库读写逻辑，不包含HTTP耦合。
- 数据模式：使用Pydantic进行请求/响应数据校验与序列化。
- ORM模型：定义todos与progress_logs表结构及关系。
- 前端HTTP封装：统一baseURL、超时、错误拦截。

章节来源
- [backend/core/app.py:13-78](file://backend/core/app.py#L13-L78)
- [backend/core/database.py:34-46](file://backend/core/database.py#L34-L46)
- [backend/crud/todo.py:23-133](file://backend/crud/todo.py#L23-L133)
- [backend/schemas/todo.py:10-116](file://backend/schemas/todo.py#L10-L116)
- [backend/models/todo.py:11-53](file://backend/models/todo.py#L11-L53)
- [frontend/src/api/http.ts:1-23](file://frontend/src/api/http.ts#L1-L23)

## 架构总览
后端采用分层架构，API端点通过依赖注入获取数据库会话，调用CRUD层完成业务逻辑，最终返回Pydantic模型序列化的JSON响应。前端通过Axios封装统一访问/api/v1前缀。

```mermaid
sequenceDiagram
participant FE as "前端"
participant HTTP as "HTTP客户端"
participant API as "FastAPI路由"
participant CRUD as "CRUD层"
participant DB as "数据库"
FE->>HTTP : 发送请求
HTTP->>API : /api/v1/todos
API->>CRUD : 调用业务方法
CRUD->>DB : 执行SQL
DB-->>CRUD : 返回结果
CRUD-->>API : Pydantic模型
API-->>HTTP : JSON响应
HTTP-->>FE : 响应数据
```

图表来源
- [backend/api/v1/endpoints/todos.py:32-121](file://backend/api/v1/endpoints/todos.py#L32-L121)
- [backend/crud/todo.py:23-118](file://backend/crud/todo.py#L23-L118)
- [backend/core/database.py:34-46](file://backend/core/database.py#L34-L46)
- [frontend/src/api/http.ts:5-11](file://frontend/src/api/http.ts#L5-L11)

## 详细接口文档

### 通用约定
- 基础URL：/api/v1
- Content-Type：application/json
- 认证：本项目未实现认证中间件，默认允许访问
- CORS：开发环境允许任意来源，生产环境限制为前端地址

章节来源
- [backend/core/app.py:28-34](file://backend/core/app.py#L28-L34)
- [frontend/src/api/http.ts:5-11](file://frontend/src/api/http.ts#L5-L11)

### GET /api/v1/todos
- 功能：获取所有待办事项，按优先级与创建时间升序排列
- 认证：否
- 请求参数：无
- 成功响应：数组，元素为TodoResponse对象
- 状态码：
  - 200 OK：成功
- 错误处理：
  - 500 服务器内部错误：未捕获异常
- 数据验证与业务约束：
  - 返回包含进度日志列表
  - 排序规则：priority升序，created_at升序
- 请求示例（curl）
  - curl -i http://localhost:8000/api/v1/todos
- 响应示例（简化）
  - [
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
        "progress_logs": []
      }
    ]
- 调试技巧：
  - 使用浏览器Swagger UI查看交互式文档：/api/docs
  - 检查数据库连接与表结构是否正确
  - 在debug模式下观察SQL日志

章节来源
- [backend/api/v1/endpoints/todos.py:32-41](file://backend/api/v1/endpoints/todos.py#L32-L41)
- [backend/crud/todo.py:23-37](file://backend/crud/todo.py#L23-L37)
- [backend/schemas/todo.py:51-64](file://backend/schemas/todo.py#L51-L64)

### POST /api/v1/todos
- 功能：创建新的待办事项，初始状态为pending
- 认证：否
- 请求体：TodoCreate
  - text: string，必填，长度1-500
- 成功响应：TodoResponse
- 状态码：
  - 201 Created：成功创建
  - 422 Unprocessable Entity：请求体校验失败
  - 500 服务器内部错误：未捕获异常
- 错误处理：
  - 422：Pydantic校验失败
  - 500：数据库异常
- 数据验证与业务约束：
  - 文本去首尾空格
  - 初始状态：pending
- 请求示例（curl）
  - curl -X POST http://localhost:8000/api/v1/todos -H "Content-Type: application/json" -d '{"text":"学习API文档"}'
- 响应示例（简化）
  - {
      "id": 2,
      "text": "学习API文档",
      "completed": false,
      "week_day": null,
      "completed_at": null,
      "hidden": false,
      "status": "pending",
      "started_at": null,
      "priority": 1,
      "progress_logs": []
    }
- 调试技巧：
  - 检查text长度与字符集
  - 确认数据库连接池可用

章节来源
- [backend/api/v1/endpoints/todos.py:44-53](file://backend/api/v1/endpoints/todos.py#L44-L53)
- [backend/crud/todo.py:40-54](file://backend/crud/todo.py#L40-L54)
- [backend/schemas/todo.py:36-39](file://backend/schemas/todo.py#L36-L39)

### PUT /api/v1/todos/{id}
- 功能：按字段部分更新待办事项，未传字段保持不变
- 认证：否
- 路径参数：
  - id: integer，必填，>0
- 请求体：TodoUpdate（可选字段）
  - text: string，长度1-500
  - completed: boolean
  - week_day: integer，范围1-7
  - hidden: boolean
  - status: string，枚举值pending|active
  - priority: integer，>=1
- 成功响应：TodoResponse
- 状态码：
  - 200 OK：成功更新
  - 404 Not Found：任务不存在
  - 422 Unprocessable Entity：请求体校验失败
  - 500 服务器内部错误：未捕获异常
- 错误处理：
  - 404：任务不存在
  - 422：字段校验失败
  - 500：数据库异常
- 数据验证与业务约束：
  - 文本去首尾空格
  - completed=true时设置completed_at为当前时间
  - status设为active且started_at为空时设置started_at为当前时间
  - week_day为1-7或null
- 请求示例（curl）
  - curl -X PUT http://localhost:8000/api/v1/todos/1 -H "Content-Type: application/json" -d '{"completed":true,"priority":2}'
- 响应示例（简化）
  - {
      "id": 1,
      "text": "示例任务",
      "completed": true,
      "week_day": 1,
      "completed_at": "2025-04-05T12:00:00Z",
      "hidden": false,
      "status": "active",
      "started_at": "2025-04-05T11:00:00Z",
      "priority": 2,
      "progress_logs": []
    }
- 调试技巧：
  - 使用Swagger UI测试不同字段组合
  - 检查状态机转换（pending->active）

章节来源
- [backend/api/v1/endpoints/todos.py:56-71](file://backend/api/v1/endpoints/todos.py#L56-L71)
- [backend/crud/todo.py:57-99](file://backend/crud/todo.py#L57-L99)
- [backend/schemas/todo.py:41-49](file://backend/schemas/todo.py#L41-L49)

### DELETE /api/v1/todos/{id}
- 功能：删除指定待办事项（级联删除其进度日志）
- 认证：否
- 路径参数：
  - id: integer，必填，>0
- 成功响应：无内容
- 状态码：
  - 204 No Content：删除成功
  - 404 Not Found：任务不存在
  - 500 服务器内部错误：未捕获异常
- 错误处理：
  - 404：任务不存在
  - 500：数据库异常
- 数据验证与业务约束：
  - 不存在的任务返回404
- 请求示例（curl）
  - curl -X DELETE http://localhost:8000/api/v1/todos/1
- 响应示例（简化）
  - 无响应体
- 调试技巧：
  - 删除后确认关联进度日志也被清理

章节来源
- [backend/api/v1/endpoints/todos.py:74-89](file://backend/api/v1/endpoints/todos.py#L74-L89)
- [backend/crud/todo.py:102-118](file://backend/crud/todo.py#L102-L118)

### POST /api/v1/todos/reorder
- 功能：批量更新排序优先级
- 认证：否
- 请求体：数组，元素为ReorderItem
  - id: integer，>0
  - priority: integer，>=1
- 成功响应：APIResponse
  - success: true
  - message: "排序已保存"
- 状态码：
  - 200 OK：成功
  - 422 Unprocessable Entity：请求体校验失败
  - 500 服务器内部错误：未捕获异常
- 错误处理：
  - 422：字段校验失败
  - 500：数据库异常
- 数据验证与业务约束：
  - 批量UPDATE，避免多次往返
- 请求示例（curl）
  - curl -X POST http://localhost:8000/api/v1/todos/reorder -H "Content-Type: application/json" -d '[{"id":1,"priority":3},{"id":2,"priority":1}]'
- 响应示例（简化）
  - {"success":true,"message":"排序已保存","data":null,"error":null}
- 调试技巧：
  - 一次提交多个重排项，减少网络开销

章节来源
- [backend/api/v1/endpoints/todos.py:91-100](file://backend/api/v1/endpoints/todos.py#L91-L100)
- [backend/crud/todo.py:121-132](file://backend/crud/todo.py#L121-L132)
- [backend/schemas/todo.py:69-73](file://backend/schemas/todo.py#L69-L73)

### POST /api/v1/todos/{id}/progress
- 功能：为指定待办事项新增一条进度日志
- 认证：否
- 路径参数：
  - id: integer，>0
- 请求体：ProgressLogCreate
  - content: string，长度1-2000
- 成功响应：ProgressLogResponse
- 状态码：
  - 201 Created：成功
  - 404 Not Found：任务不存在
  - 422 Unprocessable Entity：请求体校验失败
  - 500 服务器内部错误：未捕获异常
- 错误处理：
  - 404：任务不存在
  - 422：content长度校验失败
  - 500：数据库异常
- 数据验证与业务约束：
  - 文本去首尾空格
  - 自动关联到目标任务
- 请求示例（curl）
  - curl -X POST http://localhost:8000/api/v1/todos/1/progress -H "Content-Type: application/json" -d '{"content":"完成需求分析"}'
- 响应示例（简化）
  - {"id":1,"todo_id":1,"content":"完成需求分析","created_at":"2025-04-05T12:00:00Z"}
- 调试技巧：
  - 检查任务是否存在再添加日志

章节来源
- [backend/api/v1/endpoints/todos.py:103-121](file://backend/api/v1/endpoints/todos.py#L103-L121)
- [backend/crud/todo.py:137-158](file://backend/crud/todo.py#L137-L158)
- [backend/schemas/todo.py:15-29](file://backend/schemas/todo.py#L15-L29)

### PUT /api/v1/todos/{id}/progress/{log_id}
- 功能：修改指定进度日志的内容
- 认证：否
- 路径参数：
  - id: integer，>0
  - log_id: integer，>0
- 请求体：ProgressLogUpdate
  - content: string，长度1-2000
- 成功响应：ProgressLogResponse
- 状态码：
  - 200 OK：成功
  - 404 Not Found：进度日志不存在或不属于该任务
  - 422 Unprocessable Entity：请求体校验失败
  - 500 服务器内部错误：未捕获异常
- 错误处理：
  - 404：日志不存在或跨任务
  - 422：content长度校验失败
  - 500：数据库异常
- 数据验证与业务约束：
  - 校验日志属于目标任务
  - 文本去首尾空格
- 请求示例（curl）
  - curl -X PUT http://localhost:8000/api/v1/todos/1/progress/1 -H "Content-Type: application/json" -d '{"content":"修正设计缺陷"}'
- 响应示例（简化）
  - {"id":1,"todo_id":1,"content":"修正设计缺陷","created_at":"2025-04-05T12:00:00Z"}
- 调试技巧：
  - 更新前先查询日志详情，确保归属正确

章节来源
- [backend/api/v1/endpoints/todos.py:124-141](file://backend/api/v1/endpoints/todos.py#L124-L141)
- [backend/crud/todo.py:161-181](file://backend/crud/todo.py#L161-L181)
- [backend/schemas/todo.py:20-23](file://backend/schemas/todo.py#L20-L23)

### GET /api/v1/weekly-report
- 功能：获取本周进行中和已完成的任务数据，用于展示和生成周报
- 认证：否
- 请求参数：无
- 成功响应：WeeklyReportResponse
  - week_start: string（YYYY-MM-DD）
  - week_end: string（YYYY-MM-DD）
  - active: list[WeeklyTodoItem]
  - completed: list[WeeklyTodoItem]
- 状态码：
  - 200 OK：成功
  - 500 服务器内部错误：未捕获异常
- 错误处理：
  - 500：数据库异常
- 数据验证与业务约束：
  - active：status=active且未完成
  - completed：本周完成的任务
- 请求示例（curl）
  - curl http://localhost:8000/api/v1/weekly-report
- 响应示例（简化）
  - {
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
    }
- 调试技巧：
  - 检查本周起止日期计算逻辑

章节来源
- [backend/api/v1/endpoints/todos.py:149-158](file://backend/api/v1/endpoints/todos.py#L149-L158)
- [backend/crud/todo.py:186-243](file://backend/crud/todo.py#L186-L243)
- [backend/schemas/todo.py:90-96](file://backend/schemas/todo.py#L90-L96)

### POST /api/v1/weekly-summary
- 功能：调用DeepSeek API，基于周报数据生成专业的工作总结
- 认证：否
- 请求体：WeeklySummaryRequest
  - report_text: string，必填，长度>=1
- 成功响应：WeeklySummaryResponse
  - summary: string
- 状态码：
  - 200 OK：成功
  - 400 Bad Request：report_text为空
  - 503 Service Unavailable：未配置API Key
  - 502 Bad Gateway：AI服务调用失败
  - 500 服务器内部错误：未捕获异常
- 错误处理：
  - 400：report_text为空
  - 503：未配置DeepSeek API Key
  - 502：AI服务不可达或返回错误
  - 500：其他异常
- 数据验证与业务约束：
  - report_text必须提供
  - 需要在配置中设置deepseek_api_key与deepseek_api_url
- 请求示例（curl）
  - curl -X POST http://localhost:8000/api/v1/weekly-summary -H "Content-Type: application/json" -d '{"report_text":"本周进行中：示例任务..."}'
- 响应示例（简化）
  - {"summary":"本周工作完成情况良好，建议下周一继续推进..."}
- 调试技巧：
  - 确认.env中配置了DEEPSEEK_API_KEY与DEEPSEEK_API_URL
  - 检查网络连通性与超时设置

章节来源
- [backend/api/v1/endpoints/todos.py:161-212](file://backend/api/v1/endpoints/todos.py#L161-L212)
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
+string status
+datetime started_at
+int priority
+datetime created_at
}
class ProgressLog {
+int id
+int todo_id
+string content
+datetime created_at
}
class TodoCreate {
+string text
}
class TodoUpdate {
+string text
+bool completed
+int week_day
+bool hidden
+string status
+int priority
}
class TodoResponse {
+int id
+string text
+bool completed
+int week_day
+datetime completed_at
+bool hidden
+string status
+datetime started_at
+int priority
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
}
class ReorderItem {
+int id
+int priority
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
Todo "1" o-- "many" ProgressLog : "back_populates"
TodoResponse --> ProgressLogResponse : "包含"
WeeklyReportResponse --> WeeklyTodoItem : "包含"
```

图表来源
- [backend/models/todo.py:11-53](file://backend/models/todo.py#L11-L53)
- [backend/schemas/todo.py:36-116](file://backend/schemas/todo.py#L36-L116)

章节来源
- [backend/models/todo.py:11-53](file://backend/models/todo.py#L11-L53)
- [backend/schemas/todo.py:36-116](file://backend/schemas/todo.py#L36-L116)

## 性能与并发特性
- 异步数据库：使用SQLAlchemy异步引擎与会话，提升I/O密集型场景性能
- 连接池：默认pool_size=10，max_overflow=20，适合中等并发
- 批量更新：reorder接口使用批量UPDATE，避免N次往返
- 关系加载：使用selectinload预加载进度日志，减少N+1查询
- 事务管理：依赖注入自动提交/回滚，保证一致性

章节来源
- [backend/core/database.py:10-26](file://backend/core/database.py#L10-L26)
- [backend/crud/todo.py:32-37](file://backend/crud/todo.py#L32-L37)
- [backend/crud/todo.py:128-132](file://backend/crud/todo.py#L128-L132)

## 故障排查指南
- 404 Not Found
  - 检查任务ID是否存在
  - 更新进度日志时确认日志属于目标任务
- 422 Unprocessable Entity
  - 校验请求体字段长度与范围
  - 确认枚举值符合要求
- 500 Internal Server Error
  - 查看服务器日志
  - 检查数据库连接与权限
- 503 Service Unavailable（AI周报）
  - 确认DEEPSEEK_API_KEY与DEEPSEEK_API_URL已配置
- 502 Bad Gateway（AI周报）
  - 检查网络连通性与AI服务可用性
- 前端调试
  - 使用浏览器控制台查看Axios拦截器错误信息
  - 在Swagger UI中直接测试接口

章节来源
- [backend/api/v1/endpoints/todos.py:67-88](file://backend/api/v1/endpoints/todos.py#L67-L88)
- [backend/api/v1/endpoints/todos.py:169-211](file://backend/api/v1/endpoints/todos.py#L169-L211)
- [frontend/src/api/http.ts:14-21](file://frontend/src/api/http.ts#L14-L21)

## 结论
本任务管理API提供了完整的待办事项生命周期管理能力，包含任务 CRUD、进度日志、排序重排、周报数据与AI总结生成功能。通过清晰的分层架构、严格的参数校验与完善的错误处理，确保了系统的稳定性与可维护性。建议在生产环境中启用认证与授权机制，并根据业务规模调整数据库连接池参数。