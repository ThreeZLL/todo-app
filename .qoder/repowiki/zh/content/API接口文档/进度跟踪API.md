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
- [AttachmentPreview.vue](file://frontend/src/components/AttachmentPreview.vue)
- [migrate_attachments.py](file://migrate_attachments.py)
</cite>

## 更新摘要
**变更内容**
- 新增附件拖拽排序API端点，支持同进度日志内附件的排序管理
- 新增Excel图片提取API端点，支持从xlsx文件中提取内嵌图片
- 新增Word文档HTML预览API端点，支持.doc文件的在线预览
- 更新附件管理章节以包含新的API实现和Excel/Word预览功能
- 扩展附件模型以支持排序功能
- 增强前端组件以支持新的预览功能

## 目录
1. [简介](#简介)
2. [项目结构](#项目结构)
3. [核心组件](#核心组件)
4. [架构概览](#架构概览)
5. [详细组件分析](#详细组件分析)
6. [附件管理功能](#附件管理功能)
7. [Excel在线预览](#excel在线预览)
8. [Word文档预览](#word文档预览)
9. [附件拖拽排序](#附件拖拽排序)
10. [依赖关系分析](#依赖关系分析)
11. [性能考虑](#性能考虑)
12. [故障排除指南](#故障排除指南)
13. [结论](#结论)
14. [附录](#附录)

## 简介

本文件为进度跟踪功能的完整API文档，专注于以下核心接口：

- **POST /api/v1/todos/{todo_id}/progress**：为指定待办事项添加进度日志，支持多附件上传
- **PUT /api/v1/todos/{todo_id}/progress/{log_id}**：更新指定进度日志内容，支持追加新附件
- **DELETE /api/v1/todos/{todo_id}/progress/{log_id}/attachments/{attachment_id}**：软删除指定附件
- **GET /api/v1/todos/{todo_id}/progress/{log_id}/attachments/{attachment_id}**：下载或预览附件
- **GET /api/v1/todos/{todo_id}/progress/{log_id}/attachments/{attachment_id}/doc-html**：Word文档转换为HTML预览
- **POST /api/v1/todos/{todo_id}/progress/{log_id}/attachments/reorder**：附件拖拽排序
- **GET /api/v1/todos/{todo_id}/progress/{log_id}/attachments/{attachment_id}/excel-images**：Excel内嵌图片提取

该功能允许用户对任务执行过程进行实时记录和追踪，支持多层级的时间戳管理、内容格式验证、附件管理和数据一致性保证。文档将详细说明进度日志的数据结构、时间戳管理策略、附件上传机制、内容格式要求，并提供完整的增删改查操作示例和最佳实践指导。

## 项目结构

该项目采用前后端分离的架构设计，后端使用FastAPI框架，前端使用Vue.js技术栈。进度跟踪功能位于后端API层，通过ORM模型与数据库进行交互，支持附件的上传、存储和在线预览。

```mermaid
graph TB
subgraph "前端层"
FE_API[前端API封装<br/>todo.ts]
FE_TYPES[类型定义<br/>todo.ts]
FE_COMPONENTS[Vue组件<br/>AttachmentPreview.vue]
FE_TASKLIST[任务列表组件<br/>TaskList.vue]
end
subgraph "后端层"
API_ROUTER[API路由<br/>todos.py]
CRUD_LAYER[CRUD层<br/>todo.py]
MODELS[ORM模型<br/>todo.py]
SCHEMAS[数据模式<br/>todo.py]
ATTACHMENT_MODEL[附件模型<br/>ProgressLogAttachment]
ENDPOINT_DOC_HTML[Word预览端点<br/>doc-html]
ENDPOINT_EXCEL_IMAGES[Excel图片端点<br/>excel-images]
ENDPOINT_REORDER[排序端点<br/>attachments/reorder]
end
subgraph "基础设施"
DATABASE[数据库<br/>MySQL]
UPLOAD_DIR[上传目录<br/>uploads/]
CONFIG[配置管理<br/>config.py]
DB_ENGINE[数据库引擎<br/>database.py]
end
FE_API --> API_ROUTER
FE_TYPES --> FE_API
FE_COMPONENTS --> FE_API
API_ROUTER --> CRUD_LAYER
CRUD_LAYER --> MODELS
MODELS --> ATTACHMENT_MODEL
ATTACHMENT_MODEL --> DATABASE
CRUD_LAYER --> SCHEMAS
API_ROUTER --> CONFIG
CRUD_LAYER --> DB_ENGINE
API_ROUTER --> ENDPOINT_DOC_HTML
API_ROUTER --> ENDPOINT_EXCEL_IMAGES
API_ROUTER --> ENDPOINT_REORDER
```

**图表来源**
- [todos.py:1-740](file://backend/api/v1/endpoints/todos.py#L1-L740)
- [todo.py:1-85](file://backend/crud/todo.py#L1-L85)
- [todo.py:1-85](file://backend/models/todo.py#L1-L85)

**章节来源**
- [todos.py:1-740](file://backend/api/v1/endpoints/todos.py#L1-L740)
- [todo.py:1-85](file://backend/models/todo.py#L1-L85)
- [todo.py:1-137](file://backend/schemas/todo.py#L1-L137)

## 核心组件

### 进度日志数据模型

进度跟踪功能基于以下核心数据结构，现已支持附件管理：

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
+datetime updated_at
+Todo todo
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
+ProgressLog progress_log
}
Todo "1" --> "0..*" ProgressLog : "has many"
ProgressLog "1" --> "0..*" ProgressLogAttachment : "has many"
ProgressLogAttachment --> ProgressLog : "belongs to"
```

**图表来源**
- [todo.py:11-85](file://backend/models/todo.py#L11-L85)

### API端点定义

系统提供了七个主要的进度跟踪API端点，新增了附件管理功能：

| 方法 | 路径 | 描述 | 状态码 |
|------|------|------|--------|
| POST | `/api/v1/todos/{todo_id}/progress` | 为指定待办事项添加进度日志，支持多附件上传 | 201, 400, 404 |
| PUT | `/api/v1/todos/{todo_id}/progress/{log_id}` | 更新指定进度日志内容，支持追加新附件 | 200, 400, 404 |
| DELETE | `/api/v1/todos/{todo_id}/progress/{log_id}/attachments/{attachment_id}` | 软删除指定附件 | 200, 404 |
| GET | `/api/v1/todos/{todo_id}/progress/{log_id}/attachments/{attachment_id}` | 下载或内联预览附件 | 200, 404 |
| GET | `/api/v1/todos/{todo_id}/progress/{log_id}/attachments/{attachment_id}/doc-html` | Word文档转换为HTML预览 | 200, 400, 404 |
| POST | `/api/v1/todos/{todo_id}/progress/{log_id}/attachments/reorder` | 附件拖拽排序 | 200, 400, 404 |
| GET | `/api/v1/todos/{todo_id}/progress/{log_id}/attachments/{attachment_id}/excel-images` | Excel内嵌图片提取 | 200, 404 |

**章节来源**
- [todos.py:137-661](file://backend/api/v1/endpoints/todos.py#L137-L661)
- [todo.py:89-93](file://backend/schemas/todo.py#L89-L93)

## 架构概览

进度跟踪功能采用分层架构设计，确保关注点分离和代码可维护性，现已集成了附件管理功能：

```mermaid
sequenceDiagram
participant Client as 客户端
participant API as API路由器
participant CRUD as CRUD层
participant ORM as ORM模型
participant Storage as 文件存储
participant DB as MySQL数据库
Client->>API : POST /api/v1/todos/{todo_id}/progress (multipart/form-data)
API->>API : 解析FormData和文件
API->>CRUD : add_progress_log(todo_id, data, files)
CRUD->>ORM : 查询Todo是否存在
ORM->>DB : SELECT todos WHERE id=todo_id
DB-->>ORM : 返回查询结果
ORM-->>CRUD : Todo存在
CRUD->>Storage : 保存附件文件
Storage-->>CRUD : 返回存储路径
CRUD->>ORM : 创建ProgressLog记录
ORM->>DB : INSERT INTO progress_logs
DB-->>ORM : 返回新记录
CRUD->>ORM : 为每个文件创建ProgressLogAttachment
ORM->>DB : INSERT INTO progress_log_attachments
DB-->>ORM : 返回附件记录
ORM-->>CRUD : ProgressLog实例含附件
CRUD-->>API : ProgressLogResponse
API-->>Client : 201 Created + 进度日志数据含附件
Note over Client,DB : 附件上传和进度日志创建流程
```

**图表来源**
- [todos.py:145-168](file://backend/api/v1/endpoints/todos.py#L145-L168)
- [todo.py:209-263](file://backend/crud/todo.py#L209-L263)

**章节来源**
- [todos.py:137-661](file://backend/api/v1/endpoints/todos.py#L137-L661)
- [todo.py:1-457](file://backend/crud/todo.py#L1-L457)

## 详细组件分析

### 进度日志数据结构详解

#### 基础字段定义

| 字段名 | 类型 | 必填 | 长度限制 | 描述 | 默认值 |
|--------|------|------|----------|------|--------|
| id | integer | 否 | - | 进度日志唯一标识符 | 自动递增 |
| todo_id | integer | 是 | - | 关联的待办事项ID | - |
| content | string | 是 | 1-10000字符 | 进度内容描述 | - |
| created_at | datetime | 否 | - | 记录创建时间 | 数据库默认值 |
| updated_at | datetime | 否 | - | 记录最后更新时间 | - |

#### 附件字段定义

| 字段名 | 类型 | 必填 | 长度限制 | 描述 | 默认值 |
|--------|------|------|----------|------|--------|
| id | integer | 否 | - | 附件唯一标识符 | 自动递增 |
| log_id | integer | 是 | - | 关联的进度日志ID | - |
| file_name | string | 是 | 1-255字符 | 原始文件名 | - |
| file_path | string | 是 | 1-500字符 | 存储路径 | - |
| file_type | string | 是 | 1-20字符 | 文件扩展名 | - |
| is_deleted | boolean | 否 | - | 是否已删除（软删除） | False |
| sort_order | integer | 否 | - | 排序序号（同日志内从小到大） | 0 |
| created_at | datetime | 否 | - | 上传时间 | 数据库默认值 |

#### 请求和响应模式

```mermaid
erDiagram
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
boolean is_deleted
int sort_order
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
PROGRESS_LOG ||--o{ PROGRESS_LOG_ATTACHMENT : "has many"
```

**图表来源**
- [todo.py:11-85](file://backend/models/todo.py#L11-L85)
- [todo.py:10-44](file://backend/schemas/todo.py#L10-L44)

**章节来源**
- [todo.py:10-44](file://backend/schemas/todo.py#L10-L44)
- [todo.py:66-85](file://backend/models/todo.py#L66-L85)

### 时间戳管理策略

系统采用多层次的时间戳管理机制：

1. **数据库层面**：使用MySQL的`server_default=func.now()`自动设置创建和更新时间
2. **业务逻辑层面**：任务状态变更时自动更新相关时间戳
3. **API响应层面**：统一返回ISO 8601格式的时间字符串

#### 时间戳同步流程

```mermaid
flowchart TD
Start([操作开始]) --> CheckType{"操作类型"}
CheckType --> |创建进度日志| CreateLog["创建ProgressLog记录"]
CheckType --> |更新进度日志| UpdateLog["更新ProgressLog记录"]
CheckType --> |上传附件| UploadFile["保存附件文件"]
CheckType --> |查询数据| QueryData["查询数据库"]
CreateLog --> SetTimestamp["设置created_at时间戳"]
UpdateLog --> UpdateTimestamp["设置updated_at时间戳"]
UploadFile --> SaveFile["保存文件到存储"]
QueryData --> ReturnData["返回带时间戳的数据"]
SetTimestamp --> CommitTransaction["提交事务"]
UpdateTimestamp --> CommitTransaction
SaveFile --> CommitTransaction
CommitTransaction --> End([操作完成])
ReturnData --> End
```

**图表来源**
- [todo.py:209-263](file://backend/crud/todo.py#L209-L263)
- [todo.py:48-53](file://backend/models/todo.py#L48-L53)

**章节来源**
- [todo.py:209-263](file://backend/crud/todo.py#L209-L263)
- [todo.py:25-27](file://backend/models/todo.py#L25-L27)

### 内容格式要求

#### 输入验证规则

| 字段 | 验证规则 | 错误信息 | 示例 |
|------|----------|----------|------|
| content | 非空且长度1-10000字符 | "进度内容必须在1-10000字符之间" | "完成需求分析和原型设计" |
| todo_id | 存在性验证 | "待办事项不存在" | 123 |
| log_id | 存在性验证 | "进度日志不存在" | 456 |
| file_name | 非空且长度1-255字符 | "文件名必须在1-255字符之间" | "report.pdf" |
| file_type | 支持的扩展名验证 | "不支持的文件类型" | "pdf, docx, xlsx" |
| file_size | 最大50MB限制 | "文件大小超过限制" | 50MB |
| sort_order | 非负整数验证 | "排序序号必须为非负整数" | 0, 1, 2 |

#### 数据清理策略

系统在保存前自动执行以下清理操作：
- 去除首尾空白字符
- 长度截断至最大限制
- 特殊字符转义处理
- 文件类型白名单验证

**章节来源**
- [todo.py:26-29](file://backend/crud/todo.py#L26-L29)
- [todo.py:21-34](file://backend/schemas/todo.py#L21-L34)
- [todo.py:39-68](file://backend/crud/todo.py#L39-L68)

### API端点详细说明

#### 添加进度日志 (POST)

**端点定义**
- **方法**：POST
- **路径**：`/api/v1/todos/{todo_id}/progress`
- **鉴权**：需要API密钥
- **内容类型**：multipart/form-data

**请求体结构**
```json
{
  "content": "任务完成情况描述",
  "files": [File1, File2, File3]
}
```

**响应结构**
```json
{
  "id": 1,
  "todo_id": 123,
  "content": "任务完成情况描述",
  "created_at": "2024-01-15T10:30:00Z",
  "updated_at": null,
  "attachments": [
    {
      "id": 1,
      "log_id": 1,
      "file_name": "report.pdf",
      "file_type": "pdf",
      "sort_order": 1,
      "created_at": "2024-01-15T10:30:00Z"
    }
  ]
}
```

**状态码说明**
- 201：创建成功
- 400：请求参数无效或文件类型不支持
- 404：关联的待办事项不存在
- 500：服务器内部错误

#### 更新进度日志 (PUT)

**端点定义**
- **方法**：PUT
- **路径**：`/api/v1/todos/{todo_id}/progress/{log_id}`
- **鉴权**：需要API密钥
- **内容类型**：multipart/form-data

**请求体结构**
```json
{
  "content": "更新后的任务完成情况描述",
  "files": [NewFile1, NewFile2]
}
```

**响应结构**
```json
{
  "id": 1,
  "todo_id": 123,
  "content": "更新后的任务完成情况描述",
  "created_at": "2024-01-15T10:30:00Z",
  "updated_at": "2024-01-15T11:45:00Z",
  "attachments": [
    {
      "id": 1,
      "log_id": 1,
      "file_name": "report.pdf",
      "file_type": "pdf",
      "sort_order": 1,
      "created_at": "2024-01-15T10:30:00Z"
    },
    {
      "id": 2,
      "log_id": 1,
      "file_name": "analysis.xlsx",
      "file_type": "xlsx",
      "sort_order": 2,
      "created_at": "2024-01-15T11:45:00Z"
    }
  ]
}
```

**状态码说明**
- 200：更新成功
- 400：请求参数无效或文件类型不支持
- 404：进度日志不存在或不属于指定任务
- 500：服务器内部错误

#### 删除附件 (DELETE)

**端点定义**
- **方法**：DELETE
- **路径**：`/api/v1/todos/{todo_id}/progress/{log_id}/attachments/{attachment_id}`
- **鉴权**：需要API密钥

**响应结构**
```json
{
  "success": true,
  "message": "附件已删除"
}
```

**状态码说明**
- 200：删除成功
- 404：附件不存在或不属于指定日志
- 500：服务器内部错误

#### 下载/预览附件 (GET)

**端点定义**
- **方法**：GET
- **路径**：`/api/v1/todos/{todo_id}/progress/{log_id}/attachments/{attachment_id}`
- **鉴权**：需要API密钥

**查询参数**
- `inline`：布尔值，true时尝试浏览器内联预览

**响应类型**
- 文件流（下载）或内联预览（支持的格式）

**支持的预览格式**
- PDF、PNG、JPG、JPEG、GIF、WEBP（图片）
- DOC、DOCX（Word文档）
- XLSX、XLS、CSV（Excel表格）

**状态码说明**
- 200：成功返回文件
- 404：附件不存在或文件已丢失
- 500：服务器内部错误

#### Word文档HTML预览 (GET)

**端点定义**
- **方法**：GET
- **路径**：`/api/v1/todos/{todo_id}/progress/{log_id}/attachments/{attachment_id}/doc-html`
- **鉴权**：需要API密钥

**响应类型**
- HTML内容（用于前端在线预览）

**状态码说明**
- 200：成功返回HTML
- 400：不支持的文件格式
- 404：附件不存在或文件已丢失
- 500：文档转换失败

#### 附件拖拽排序 (POST)

**端点定义**
- **方法**：POST
- **路径**：`/api/v1/todos/{todo_id}/progress/{log_id}/attachments/reorder`
- **鉴权**：需要API密钥

**请求体结构**
```json
[
  {
    "id": 1,
    "sort_order": 2
  },
  {
    "id": 2,
    "sort_order": 1
  }
]
```

**响应结构**
```json
{
  "success": true,
  "message": "附件排序已保存"
}
```

**状态码说明**
- 200：排序更新成功
- 400：请求参数无效
- 404：进度日志不存在或不属于指定任务
- 500：服务器内部错误

#### Excel内嵌图片提取 (GET)

**端点定义**
- **方法**：GET
- **路径**：`/api/v1/todos/{todo_id}/progress/{log_id}/attachments/{attachment_id}/excel-images`
- **鉴权**：需要API密钥

**响应结构**
```json
{
  "sheetImages": {
    "0": [
      {
        "name": "image1.png",
        "dataUrl": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8/5+hHgAHggJ/PchI7wAAAABJRU5ErkJggg==",
        "row": 2,
        "col": 3
      }
    ]
  },
  "unplaced": [
    {
      "name": "image2.png",
      "dataUrl": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8/5+hHgAHggJ/PchI7wAAAABJRU5ErkJggg=="
    }
  ]
}
```

**状态码说明**
- 200：成功返回图片信息
- 404：附件不存在或文件已丢失
- 500：图片提取失败

**章节来源**
- [todos.py:137-661](file://backend/api/v1/endpoints/todos.py#L137-L661)

### 前端集成示例

#### Vue.js组件集成

```typescript
// 前端API封装
export async function addProgressLog(
  todoId: number,
  content: string,
  files?: File[]
): Promise<ProgressLog> {
  const form = new FormData()
  form.append('content', content)
  if (files) files.forEach((f) => form.append('files', f))
  const { data } = await http.post<ProgressLog>(
    `/todos/${todoId}/progress`, 
    form,
    { headers: { 'Content-Type': 'multipart/form-data' }}
  )
  return data
}

export async function updateProgressLog(
  todoId: number,
  logId: number,
  content: string,
  newFiles?: File[]
): Promise<ProgressLog> {
  const form = new FormData()
  form.append('content', content)
  if (newFiles) newFiles.forEach((f) => form.append('files', f))
  const { data } = await http.put<ProgressLog>(
    `/todos/${todoId}/progress/${logId}`, 
    form,
    { headers: { 'Content-Type': 'multipart/form-data' }}
  )
  return data
}

export async function deleteAttachment(
  todoId: number,
  logId: number,
  attachmentId: number
): Promise<void> {
  await http.delete(`/todos/${todoId}/progress/${logId}/attachments/${attachmentId}`)
}

export async function reorderAttachments(
  todoId: number,
  logId: number,
  items: AttachmentReorderItem[]
): Promise<void> {
  await http.post(`/todos/${todoId}/progress/${logId}/attachments/reorder`, items)
}

export function getAttachmentUrl(
  todoId: number,
  logId: number,
  attachmentId: number,
  inline = false
): string {
  const base = (http.defaults.baseURL ?? '').replace(/\/$/, '')
  return `${base}/todos/${todoId}/progress/${logId}/attachments/${attachmentId}${inline ? '?inline=true' : ''}`
}
```

**章节来源**
- [todo.ts:43-90](file://frontend/src/api/todo.ts#L43-L90)
- [todo.ts:3-18](file://frontend/src/types/todo.ts#L3-L18)

## 附件管理功能

### 文件上传机制

系统支持多文件同时上传，采用FormData格式传输，支持以下文件类型：

**支持的文件类型**
- 文档类：PDF、DOC、DOCX、XLS、XLSX、PPT、PPTX、TXT、CSV
- 图片类：PNG、JPG、JPEG、GIF、WEBP
- 其他：ZIP、RAR等压缩文件

**文件大小限制**
- 单个文件最大50MB
- 支持多文件同时上传

**文件存储策略**
- 使用UUID生成唯一的存储文件名
- 保留原始文件扩展名
- 文件存储在`uploads/`目录下

### 软删除机制

附件采用软删除策略，通过`is_deleted`字段标记删除状态：

```mermaid
stateDiagram-v2
[*] --> Active : 正常状态
Active --> Deleted : 软删除
Deleted --> Active : 恢复不支持
Active --> [*] : 真正删除物理文件
```

**软删除特点**
- 数据库中仍保留记录，但标记为已删除
- 前端不再显示已删除的附件
- 物理文件仍然存在于存储目录中
- 支持撤销软删除（当前版本不支持）

**章节来源**
- [todo.py:323-346](file://backend/crud/todo.py#L323-L346)
- [todo.py:78-85](file://backend/models/todo.py#L78-L85)

### 文件类型验证

系统在上传时进行严格的安全检查：

```mermaid
flowchart TD
Start([文件上传开始]) --> CheckExt{"检查文件扩展名"}
CheckExt --> |在白名单中| CheckSize{"检查文件大小"}
CheckExt --> |不在白名单中| RejectExt["拒绝：不支持的文件类型"]
CheckSize --> |超过限制| RejectSize["拒绝：文件过大"]
CheckSize --> |符合要求| SaveFile["保存文件到存储"]
RejectExt --> End([结束])
RejectSize --> End
SaveFile --> GenerateName["生成UUID文件名"]
GenerateName --> StoreRecord["创建数据库记录"]
StoreRecord --> End
```

**支持的文件类型白名单**
- 文档：pdf, doc, docx, xls, xlsx, ppt, pptx, txt, csv
- 图片：png, jpg, jpeg, gif, webp
- 其他：zip, rar, 7z

**章节来源**
- [todo.py:26-29](file://backend/crud/todo.py#L26-L29)
- [todo.py:39-68](file://backend/crud/todo.py#L39-L68)

## Excel在线预览

### 预览功能特性

系统提供完整的Excel文件在线预览功能，支持多种Excel格式：

**支持的Excel格式**
- XLSX（推荐）
- XLS（兼容）
- CSV（纯文本格式）

**预览功能**
- 多工作表切换
- 单元格选择和导航
- 数字格式识别和右对齐
- 内嵌图片提取和显示
- 键盘快捷键支持（方向键、Tab、Enter）

### 技术实现

```mermaid
sequenceDiagram
participant Client as 客户端
participant API as API接口
participant Parser as Excel解析器
participant Preview as 预览组件
Client->>API : GET /attachments/{id}?inline=true
API->>Parser : 解析Excel文件
Parser->>Parser : 提取工作表数据
Parser->>Parser : 提取内嵌图片
Parser-->>API : 返回解析结果
API-->>Client : HTML表格内容
Client->>Preview : 渲染Excel预览
Preview->>Preview : 显示多工作表标签
Preview->>Preview : 支持键盘导航
```

**解析流程**
1. 使用xlsx.js库解析Excel文件
2. 将每个工作表转换为JSON数组
3. 提取内嵌图片并转换为Blob URL
4. 在前端组件中渲染表格界面

**章节来源**
- [AttachmentPreview.vue:184-277](file://frontend/src/components/AttachmentPreview.vue#L184-L277)
- [todos.py:630-661](file://backend/api/v1/endpoints/todos.py#L630-L661)

## Word文档预览

### 预览功能特性

系统提供Word文档的在线预览功能，支持多种Word格式：

**支持的Word格式**
- DOCX（推荐）
- DOC（通过后端转换）

**预览功能**
- Word文档转换为HTML
- 保持文档格式和样式
- 支持大文档分页显示
- 错误处理和降级方案

### 技术实现

```mermaid
flowchart TD
Start([Word文档预览]) --> CheckFormat{"检查文件格式"}
CheckFormat --> |DOCX| LoadMammoth["使用Mammoth.js解析"]
CheckFormat --> |DOC| ConvertCOM["使用Word COM转换"]
LoadMammoth --> ParseSuccess["解析成功"]
ConvertCOM --> ParseSuccess
ParseSuccess --> RenderHTML["渲染HTML内容"]
RenderHTML --> ShowPreview["显示预览界面"]
CheckFormat --> |其他格式| ShowUnsupported["显示不支持提示"]
ShowUnsupported --> DownloadFile["提供下载选项"]
```

**DOCX格式处理**
- 使用mammoth.js库进行HTML转换
- 保持文档结构和样式
- 支持复杂文档格式

**DOC格式处理**
- 使用Windows Word COM组件
- 通过异步线程执行转换
- 返回HTML内容供前端预览

**章节来源**
- [AttachmentPreview.vue:145-182](file://frontend/src/components/AttachmentPreview.vue#L145-L182)
- [todos.py:355-390](file://backend/api/v1/endpoints/todos.py#L355-L390)
- [todos.py:279-353](file://backend/api/v1/endpoints/todos.py#L279-L353)

## 附件拖拽排序

### 排序功能特性

系统提供完整的附件拖拽排序功能，支持在同一进度日志内的附件重新排序：

**排序功能**
- 支持同进度日志内附件的拖拽排序
- 实时更新附件的sort_order字段
- 支持批量排序操作
- 保持排序的一致性和完整性

### 技术实现

```mermaid
sequenceDiagram
participant Client as 客户端
participant API as API接口
participant CRUD as CRUD层
participant DB as MySQL数据库
Client->>API : POST /attachments/reorder
API->>API : 校验进度日志归属
API->>CRUD : reorder_attachments(log_id, items)
CRUD->>DB : 批量更新sort_order字段
DB-->>CRUD : 返回更新结果
CRUD-->>API : 排序更新成功
API-->>Client : 200 OK + 成功消息
```

**排序流程**
1. 校验进度日志是否属于指定任务
2. 批量更新附件的sort_order字段
3. 使用单条CASE WHEN SQL语句提高性能
4. 确保排序的原子性和一致性

**章节来源**
- [todos.py:225-237](file://backend/api/v1/endpoints/todos.py#L225-L237)
- [todo.py:370-396](file://backend/crud/todo.py#L370-L396)

## 依赖关系分析

### 数据库关系映射

进度跟踪功能的数据库设计现已支持附件管理：

```mermaid
graph LR
subgraph "数据库表结构"
Todos[todos表<br/>主键: id<br/>外键: 无]
ProgressLogs[progress_logs表<br/>主键: id<br/>外键: todo_id -> todos.id<br/>约束: ON DELETE CASCADE]
ProgressLogAttachments[progress_log_attachments表<br/>主键: id<br/>外键: log_id -> progress_logs.id<br/>约束: ON DELETE CASCADE<br/>软删除: is_deleted字段<br/>排序: sort_order字段]
end
subgraph "业务逻辑"
TodoModel[Todo ORM模型<br/>关系: progress_logs]
LogModel[ProgressLog ORM模型<br/>关系: attachments]
AttachmentModel[ProgressLogAttachment ORM模型<br/>关系: progress_log]
end
subgraph "数据一致性"
CascadeDelete[级联删除]
SoftDelete[软删除机制]
SortOrder[排序机制]
ForeignKeys[外键约束]
end
Todos --> ProgressLogs
ProgressLogs --> ProgressLogAttachments
TodoModel --> LogModel
LogModel --> AttachmentModel
ProgressLogAttachments -.-> SoftDelete
ProgressLogs -.-> CascadeDelete
ProgressLogAttachments -.-> SortOrder
Todos -.-> ForeignKeys
```

**图表来源**
- [todo.py:44-46](file://backend/models/todo.py#L44-L46)
- [todo.py:66-85](file://backend/models/todo.py#L66-L85)

### 错误处理机制

系统实现了多层次的错误处理策略，现已包含附件处理：

```mermaid
flowchart TD
Request[API请求] --> Validation[参数验证]
Validation --> FileValidation[文件类型验证]
FileValidation --> Valid{验证通过？}
Valid --> |否| ValidationError[返回400错误]
Valid --> |是| BusinessLogic[业务逻辑处理]
BusinessLogic --> Operation[数据库操作]
Operation --> FileOperation[文件存储操作]
FileOperation --> Success{操作成功？}
Success --> |否| DatabaseError[返回500错误]
Success --> |是| Response[返回2xx响应]
ValidationError --> End[结束]
DatabaseError --> End
Response --> End
```

**章节来源**
- [todos.py:145-202](file://backend/api/v1/endpoints/todos.py#L145-L202)
- [app.py:40-51](file://backend/core/app.py#L40-L51)

## 性能考虑

### 数据库优化策略

1. **索引设计**：在`progress_logs.todo_id`和`progress_log_attachments.log_id`上建立索引以加速查询
2. **批量操作**：支持批量更新排序优先级，减少数据库往返次数
3. **连接池管理**：配置适当的连接池大小和超时时间
4. **软删除优化**：通过`is_deleted`字段过滤已删除附件
5. **排序优化**：使用单条CASE WHEN SQL语句批量更新排序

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
- 文件上传采用异步处理避免阻塞

### 文件存储优化

1. **文件命名策略**：使用UUID避免文件名冲突
2. **存储目录结构**：按日期分目录存储
3. **文件清理机制**：定期清理未使用的临时文件
4. **磁盘空间监控**：监控存储空间使用情况

## 故障排除指南

### 常见问题及解决方案

#### 1. 附件上传失败

**问题症状**：返回400错误，提示"不支持的文件类型"或"文件大小超过限制"

**可能原因**：
- 文件类型不在支持列表中
- 文件大小超过50MB限制
- 磁盘空间不足
- 上传目录权限问题

**解决步骤**：
1. 检查文件扩展名是否在支持列表中
2. 验证文件大小是否超过限制
3. 检查上传目录磁盘空间
4. 确认上传目录具有写入权限

#### 2. Excel预览失败

**问题症状**：Excel文件无法正常预览，显示错误信息

**可能原因**：
- Excel文件损坏
- Excel格式不受支持
- 前端解析库加载失败
- 浏览器兼容性问题

**解决步骤**：
1. 尝试使用其他Excel格式（如XLSX）
2. 检查Excel文件是否损坏
3. 确认前端依赖库正常加载
4. 更换浏览器或升级版本

#### 3. Word文档预览失败

**问题症状**：DOC/DOCX文件无法预览

**可能原因**：
- DOC格式需要Windows Word COM组件
- Word COM组件未正确安装
- DOCX格式解析失败
- 前端mammoth.js库加载失败

**解决步骤**：
1. 确认运行环境为Windows系统
2. 检查Word COM组件是否可用
3. 尝试使用DOCX格式
4. 确认前端依赖库正常加载

#### 4. 数据库连接问题

**问题症状**：频繁出现500错误

**可能原因**：
- 数据库连接池耗尽
- 网络连接不稳定
- 配置参数错误
- 附件文件路径配置错误

**解决步骤**：
1. 检查数据库配置
2. 调整连接池参数
3. 实施重连机制
4. 验证上传目录配置

#### 5. 附件排序失败

**问题症状**：排序操作返回404错误

**可能原因**：
- 附件ID不存在
- 附件不属于指定进度日志
- 数据库连接问题

**解决步骤**：
1. 确认附件ID的有效性
2. 验证附件与进度日志的关联关系
3. 检查数据库连接状态
4. 重新加载页面后重试

**章节来源**
- [todos.py:145-202](file://backend/api/v1/endpoints/todos.py#L145-L202)
- [config.py:27-28](file://backend/core/config.py#L27-L28)

### 调试工具和技巧

#### 日志记录策略

```mermaid
sequenceDiagram
participant Client as 客户端
participant API as API层
participant Log as 日志系统
participant DB as 数据库
participant Storage as 文件存储
Client->>API : 发送请求
API->>Log : 记录请求信息
API->>DB : 执行数据库操作
API->>Storage : 处理文件上传
DB-->>API : 返回结果
Storage-->>API : 返回存储结果
API->>Log : 记录响应信息
API-->>Client : 返回响应
Note over Log : 包含时间戳、请求ID、状态码、文件信息
```

#### 性能监控指标

- **响应时间**：平均响应时间、P95/P99延迟
- **吞吐量**：每秒请求数、并发连接数
- **错误率**：4xx/5xx错误分布
- **数据库性能**：查询执行时间、连接池利用率
- **文件存储性能**：上传速度、存储空间使用率

## 结论

进度跟踪API提供了完整、可靠的任务进度管理功能，现已集成了强大的附件管理能力。通过清晰的API设计、严格的数据验证、完善的错误处理机制和丰富的预览功能，确保了系统的稳定性和用户体验。

关键特性包括：
- **数据一致性**：通过外键约束和级联删除保证数据完整性
- **时间戳管理**：多层次的时间戳策略确保数据准确性
- **内容验证**：严格的输入验证防止数据污染
- **附件管理**：支持多文件上传、在线预览和软删除
- **Excel预览**：完整的Excel文件在线查看功能
- **Word预览**：Word文档的HTML转换和预览功能
- **附件排序**：支持同进度日志内附件的拖拽排序
- **错误处理**：完善的错误分类和用户友好的错误信息

建议在生产环境中：
1. 配置适当的监控和告警机制
2. 实施定期的数据库维护和备份策略
3. 优化网络配置和数据库性能
4. 建立完善的日志分析和审计体系
5. 定期检查存储空间和清理策略
6. 确保Word COM组件在Windows环境中的可用性

## 附录

### API使用示例

#### 添加进度日志示例（含附件）

```bash
# 成功示例 - 上传多个附件
curl -X POST "http://localhost:8000/api/v1/todos/1/progress" \
  -H "Content-Type: multipart/form-data" \
  -F "content=完成需求分析和原型设计" \
  -F "files=@report.pdf" \
  -F "files=@analysis.xlsx" \
  -F "files=@notes.docx"

# 响应
{
  "id": 1,
  "todo_id": 1,
  "content": "完成需求分析和原型设计",
  "created_at": "2024-01-15T10:30:00Z",
  "updated_at": null,
  "attachments": [
    {
      "id": 1,
      "log_id": 1,
      "file_name": "report.pdf",
      "file_type": "pdf",
      "sort_order": 1,
      "created_at": "2024-01-15T10:30:00Z"
    },
    {
      "id": 2,
      "log_id": 1,
      "file_name": "analysis.xlsx",
      "file_type": "xlsx",
      "sort_order": 2,
      "created_at": "2024-01-15T10:30:00Z"
    }
  ]
}
```

#### 更新进度日志示例（追加附件）

```bash
# 成功示例 - 追加新附件
curl -X PUT "http://localhost:8000/api/v1/todos/1/progress/1" \
  -H "Content-Type: multipart/form-data" \
  -F "content=完成需求分析和原型设计，等待客户确认" \
  -F "files=@meeting_notes.docx"

# 响应
{
  "id": 1,
  "todo_id": 1,
  "content": "完成需求分析和原型设计，等待客户确认",
  "created_at": "2024-01-15T10:30:00Z",
  "updated_at": "2024-01-15T11:45:00Z",
  "attachments": [
    {
      "id": 1,
      "log_id": 1,
      "file_name": "report.pdf",
      "file_type": "pdf",
      "sort_order": 1,
      "created_at": "2024-01-15T10:30:00Z"
    },
    {
      "id": 2,
      "log_id": 1,
      "file_name": "analysis.xlsx",
      "file_type": "xlsx",
      "sort_order": 2,
      "created_at": "2024-01-15T10:30:00Z"
    },
    {
      "id": 3,
      "log_id": 1,
      "file_name": "meeting_notes.docx",
      "file_type": "docx",
      "sort_order": 3,
      "created_at": "2024-01-15T11:45:00Z"
    }
  ]
}
```

#### 附件排序示例

```bash
# 成功示例 - 重新排序附件
curl -X POST "http://localhost:8000/api/v1/todos/1/progress/1/attachments/reorder" \
  -H "Content-Type: application/json" \
  -d '[{"id": 1, "sort_order": 2}, {"id": 2, "sort_order": 1}]'

# 响应
{
  "success": true,
  "message": "附件排序已保存"
}
```

#### Excel图片提取示例

```bash
# 成功示例 - 提取Excel内嵌图片
curl -X GET "http://localhost:8000/api/v1/todos/1/progress/1/attachments/2/excel-images"

# 响应
{
  "sheetImages": {
    "0": [
      {
        "name": "image1.png",
        "dataUrl": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8/5+hHgAHggJ/PchI7wAAAABJRU5ErkJggg==",
        "row": 2,
        "col": 3
      }
    ]
  },
  "unplaced": [
    {
      "name": "image2.png",
      "dataUrl": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8/5+hHgAHggJ/PchI7wAAAABJRU5ErkJggg=="
    }
  ]
}
```

#### 附件预览示例

```bash
# PDF文件内联预览
curl -X GET "http://localhost:8000/api/v1/todos/1/progress/1/attachments/1?inline=true"

# Excel文件下载
curl -X GET "http://localhost:8000/api/v1/todos/1/progress/1/attachments/2" -o analysis.xlsx

# Word文档HTML预览
curl -X GET "http://localhost:8000/api/v1/todos/1/progress/1/attachments/3/doc-html"
```

### 最佳实践建议

#### 数据管理最佳实践

1. **内容组织**：建议按照时间顺序记录进度，便于后续分析
2. **关键词标记**：在重要节点添加关键词标记，便于搜索和筛选
3. **定期清理**：定期归档历史进度和附件，保持数据库性能
4. **备份策略**：实施定期备份，防止数据丢失
5. **附件命名**：使用有意义的文件名，便于识别和管理

#### 性能优化建议

1. **索引优化**：在常用查询字段上建立适当索引
2. **查询优化**：避免N+1查询问题，使用预加载策略
3. **缓存策略**：对热点数据实施缓存，减少数据库压力
4. **连接池配置**：根据并发需求调整连接池大小
5. **文件存储优化**：合理配置上传目录和磁盘空间

#### 安全考虑

1. **输入验证**：严格验证所有用户输入，防止SQL注入
2. **权限控制**：实施细粒度的访问控制
3. **数据加密**：敏感数据在传输和存储过程中进行加密
4. **审计日志**：记录所有重要的数据变更操作
5. **文件安全**：限制上传文件类型，防止恶意文件上传

#### 附件管理最佳实践

1. **文件类型控制**：严格遵守支持的文件类型列表
2. **文件大小管理**：监控单个文件和总文件大小
3. **存储空间监控**：定期检查存储空间使用情况
4. **文件清理策略**：建立定期清理机制，删除不必要的附件
5. **备份策略**：对重要附件实施备份策略

#### Excel预览最佳实践

1. **格式选择**：优先使用XLSX格式，兼容性更好
2. **文件大小**：大文件可能影响预览性能，建议拆分处理
3. **内存管理**：注意前端组件的内存使用，及时清理资源
4. **浏览器兼容**：测试不同浏览器的兼容性
5. **错误处理**：优雅处理解析失败的情况

#### Word预览最佳实践

1. **平台要求**：DOC格式需要Windows环境和Word COM组件
2. **格式选择**：优先使用DOCX格式，跨平台兼容性更好
3. **性能考虑**：大文档转换可能耗时较长，建议异步处理
4. **错误处理**：提供降级方案，如直接下载文档
5. **安全性**：注意DOC格式的安全风险，建议进行内容审查

#### 附件排序最佳实践

1. **排序策略**：根据业务需求制定合理的排序规则
2. **批量操作**：利用批量排序功能提高效率
3. **数据一致性**：确保排序操作的原子性和一致性
4. **用户体验**：提供直观的拖拽界面和即时反馈
5. **性能优化**：使用批量更新机制避免多次数据库往返