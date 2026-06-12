# 进度跟踪API

<cite>
**本文档引用的文件**
- [todos.py](file://backend/api/v1/endpoints/todos.py)
- [todo.py](file://backend/models/todo.py)
- [todo.py](file://backend/schemas/todo.py)
- [todo.py](file://backend/crud/todo.py)
- [config.py](file://backend/core/config.py)
- [database.py](file://backend/core/database.py)
- [app.py](file://backend/core/app.py)
- [todo.ts](file://frontend/src/api/todo.ts)
- [todo.ts](file://frontend/src/types/todo.ts)
</cite>

## 目录
1. [简介](#简介)
2. [项目结构](#项目结构)
3. [核心组件](#核心组件)
4. [架构概览](#架构概览)
5. [详细组件分析](#详细组件分析)
6. [依赖关系分析](#依赖关系分析)
7. [性能考虑](#性能考虑)
8. [故障排除指南](#故障排除指南)
9. [结论](#结论)
10. [附录](#附录)

## 简介

本文件为进度跟踪功能的完整API文档，专注于以下两个核心接口：

- **POST /api/v1/todos/{todo_id}/progress**：为指定待办事项添加进度日志
- **PUT /api/v1/todos/{todo_id}/progress/{log_id}**：更新指定进度日志内容

该功能允许用户对任务执行过程进行实时记录和追踪，支持多层级的时间戳管理、内容格式验证和数据一致性保证。文档将详细说明进度日志的数据结构、时间戳管理策略、内容格式要求，并提供完整的增删改查操作示例和最佳实践指导。

## 项目结构

该项目采用前后端分离的架构设计，后端使用FastAPI框架，前端使用Vue.js技术栈。进度跟踪功能位于后端API层，通过ORM模型与数据库进行交互。

```mermaid
graph TB
subgraph "前端层"
FE_API[前端API封装<br/>todo.ts]
FE_TYPES[类型定义<br/>todo.ts]
FE_COMPONENTS[Vue组件<br/>TaskList.vue]
end
subgraph "后端层"
API_ROUTER[API路由<br/>todos.py]
CRUD_LAYER[CRUD层<br/>todo.py]
MODELS[ORM模型<br/>todo.py]
SCHEMAS[数据模式<br/>todo.py]
end
subgraph "基础设施"
DATABASE[数据库<br/>MySQL]
CONFIG[配置管理<br/>config.py]
DB_ENGINE[数据库引擎<br/>database.py]
end
FE_API --> API_ROUTER
FE_TYPES --> FE_API
FE_COMPONENTS --> FE_API
API_ROUTER --> CRUD_LAYER
CRUD_LAYER --> MODELS
MODELS --> DATABASE
CRUD_LAYER --> SCHEMAS
API_ROUTER --> CONFIG
CRUD_LAYER --> DB_ENGINE
```

**图表来源**
- [todos.py:1-212](file://backend/api/v1/endpoints/todos.py#L1-L212)
- [todo.py:1-244](file://backend/crud/todo.py#L1-L244)
- [todo.py:1-53](file://backend/models/todo.py#L1-L53)

**章节来源**
- [todos.py:1-212](file://backend/api/v1/endpoints/todos.py#L1-L212)
- [todo.py:1-53](file://backend/models/todo.py#L1-L53)
- [todo.py:1-116](file://backend/schemas/todo.py#L1-L116)

## 核心组件

### 进度日志数据模型

进度跟踪功能基于以下核心数据结构：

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
+ProgressLog[] progress_logs
}
class ProgressLog {
+int id
+int todo_id
+string content
+datetime created_at
+Todo todo
}
Todo "1" --> "0..*" ProgressLog : "has many"
ProgressLog --> Todo : "belongs to"
```

**图表来源**
- [todo.py:11-53](file://backend/models/todo.py#L11-L53)

### API端点定义

系统提供了两个主要的进度跟踪API端点：

| 方法 | 路径 | 描述 | 状态码 |
|------|------|------|--------|
| POST | `/api/v1/todos/{todo_id}/progress` | 为指定待办事项添加进度日志 | 201, 404 |
| PUT | `/api/v1/todos/{todo_id}/progress/{log_id}` | 更新指定进度日志内容 | 200, 404 |

**章节来源**
- [todos.py:103-141](file://backend/api/v1/endpoints/todos.py#L103-L141)
- [todo.py:10-31](file://backend/schemas/todo.py#L10-L31)

## 架构概览

进度跟踪功能采用分层架构设计，确保关注点分离和代码可维护性：

```mermaid
sequenceDiagram
participant Client as 客户端
participant API as API路由器
participant CRUD as CRUD层
participant ORM as ORM模型
participant DB as MySQL数据库
Client->>API : POST /api/v1/todos/{todo_id}/progress
API->>API : 验证请求参数
API->>CRUD : add_progress_log(todo_id, data)
CRUD->>ORM : 查询Todo是否存在
ORM->>DB : SELECT todos WHERE id=todo_id
DB-->>ORM : 返回查询结果
ORM-->>CRUD : Todo存在
CRUD->>ORM : 创建ProgressLog记录
ORM->>DB : INSERT INTO progress_logs
DB-->>ORM : 返回新记录
ORM-->>CRUD : ProgressLog实例
CRUD-->>API : ProgressLogResponse
API-->>Client : 201 Created + 进度日志数据
Note over Client,DB : 进度日志创建流程
```

**图表来源**
- [todos.py:111-121](file://backend/api/v1/endpoints/todos.py#L111-L121)
- [todo.py:137-158](file://backend/crud/todo.py#L137-L158)

**章节来源**
- [todos.py:1-212](file://backend/api/v1/endpoints/todos.py#L1-L212)
- [todo.py:1-244](file://backend/crud/todo.py#L1-L244)

## 详细组件分析

### 进度日志数据结构详解

#### 基础字段定义

| 字段名 | 类型 | 必填 | 长度限制 | 描述 | 默认值 |
|--------|------|------|----------|------|--------|
| id | integer | 否 | - | 进度日志唯一标识符 | 自动递增 |
| todo_id | integer | 是 | - | 关联的待办事项ID | - |
| content | string | 是 | 1-2000字符 | 进度内容描述 | - |
| created_at | datetime | 否 | - | 记录创建时间 | 数据库默认值 |

#### 请求和响应模式

```mermaid
erDiagram
PROGRESS_LOG {
bigint id PK
bigint todo_id FK
text content
datetime created_at
}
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
datetime created_at
}
TODO ||--o{ PROGRESS_LOG : "has many"
```

**图表来源**
- [todo.py:11-53](file://backend/models/todo.py#L11-L53)
- [todo.py:10-31](file://backend/schemas/todo.py#L10-L31)

**章节来源**
- [todo.py:10-31](file://backend/schemas/todo.py#L10-L31)
- [todo.py:38-53](file://backend/models/todo.py#L38-L53)

### 时间戳管理策略

系统采用多层次的时间戳管理机制：

1. **数据库层面**：使用MySQL的`server_default=func.now()`自动设置创建时间
2. **业务逻辑层面**：任务状态变更时自动更新相关时间戳
3. **API响应层面**：统一返回ISO 8601格式的时间字符串

#### 时间戳同步流程

```mermaid
flowchart TD
Start([操作开始]) --> CheckType{"操作类型"}
CheckType --> |创建进度日志| CreateLog["创建ProgressLog记录"]
CheckType --> |更新任务状态| UpdateStatus["更新任务状态"]
CheckType --> |查询数据| QueryData["查询数据库"]
CreateLog --> SetTimestamp["设置created_at时间戳"]
UpdateStatus --> CheckStatus{"状态变更？"}
CheckStatus --> |是| UpdateTimes["更新started_at/completed_at"]
CheckStatus --> |否| SkipTimes["跳过时间戳更新"]
QueryData --> ReturnData["返回带时间戳的数据"]
SetTimestamp --> CommitTransaction["提交事务"]
UpdateTimes --> CommitTransaction
SkipTimes --> CommitTransaction
CommitTransaction --> End([操作完成])
ReturnData --> End
```

**图表来源**
- [todo.py:77-99](file://backend/crud/todo.py#L77-L99)
- [todo.py:48-50](file://backend/models/todo.py#L48-L50)

**章节来源**
- [todo.py:77-99](file://backend/crud/todo.py#L77-L99)
- [todo.py:20-27](file://backend/models/todo.py#L20-L27)

### 内容格式要求

#### 输入验证规则

| 字段 | 验证规则 | 错误信息 | 示例 |
|------|----------|----------|------|
| content | 非空且长度1-2000字符 | "进度内容必须在1-2000字符之间" | "完成需求分析和原型设计" |
| todo_id | 存在性验证 | "待办事项不存在" | 123 |
| log_id | 存在性验证 | "进度日志不存在" | 456 |

#### 数据清理策略

系统在保存前自动执行以下清理操作：
- 去除首尾空白字符
- 长度截断至最大限制
- 特殊字符转义处理

**章节来源**
- [todo.py:10-23](file://backend/schemas/todo.py#L10-L23)
- [todo.py:154-178](file://backend/crud/todo.py#L154-L178)

### API端点详细说明

#### 添加进度日志 (POST)

**端点定义**
- **方法**：POST
- **路径**：`/api/v1/todos/{todo_id}/progress`
- **鉴权**：需要API密钥
- **内容类型**：application/json

**请求体结构**
```json
{
  "content": "任务完成情况描述"
}
```

**响应结构**
```json
{
  "id": 1,
  "todo_id": 123,
  "content": "任务完成情况描述",
  "created_at": "2024-01-15T10:30:00Z"
}
```

**状态码说明**
- 201：创建成功
- 400：请求参数无效
- 404：关联的待办事项不存在
- 500：服务器内部错误

#### 更新进度日志 (PUT)

**端点定义**
- **方法**：PUT
- **路径**：`/api/v1/todos/{todo_id}/progress/{log_id}`
- **鉴权**：需要API密钥
- **内容类型**：application/json

**请求体结构**
```json
{
  "content": "更新后的任务完成情况描述"
}
```

**响应结构**
```json
{
  "id": 1,
  "todo_id": 123,
  "content": "更新后的任务完成情况描述",
  "created_at": "2024-01-15T10:30:00Z"
}
```

**状态码说明**
- 200：更新成功
- 400：请求参数无效
- 404：进度日志不存在或不属于指定任务
- 500：服务器内部错误

**章节来源**
- [todos.py:103-141](file://backend/api/v1/endpoints/todos.py#L103-L141)

### 前端集成示例

#### Vue.js组件集成

```typescript
// 前端API封装
export async function addProgressLog(todoId: number, content: string): Promise<ProgressLog> {
  const { data } = await http.post<ProgressLog>(`/todos/${todoId}/progress`, { content })
  return data
}

export async function updateProgressLog(todoId: number, logId: number, content: string): Promise<ProgressLog> {
  const { data } = await http.put<ProgressLog>(`/todos/${todoId}/progress/${logId}`, { content })
  return data
}
```

**章节来源**
- [todo.ts:41-51](file://frontend/src/api/todo.ts#L41-L51)
- [todo.ts:3-8](file://frontend/src/types/todo.ts#L3-L8)

## 依赖关系分析

### 数据库关系映射

进度跟踪功能的数据库设计遵循外键约束和级联删除策略：

```mermaid
graph LR
subgraph "数据库表结构"
Todos[todos表<br/>主键: id<br/>外键: 无]
ProgressLogs[progress_logs表<br/>主键: id<br/>外键: todo_id -> todos.id<br/>约束: ON DELETE CASCADE]
end
subgraph "业务逻辑"
TodoModel[Todo ORM模型<br/>关系: progress_logs]
LogModel[ProgressLog ORM模型<br/>关系: todo]
end
subgraph "数据一致性"
CascadeDelete[级联删除]
ForeignKeys[外键约束]
end
Todos --> ProgressLogs
TodoModel --> LogModel
ProgressLogs -.-> CascadeDelete
Todos -.-> ForeignKeys
```

**图表来源**
- [todo.py:44-46](file://backend/models/todo.py#L44-L46)
- [todo.py:102-118](file://backend/crud/todo.py#L102-L118)

### 错误处理机制

系统实现了多层次的错误处理策略：

```mermaid
flowchart TD
Request[API请求] --> Validation[参数验证]
Validation --> Valid{验证通过？}
Valid --> |否| ValidationError[返回400错误]
Valid --> |是| BusinessLogic[业务逻辑处理]
BusinessLogic --> Operation[数据库操作]
Operation --> Success{操作成功？}
Success --> |否| DatabaseError[返回500错误]
Success --> |是| Response[返回2xx响应]
ValidationError --> End[结束]
DatabaseError --> End
Response --> End
```

**图表来源**
- [todos.py:115-140](file://backend/api/v1/endpoints/todos.py#L115-L140)
- [app.py:40-51](file://backend/core/app.py#L40-L51)

**章节来源**
- [todos.py:115-140](file://backend/api/v1/endpoints/todos.py#L115-L140)
- [app.py:40-51](file://backend/core/app.py#L40-L51)

## 性能考虑

### 数据库优化策略

1. **索引设计**：在`progress_logs.todo_id`上建立索引以加速查询
2. **批量操作**：支持批量更新排序优先级，减少数据库往返次数
3. **连接池管理**：配置适当的连接池大小和超时时间

### 缓存策略

```mermaid
graph TB
subgraph "缓存层次"
Request[API请求] --> CacheCheck{缓存命中？}
CacheCheck --> |是| ReturnCache[直接返回缓存]
CacheCheck --> |否| DBQuery[数据库查询]
DBQuery --> CacheStore[存储到缓存]
CacheStore --> ReturnData[返回数据]
ReturnCache --> End[结束]
ReturnData --> End
end
subgraph "缓存失效"
ExpireTimer[定时器触发]
ManualClear[手动清除]
ExpireTimer --> InvalidateCache[失效缓存]
ManualClear --> InvalidateCache
end
```

### 并发控制

系统采用以下并发控制机制：
- 使用异步数据库连接确保高并发场景下的稳定性
- 实现事务回滚机制防止数据不一致
- 避免死锁的查询顺序策略

## 故障排除指南

### 常见问题及解决方案

#### 1. 进度日志创建失败

**问题症状**：返回404错误，提示"待办事项不存在"

**可能原因**：
- 指定的`todo_id`不存在
- 数据库连接异常
- 权限不足

**解决步骤**：
1. 验证`todo_id`的有效性
2. 检查数据库连接状态
3. 确认用户权限

#### 2. 进度日志更新失败

**问题症状**：返回404错误，提示"进度日志不存在"

**可能原因**：
- 指定的`log_id`不存在
- 日志不属于指定的`todo_id`
- 内容格式不符合要求

**解决步骤**：
1. 验证`log_id`和`todo_id`的关联关系
2. 检查内容长度限制
3. 确认请求格式正确

#### 3. 数据库连接问题

**问题症状**：频繁出现500错误

**可能原因**：
- 数据库连接池耗尽
- 网络连接不稳定
- 配置参数错误

**解决步骤**：
1. 检查数据库配置
2. 调整连接池参数
3. 实施重连机制

**章节来源**
- [todos.py:115-140](file://backend/api/v1/endpoints/todos.py#L115-L140)
- [config.py:12-21](file://backend/core/config.py#L12-L21)

### 调试工具和技巧

#### 日志记录策略

```mermaid
sequenceDiagram
participant Client as 客户端
participant API as API层
participant Log as 日志系统
participant DB as 数据库
Client->>API : 发送请求
API->>Log : 记录请求信息
API->>DB : 执行数据库操作
DB-->>API : 返回结果
API->>Log : 记录响应信息
API-->>Client : 返回响应
Note over Log : 包含时间戳、请求ID、状态码
```

#### 性能监控指标

- **响应时间**：平均响应时间、P95/P99延迟
- **吞吐量**：每秒请求数、并发连接数
- **错误率**：4xx/5xx错误分布
- **数据库性能**：查询执行时间、连接池利用率

## 结论

进度跟踪API提供了完整、可靠的任务进度管理功能。通过清晰的API设计、严格的数据验证和完善的错误处理机制，确保了系统的稳定性和用户体验。

关键特性包括：
- **数据一致性**：通过外键约束和级联删除保证数据完整性
- **时间戳管理**：多层次的时间戳策略确保数据准确性
- **内容验证**：严格的输入验证防止数据污染
- **错误处理**：完善的错误分类和用户友好的错误信息

建议在生产环境中：
1. 配置适当的监控和告警机制
2. 实施定期的数据库维护和备份策略
3. 优化网络配置和数据库性能
4. 建立完善的日志分析和审计体系

## 附录

### API使用示例

#### 添加进度日志示例

```bash
# 成功示例
curl -X POST "http://localhost:8000/api/v1/todos/1/progress" \
  -H "Content-Type: application/json" \
  -d '{"content": "完成需求分析和原型设计"}'

# 响应
{
  "id": 1,
  "todo_id": 1,
  "content": "完成需求分析和原型设计",
  "created_at": "2024-01-15T10:30:00Z"
}
```

#### 更新进度日志示例

```bash
# 成功示例
curl -X PUT "http://localhost:8000/api/v1/todos/1/progress/1" \
  -H "Content-Type: application/json" \
  -d '{"content": "完成需求分析和原型设计，等待客户确认"}'

# 响应
{
  "id": 1,
  "todo_id": 1,
  "content": "完成需求分析和原型设计，等待客户确认",
  "created_at": "2024-01-15T10:30:00Z"
}
```

### 最佳实践建议

#### 数据管理最佳实践

1. **内容组织**：建议按照时间顺序记录进度，便于后续分析
2. **关键词标记**：在重要节点添加关键词标记，便于搜索和筛选
3. **定期清理**：定期归档历史进度，保持数据库性能
4. **备份策略**：实施定期备份，防止数据丢失

#### 性能优化建议

1. **索引优化**：在常用查询字段上建立适当索引
2. **查询优化**：避免N+1查询问题，使用预加载策略
3. **缓存策略**：对热点数据实施缓存，减少数据库压力
4. **连接池配置**：根据并发需求调整连接池大小

#### 安全考虑

1. **输入验证**：严格验证所有用户输入，防止SQL注入
2. **权限控制**：实施细粒度的访问控制
3. **数据加密**：敏感数据在传输和存储过程中进行加密
4. **审计日志**：记录所有重要的数据变更操作