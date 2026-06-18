# API接口文档

<cite>
**本文档引用的文件**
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

本项目是一个基于FastAPI的待办事项管理系统，提供了完整的RESTful API接口，支持任务管理、进度跟踪、AI周报生成功能以及附件管理功能。系统采用异步架构设计，使用MySQL作为数据库存储，支持前后端分离开发。最新版本增加了对附件上传、下载、预览和删除的完整支持。

## 项目结构

```mermaid
graph TB
subgraph "后端架构"
A[main.py<br/>应用入口] --> B[backend/core/app.py<br/>应用工厂]
B --> C[backend/api/v1/endpoints/todos.py<br/>API路由]
C --> D[backend/crud/todo.py<br/>数据访问层]
D --> E[backend/models/todo.py<br/>ORM模型]
D --> F[backend/schemas/todo.py<br/>数据模型]
B --> G[backend/core/database.py<br/>数据库连接]
B --> H[backend/core/config.py<br/>配置管理]
end
subgraph "前端架构"
I[frontend/src/api/http.ts<br/>HTTP客户端] --> J[frontend/src/api/todo.ts<br/>API封装]
J --> K[frontend/src/types/todo.ts<br/>类型定义]
L[frontend/src/components/TaskList.vue<br/>任务列表组件]
L --> M[附件上传与预览功能]
end
N[浏览器] --> I
```

**图表来源**
- [main.py:1-18](file://main.py#L1-L18)
- [backend/core/app.py:13-78](file://backend/core/app.py#L13-L78)
- [backend/api/v1/endpoints/todos.py:1-311](file://backend/api/v1/endpoints/todos.py#L1-L311)

**章节来源**
- [main.py:1-18](file://main.py#L1-L18)
- [backend/core/app.py:13-78](file://backend/core/app.py#L13-L78)

## 核心组件

### 应用工厂模块
应用工厂负责创建和配置FastAPI应用实例，集成了路由注册、中间件配置和异常处理机制。

### API路由模块
实现了完整的待办事项管理API，包括基础CRUD操作、批量排序更新、进度日志管理以及**新增的附件管理功能**。附件管理功能支持上传、删除、下载和内联预览多种操作。

### 数据访问层
封装了所有数据库操作逻辑，提供异步CRUD功能，避免HTTP耦合。**新增了附件相关的CRUD操作**，包括文件保存、删除和查询。

### 数据模型层
定义了Pydantic数据模型和SQLAlchemy ORM模型，确保数据验证和数据库映射。**新增了ProgressLogAttachment模型**，支持多附件关联。

**章节来源**
- [backend/core/app.py:13-78](file://backend/core/app.py#L13-L78)
- [backend/api/v1/endpoints/todos.py:1-311](file://backend/api/v1/endpoints/todos.py#L1-L311)
- [backend/crud/todo.py:1-399](file://backend/crud/todo.py#L1-L399)

## 架构概览

```mermaid
sequenceDiagram
participant Client as 客户端
participant API as FastAPI应用
participant Router as API路由器
participant CRUD as CRUD层
participant DB as 数据库
participant FS as 文件系统
Client->>API : HTTP请求
API->>Router : 路由分发
Router->>CRUD : 数据操作
alt 附件操作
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
- [backend/core/app.py:36-38](file://backend/core/app.py#L36-L38)
- [backend/api/v1/endpoints/todos.py:27-29](file://backend/api/v1/endpoints/todos.py#L27-L29)
- [backend/crud/todo.py:23-37](file://backend/crud/todo.py#L23-L37)

## 详细接口规范

### 基础信息

- **基础URL**: `/api/v1/todos`
- **版本控制**: v1
- **内容类型**: `application/json`
- **字符编码**: UTF-8

### 获取所有待办事项

**HTTP方法**: `GET`
**URL模式**: `/api/v1/todos`
**认证**: 无需认证
**描述**: 返回所有待办事项列表，包含进度日志和附件信息，按优先级和创建时间排序

**响应数据结构**:
- `id`: 整数，任务ID
- `text`: 字符串，任务内容
- `completed`: 布尔值，是否完成
- `week_day`: 整数或null，分配的星期（1-7）
- `completed_at`: 时间戳或null，完成时间
- `hidden`: 布尔值，是否隐藏
- `status`: 字符串，任务状态（pending/active）
- `started_at`: 时间戳或null，开始执行时间
- `priority`: 整数，优先级
- `progress_logs`: 数组，进度日志列表，**包含附件信息**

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
    "progress_logs": [
      {
        "id": 1,
        "todo_id": 1,
        "content": "已完成需求调研",
        "created_at": "2024-01-15T11:00:00Z",
        "updated_at": null,
        "attachments": [
          {
            "id": 1,
            "log_id": 1,
            "file_name": "requirements.pdf",
            "file_type": "pdf",
            "created_at": "2024-01-15T11:00:00Z"
          }
        ]
      }
    ]
  }
]
```

**章节来源**
- [backend/api/v1/endpoints/todos.py:32-41](file://backend/api/v1/endpoints/todos.py#L32-L41)
- [backend/crud/todo.py:83-97](file://backend/crud/todo.py#L83-L97)

### 创建待办事项

**HTTP方法**: `POST`
**URL模式**: `/api/v1/todos`
**认证**: 无需认证
**描述**: 创建新的待办事项，初始状态为pending

**请求体参数**:
- `text` (必需): 字符串，长度1-500字符，任务内容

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
  "progress_logs": []
}
```

**错误响应**:
- 400: 参数验证失败
- 500: 服务器内部错误

**章节来源**
- [backend/api/v1/endpoints/todos.py:44-53](file://backend/api/v1/endpoints/todos.py#L44-L53)
- [backend/crud/todo.py:100-114](file://backend/crud/todo.py#L100-L114)

### 更新待办事项

**HTTP方法**: `PUT`
**URL模式**: `/api/v1/todos/{todo_id}`
**路径参数**: `todo_id` (整数)
**认证**: 无需认证
**描述**: 按字段部分更新待办事项，未传字段保持不变

**请求体参数**:
- `text`: 字符串，长度1-500字符，任务内容
- `completed`: 布尔值，是否完成
- `week_day`: 整数，1-7之间的星期数
- `hidden`: 布尔值，是否隐藏
- `status`: 字符串，状态值（pending/active）
- `priority`: 整数，优先级（≥1）

**成功响应示例**:
```json
{
  "id": 1,
  "text": "完成项目需求分析",
  "completed": true,
  "week_day": 1,
  "completed_at": "2024-01-15T14:30:00Z",
  "hidden": false,
  "status": "active",
  "started_at": "2024-01-15T10:30:00Z",
  "priority": 2,
  "progress_logs": [
    {
      "id": 1,
      "todo_id": 1,
      "content": "已完成需求调研",
      "created_at": "2024-01-15T11:00:00Z",
      "updated_at": null,
      "attachments": []
    }
  ]
}
```

**错误响应**:
- 404: 任务不存在
- 400: 参数验证失败
- 500: 服务器内部错误

**章节来源**
- [backend/api/v1/endpoints/todos.py:56-71](file://backend/api/v1/endpoints/todos.py#L56-L71)
- [backend/crud/todo.py:117-160](file://backend/crud/todo.py#L117-L160)

### 删除待办事项

**HTTP方法**: `DELETE`
**URL模式**: `/api/v1/todos/{todo_id}`
**路径参数**: `todo_id` (整数)
**认证**: 无需认证
**描述**: 删除指定待办事项及其所有进度日志和附件

**成功响应**: 204 No Content

**错误响应**:
- 404: 任务不存在
- 500: 服务器内部错误

**章节来源**
- [backend/api/v1/endpoints/todos.py:74-88](file://backend/api/v1/endpoints/todos.py#L74-L88)
- [backend/crud/todo.py:163-179](file://backend/crud/todo.py#L163-L179)

### 批量更新排序优先级

**HTTP方法**: `POST`
**URL模式**: `/api/v1/todos/reorder`
**认证**: 无需认证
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

**错误响应**:
- 400: 参数验证失败
- 500: 服务器内部错误

**章节来源**
- [backend/api/v1/endpoints/todos.py:91-100](file://backend/api/v1/endpoints/todos.py#L91-L100)
- [backend/crud/todo.py:182-201](file://backend/crud/todo.py#L182-L201)

### 添加任务进度日志

**HTTP方法**: `POST`
**URL模式**: `/api/v1/todos/{todo_id}/progress`
**路径参数**: `todo_id` (整数)
**认证**: 无需认证
**描述**: 为指定待办事项新增一条进度日志，**可同时上传多个附件**

**请求体参数**:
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
  "attachments": [
    {
      "id": 1,
      "log_id": 3,
      "file_name": "code.zip",
      "file_type": "zip",
      "created_at": "2024-01-15T15:00:00Z"
    }
  ]
}
```

**错误响应**:
- 404: 任务不存在
- 400: 参数验证失败（文件类型不支持或文件过大）
- 500: 服务器内部错误

**章节来源**
- [backend/api/v1/endpoints/todos.py:107-138](file://backend/api/v1/endpoints/todos.py#L107-L138)
- [backend/crud/todo.py:206-250](file://backend/crud/todo.py#L206-L250)

### 更新任务进度日志

**HTTP方法**: `PUT`
**URL模式**: `/api/v1/todos/{todo_id}/progress/{log_id}`
**路径参数**:
- `todo_id` (整数): 待办事项ID
- `log_id` (整数): 进度日志ID
**认证**: 无需认证
**描述**: 修改指定进度日志的内容，**可同时追加新附件**

**请求体参数**:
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
  "attachments": [
    {
      "id": 1,
      "log_id": 3,
      "file_name": "code.zip",
      "file_type": "zip",
      "created_at": "2024-01-15T15:00:00Z"
    }
  ]
}
```

**错误响应**:
- 404: 进度日志不存在
- 400: 参数验证失败（文件类型不支持或文件过大）
- 500: 服务器内部错误

**章节来源**
- [backend/api/v1/endpoints/todos.py:141-160](file://backend/api/v1/endpoints/todos.py#L141-L160)
- [backend/crud/todo.py:253-297](file://backend/crud/todo.py#L253-L297)

### 删除单个附件

**HTTP方法**: `DELETE`
**URL模式**: `/api/v1/todos/{todo_id}/progress/{log_id}/attachments/{attachment_id}`
**路径参数**:
- `todo_id` (整数): 待办事项ID
- `log_id` (整数): 进度日志ID
- `attachment_id` (整数): 附件ID
**认证**: 无需认证
**描述**: 删除指定附件记录及对应本地文件

**成功响应示例**:
```json
{
  "success": true,
  "message": "附件已删除"
}
```

**错误响应**:
- 404: 附件不存在
- 500: 服务器内部错误

**章节来源**
- [backend/api/v1/endpoints/todos.py:175-192](file://backend/api/v1/endpoints/todos.py#L175-L192)
- [backend/crud/todo.py:300-321](file://backend/crud/todo.py#L300-L321)

### 下载/预览附件

**HTTP方法**: `GET`
**URL模式**: `/api/v1/todos/{todo_id}/progress/{log_id}/attachments/{attachment_id}`
**路径参数**:
- `todo_id` (整数): 待办事项ID
- `log_id` (整数): 进度日志ID
- `attachment_id` (整数): 附件ID
**查询参数**:
- `inline` (可选): 布尔值，默认false，true时尝试浏览器内联预览
**认证**: 无需认证
**描述**: 下载或内联预览指定附件

**成功响应**: 文件流，支持内联预览和下载两种模式

**错误响应**:
- 404: 附件不存在或文件已丢失
- 500: 服务器内部错误

**章节来源**
- [backend/api/v1/endpoints/todos.py:195-231](file://backend/api/v1/endpoints/todos.py#L195-L231)
- [backend/crud/todo.py:324-339](file://backend/crud/todo.py#L324-L339)

### 获取本周工作报告

**HTTP方法**: `GET`
**URL模式**: `/api/v1/weekly-report`
**认证**: 无需认证
**描述**: 返回本周进行中和已完成的任务数据，用于展示和生成周报

**响应数据结构**:
- `week_start`: 字符串，周开始日期
- `week_end`: 字符串，周结束日期
- `active`: 数组，进行中任务列表，**包含附件信息**
- `completed`: 数组，本周已完成任务列表，**包含附件信息**

**成功响应示例**:
```json
{
  "week_start": "2024-01-15",
  "week_end": "2024-01-21",
  "active": [
    {
      "id": 1,
      "text": "完成项目需求分析",
      "week_day": 1,
      "week_day_label": "周一",
      "started_at": "2024-01-15T10:30:00Z",
      "completed_at": null,
      "progress_logs": [
        {
          "id": 1,
          "todo_id": 1,
          "content": "已完成需求调研",
          "created_at": "2024-01-15T11:00:00Z",
          "updated_at": null,
          "attachments": []
        }
      ]
    }
  ],
  "completed": []
}
```

**错误响应**:
- 500: 服务器内部错误

**章节来源**
- [backend/api/v1/endpoints/todos.py:245-248](file://backend/api/v1/endpoints/todos.py#L245-L248)
- [backend/crud/todo.py:341-398](file://backend/crud/todo.py#L341-L398)

### AI生成周工作总结

**HTTP方法**: `POST`
**URL模式**: `/api/v1/weekly-summary`
**认证**: 无需认证
**描述**: 调用DeepSeek API，基于周报数据生成专业的工作总结

**请求体参数**:
- `report_text` (必需): 字符串，周报文本内容
- `custom_prompt` (可选): 字符串，自定义AI提示词

**成功响应示例**:
```json
{
  "summary": "本周完成了项目需求分析和原型设计，下周计划开始核心代码开发..."
}
```

**错误响应**:
- 401: API密钥未配置
- 502: AI服务调用失败
- 503: 服务不可用

**章节来源**
- [backend/api/v1/endpoints/todos.py:257-310](file://backend/api/v1/endpoints/todos.py#L257-L310)

## 数据模型

### Todo模型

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
datetime created_at
}
PROGRESS_LOG {
bigint id PK
bigint todo_id FK
text content
datetime created_at
datetime updated_at
}
PROGRESS_LOG_ATTACHMENT {
int id PK
int log_id FK
varchar file_name
varchar file_path
varchar file_type
datetime created_at
}
TODO ||--o{ PROGRESS_LOG : "包含"
PROGRESS_LOG ||--o{ PROGRESS_LOG_ATTACHMENT : "包含"
```

**图表来源**
- [backend/models/todo.py:11-81](file://backend/models/todo.py#L11-L81)

### Pydantic数据模型

系统使用Pydantic定义了完整的数据验证模型，确保请求和响应数据的完整性。**新增了AttachmentResponse模型**，用于附件信息的序列化。

**章节来源**
- [backend/models/todo.py:11-81](file://backend/models/todo.py#L11-L81)
- [backend/schemas/todo.py:1-130](file://backend/schemas/todo.py#L1-L130)

## 认证与授权

### 当前状态
- **认证机制**: 无认证（Basic Auth未启用）
- **授权机制**: 无权限控制
- **访问控制**: 允许匿名访问所有API端点

### 安全建议
1. **启用基本认证**: 在生产环境中建议添加Basic Auth
2. **添加JWT令牌**: 实现用户身份验证和授权
3. **API密钥管理**: 为不同客户端提供API密钥
4. **速率限制**: 实现请求频率限制防止滥用
5. **文件安全**: 对上传文件进行病毒扫描和访问控制

**章节来源**
- [backend/core/app.py:28-34](file://backend/core/app.py#L28-L34)

## 错误处理

### HTTP状态码

| 状态码 | 描述 | 使用场景 |
|--------|------|----------|
| 200 | OK | GET请求成功 |
| 201 | Created | POST请求成功创建资源 |
| 204 | No Content | DELETE请求成功删除资源 |
| 400 | Bad Request | 请求参数验证失败 |
| 404 | Not Found | 资源不存在 |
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
- [backend/core/app.py:40-51](file://backend/core/app.py#L40-L51)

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

### 前端优化
- **HTTP客户端**: 使用Axios统一处理请求和响应
- **错误处理**: 响应拦截器统一处理错误
- **类型安全**: TypeScript提供编译时类型检查
- **文件预览**: 支持PDF、图片等文件的内联预览

**章节来源**
- [backend/core/database.py:10-26](file://backend/core/database.py#L10-L26)
- [backend/crud/todo.py:182-201](file://backend/crud/todo.py#L182-L201)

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
```

#### 基础CRUD操作
```typescript
// 获取所有待办事项
export async function fetchTodos(): Promise<Todo[]> {
  const { data } = await http.get<Todo[]>('/todos')
  return data
}

// 创建待办事项
export async function createTodo(payload: TodoCreate): Promise<Todo> {
  const { data } = await http.post<Todo>('/todos', payload)
  return data
}

// 更新待办事项
export async function updateTodo(id: number, payload: TodoUpdate): Promise<Todo> {
  const { data } = await http.put<Todo>(`/todos/${id}`, payload)
  return data
}

// 删除待办事项
export async function deleteTodo(id: number): Promise<void> {
  await http.delete(`/todos/${id}`)
}
```

#### 批量操作
```typescript
// 批量更新排序
export async function reorderTodos(items: ReorderItem[]): Promise<void> {
  await http.post('/todos/reorder', items)
}

// 添加进度日志（支持附件上传）
export async function addProgressWithAttachments(todoId: number, content: string, files: File[]): Promise<ProgressLog> {
  const formData = new FormData();
  formData.append('content', content);
  files.forEach(file => {
    formData.append('files', file);
  });
  const { data } = await http.post<ProgressLog>(`/todos/${todoId}/progress`, formData, {
    headers: {
      'Content-Type': 'multipart/form-data'
    }
  });
  return data
}

// 下载附件
export async function downloadAttachment(todoId: number, logId: number, attachmentId: number, inline: boolean = false): Promise<void> {
  const url = `/todos/${todoId}/progress/${logId}/attachments/${attachmentId}?inline=${inline}`;
  window.open(url, '_blank');
}
```

#### 附件管理最佳实践
```typescript
// 附件上传组件
class AttachmentUploader {
  private files: File[] = [];
  
  // 添加文件
  addFile(file: File): void {
    const allowedTypes = ['pdf', 'doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx', 'png', 'jpg', 'jpeg', 'gif', 'webp', 'txt', 'csv'];
    const fileExt = file.name.split('.').pop()?.toLowerCase();
    
    if (!allowedTypes.includes(fileExt!)) {
      throw new Error('不支持的文件类型');
    }
    
    if (file.size > 50 * 1024 * 1024) { // 50MB限制
      throw new Error('文件大小超过限制');
    }
    
    this.files.push(file);
  }
  
  // 清除文件
  clearFiles(): void {
    this.files = [];
  }
  
  // 获取文件列表
  getFiles(): File[] {
    return this.files;
  }
}

// 附件预览功能
function previewAttachment(todoId: number, logId: number, attachmentId: number, fileName: string): void {
  const fileExt = fileName.split('.').pop()?.toLowerCase();
  const inlineTypes = ['pdf', 'png', 'jpg', 'jpeg', 'gif', 'webp'];
  
  if (inlineTypes.includes(fileExt!)) {
    const url = `/todos/${todoId}/progress/${logId}/attachments/${attachmentId}?inline=true`;
    window.open(url, '_blank');
  } else {
    downloadAttachment(todoId, logId, attachmentId, false);
  }
}
```

### 最佳实践

1. **错误处理**: 始终检查API响应状态，处理错误情况
2. **数据验证**: 在客户端也进行基本的数据验证
3. **缓存策略**: 实现适当的本地缓存机制
4. **重试机制**: 对网络请求实现指数退避重试
5. **超时设置**: 合理设置请求超时时间
6. **文件安全**: 在客户端验证文件类型和大小
7. **内存管理**: 大文件上传时注意内存使用
8. **用户体验**: 提供上传进度反馈和取消功能

**章节来源**
- [frontend/src/api/http.ts:1-24](file://frontend/src/api/http.ts#L1-L24)
- [frontend/src/api/todo.ts:1-66](file://frontend/src/api/todo.ts#L1-L66)
- [frontend/src/types/todo.ts:1-66](file://frontend/src/types/todo.ts#L1-L66)
- [frontend/src/components/TaskList.vue:464-481](file://frontend/src/components/TaskList.vue#L464-L481)

## 故障排除

### 常见问题

#### 数据库连接问题
- **症状**: 500错误，数据库连接失败
- **解决方案**: 检查数据库配置和连接字符串

#### API密钥配置问题
- **症状**: 401错误，AI功能不可用
- **解决方案**: 配置DeepSeek API密钥和URL

#### CORS跨域问题
- **症状**: 浏览器控制台显示CORS错误
- **解决方案**: 检查CORS配置和允许的源

#### 附件上传问题
- **症状**: 400错误，文件类型不支持或文件过大
- **解决方案**: 检查文件类型白名单和大小限制

#### 文件下载问题
- **症状**: 404错误，附件文件已丢失
- **解决方案**: 检查文件存储目录和文件路径

### 调试技巧

1. **查看网络请求**: 使用浏览器开发者工具监控API请求
2. **启用调试模式**: 设置`debug=True`获取详细错误信息
3. **检查日志**: 查看服务器日志获取错误堆栈
4. **单元测试**: 编写测试用例验证API行为
5. **文件权限**: 确保上传目录具有正确的读写权限

**章节来源**
- [backend/core/config.py:6-47](file://backend/core/config.py#L6-L47)
- [backend/core/app.py:28-34](file://backend/core/app.py#L28-L34)

## 结论

本API文档详细介绍了待办事项管理系统的完整接口规范，包括基础CRUD操作、批量排序更新、进度日志管理、**新增的附件管理功能**以及AI周报生成功能。系统采用现代化的异步架构设计，提供了良好的扩展性和维护性。

### 主要特性
- **完整的RESTful设计**: 符合HTTP标准和REST原则
- **异步架构**: 支持高并发和高性能
- **数据验证**: 使用Pydantic确保数据完整性
- **错误处理**: 统一的错误响应格式
- **类型安全**: 前后端都提供类型定义
- **附件管理**: 支持多文件上传、下载、预览和删除
- **文件安全**: 类型白名单和大小限制

### 附件管理功能亮点
- **多文件上传**: 支持一次提交多个附件
- **类型限制**: 严格的安全文件类型白名单
- **大小限制**: 防止大文件占用存储空间
- **内联预览**: PDF、图片等文件支持浏览器内联显示
- **自动清理**: 删除进度日志时自动清理关联附件
- **中文支持**: 文件名RFC 5987编码支持中文显示

### 建议改进
1. **增强安全性**: 添加认证和授权机制
2. **性能优化**: 实现缓存和连接池优化
3. **监控告警**: 添加API监控和性能指标
4. **文档完善**: 自动生成OpenAPI文档
5. **文件扫描**: 添加病毒扫描和恶意文件检测
6. **CDN集成**: 支持云存储和CDN加速