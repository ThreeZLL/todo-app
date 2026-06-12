# 周报功能API

<cite>
**本文档引用的文件**
- [todos.py](file://backend/api/v1/endpoints/todos.py)
- [todo.py](file://backend/crud/todo.py)
- [todo.py](file://backend/models/todo.py)
- [todo.py](file://backend/schemas/todo.py)
- [config.py](file://backend/core/config.py)
- [app.py](file://backend/core/app.py)
- [main.py](file://main.py)
- [WeeklyPanel.vue](file://frontend/src/components/WeeklyPanel.vue)
- [todo.ts](file://frontend/src/api/todo.ts)
- [todo.ts](file://frontend/src/stores/todo.ts)
- [todo.ts](file://frontend/src/types/todo.ts)
</cite>

## 目录
1. [简介](#简介)
2. [项目结构](#项目结构)
3. [核心组件](#核心组件)
4. [架构概览](#架构概览)
5. [详细组件分析](#详细组件分析)
6. [依赖分析](#依赖分析)
7. [性能考虑](#性能考虑)
8. [故障排除指南](#故障排除指南)
9. [结论](#结论)

## 简介

本文档详细说明了待办事项管理系统的周报功能API，包括两个核心接口：GET /api/v1/weekly-report（获取本周工作报告）和POST /api/v1/weekly-summary（AI生成周工作总结）。该功能提供了完整的周报数据查询和AI智能总结能力，帮助用户高效生成专业的工作总结报告。

## 项目结构

该项目采用前后端分离架构，后端使用FastAPI框架，前端使用Vue.js技术栈。周报功能位于后端的API路由中，通过独立的weekly_router进行管理。

```mermaid
graph TB
subgraph "后端架构"
A[FastAPI 应用] --> B[路由注册]
B --> C[待办事项路由]
B --> D[周报路由]
C --> E[CRUD 操作]
D --> F[周报数据查询]
D --> G[AI 总结生成]
E --> H[数据库操作]
F --> H
G --> I[DeepSeek API]
end
subgraph "前端架构"
J[Vue 组件] --> K[API 调用]
K --> L[Pinia Store]
L --> M[状态管理]
end
N[浏览器] --> J
O[HTTP 客户端] --> A
```

**图表来源**
- [app.py:13-78](file://backend/core/app.py#L13-L78)
- [todos.py:26-216](file://backend/api/v1/endpoints/todos.py#L26-L216)

**章节来源**
- [app.py:13-78](file://backend/core/app.py#L13-L78)
- [main.py:1-18](file://main.py#L1-18)

## 核心组件

### 周报数据模型

周报功能涉及多个数据模型，用于描述任务状态和报告结构：

```mermaid
classDiagram
class WeeklyTodoItem {
+int id
+string text
+int week_day
+string week_day_label
+datetime started_at
+datetime completed_at
+list progress_logs
}
class WeeklyReportResponse {
+string week_start
+string week_end
+list active
+list completed
}
class WeeklySummaryRequest {
+string report_text
}
class WeeklySummaryResponse {
+string summary
}
WeeklyReportResponse --> WeeklyTodoItem : "包含"
WeeklyTodoItem --> ProgressLogResponse : "包含"
```

**图表来源**
- [todo.py:77-106](file://backend/schemas/todo.py#L77-L106)

### 数据库模型

系统使用SQLAlchemy ORM模型管理数据存储：

```mermaid
erDiagram
TODO {
bigint id PK
string text
boolean completed
int week_day
datetime completed_at
boolean hidden
string status
datetime started_at
int priority
datetime created_at
}
PROGRESS_LOG {
bigint id PK
bigint todo_id FK
text content
datetime created_at
}
TODO ||--o{ PROGRESS_LOG : "拥有"
```

**图表来源**
- [todo.py:11-53](file://backend/models/todo.py#L11-L53)

**章节来源**
- [todo.py:77-106](file://backend/schemas/todo.py#L77-L106)
- [todo.py:11-53](file://backend/models/todo.py#L11-L53)

## 架构概览

周报功能采用分层架构设计，确保职责清晰分离：

```mermaid
graph TD
A[客户端请求] --> B[FastAPI 路由层]
B --> C[业务逻辑层]
C --> D[数据访问层]
D --> E[数据库]
F[AI 服务] --> G[外部 API 调用]
B --> H[响应序列化]
H --> I[客户端响应]
subgraph "AI 集成"
G --> F
end
```

**图表来源**
- [todos.py:145-216](file://backend/api/v1/endpoints/todos.py#L145-L216)
- [config.py:19-21](file://backend/core/config.py#L19-L21)

## 详细组件分析

### GET /api/v1/weekly-report 接口

该接口负责获取本周的工作报告数据，包括进行中和已完成的任务信息。

#### 接口规范

| 属性 | 描述 |
|------|------|
| 方法 | GET |
| 路径 | `/api/v1/weekly-report` |
| 认证 | 需要有效的API密钥 |
| 响应类型 | `WeeklyReportResponse` |

#### 数据查询逻辑

系统通过计算当前日期的周一和周日来确定本周的时间范围，并分别查询进行中和已完成的任务：

```mermaid
flowchart TD
A[开始查询] --> B[获取当前日期]
B --> C[计算本周开始日期]
C --> D[计算本周结束日期]
D --> E[查询进行中任务]
E --> F[查询本周已完成任务]
F --> G[转换数据格式]
G --> H[返回周报数据]
I[进行中查询条件] --> J[status = 'active']
J --> K[completed = false]
L[已完成查询条件] --> M[completed = true]
M --> N[completed_at 在本周范围内]
```

**图表来源**
- [todo.py:194-252](file://backend/crud/todo.py#L194-L252)

#### 响应数据结构

接口返回包含以下字段的JSON对象：

| 字段名 | 类型 | 描述 |
|--------|------|------|
| week_start | string | 本周开始日期（YYYY-MM-DD） |
| week_end | string | 本周结束日期（YYYY-MM-DD） |
| active | array | 进行中任务列表 |
| completed | array | 本周已完成任务列表 |

每个任务项包含：
- id: 任务ID
- text: 任务描述
- week_day: 分配的星期（1-7）
- week_day_label: 星期标签（如"周一"）
- started_at: 开始时间
- completed_at: 完成时间
- progress_logs: 进度日志数组

**章节来源**
- [todos.py:148-158](file://backend/api/v1/endpoints/todos.py#L148-L158)
- [todo.py:194-252](file://backend/crud/todo.py#L194-L252)
- [todo.py:90-96](file://backend/schemas/todo.py#L90-L96)

### POST /api/v1/weekly-summary 接口

该接口通过AI服务生成周工作总结报告，需要DeepSeek API的支持。

#### 接口规范

| 属性 | 描述 |
|------|------|
| 方法 | POST |
| 路径 | `/api/v1/weekly-summary` |
| 认证 | 需要有效的API密钥 |
| 请求类型 | `WeeklySummaryRequest` |
| 响应类型 | `WeeklySummaryResponse` |

#### AI生成流程

```mermaid
sequenceDiagram
participant Client as 客户端
participant API as API服务器
participant Config as 配置管理
participant DeepSeek as DeepSeek API
Client->>API : POST /api/v1/weekly-summary
API->>Config : 检查API密钥配置
Config-->>API : 返回配置状态
alt 配置正确
API->>API : 构建提示词模板
API->>DeepSeek : 发送AI请求
DeepSeek-->>API : 返回生成结果
API-->>Client : 返回总结内容
else 配置缺失
API-->>Client : 503 错误
end
```

**图表来源**
- [todos.py:160-216](file://backend/api/v1/endpoints/todos.py#L160-L216)

#### 提示词模板

系统使用预定义的提示词模板来指导AI生成专业的周报总结：

```mermaid
flowchart TD
A[开始生成] --> B[验证API密钥]
B --> C{密钥存在?}
C --> |否| D[返回503错误]
C --> |是| E[构建提示词]
E --> F[设置AI参数]
F --> G[调用DeepSeek API]
G --> H{请求成功?}
H --> |否| I[返回502错误]
H --> |是| J[提取生成内容]
J --> K[返回响应]
```

**图表来源**
- [todos.py:166-216](file://backend/api/v1/endpoints/todos.py#L166-L216)

#### AI参数配置

| 参数 | 值 | 描述 |
|------|------|------|
| model | `deepseek-chat` | 使用的AI模型 |
| temperature | `0.7` | 控制生成随机性 |
| max_tokens | `2000` | 最大生成长度 |

**章节来源**
- [todos.py:160-216](file://backend/api/v1/endpoints/todos.py#L160-L216)
- [config.py:19-21](file://backend/core/config.py#L19-L21)

### 前端集成

前端组件提供了完整的周报功能界面，包括数据展示和AI生成交互。

#### 组件功能

```mermaid
graph LR
A[WeeklyPanel 组件] --> B[数据获取]
A --> C[AI生成]
A --> D[结果展示]
B --> E[buildReportText]
B --> F[fetchWeeklyReport]
C --> G[generateSummary]
C --> H[API 调用]
D --> I[HTML 渲染]
D --> J[复制功能]
```

**图表来源**
- [WeeklyPanel.vue:19-74](file://frontend/src/components/WeeklyPanel.vue#L19-L74)

#### 数据构建逻辑

前端组件将周报数据转换为AI可理解的文本格式：

```mermaid
flowchart TD
A[开始构建] --> B[获取周报数据]
B --> C[构建标题]
C --> D[构建已完成部分]
D --> E[遍历已完成任务]
E --> F[添加任务详情]
F --> G[添加进度日志]
G --> H[构建进行中部分]
H --> I[遍历进行中任务]
I --> J[添加任务详情]
J --> K[添加进度日志]
K --> L[返回完整文本]
```

**图表来源**
- [WeeklyPanel.vue:19-50](file://frontend/src/components/WeeklyPanel.vue#L19-L50)

**章节来源**
- [WeeklyPanel.vue:19-74](file://frontend/src/components/WeeklyPanel.vue#L19-L74)
- [todo.ts:53-65](file://frontend/src/api/todo.ts#L53-L65)

## 依赖分析

### 外部依赖

系统依赖以下关键组件：

```mermaid
graph TD
A[FastAPI 应用] --> B[SQLAlchemy ORM]
A --> C[httpx 异步HTTP客户端]
A --> D[Pydantic 数据验证]
B --> E[MySQL 数据库]
C --> F[DeepSeek API]
G[Vue 前端] --> H[Pinia 状态管理]
G --> I[TypeScript 类型系统]
```

**图表来源**
- [todos.py:5-6](file://backend/api/v1/endpoints/todos.py#L5-L6)
- [config.py:3-4](file://backend/core/config.py#L3-L4)

### 内部依赖关系

```mermaid
graph TD
A[路由层] --> B[业务逻辑层]
B --> C[数据访问层]
C --> D[模型层]
E[配置管理] --> F[路由层]
E --> G[业务逻辑层]
H[前端组件] --> I[API 封装]
I --> J[Pinia Store]
J --> K[状态管理]
```

**图表来源**
- [app.py:8-38](file://backend/core/app.py#L8-L38)
- [todos.py:9-24](file://backend/api/v1/endpoints/todos.py#L9-L24)

**章节来源**
- [app.py:8-38](file://backend/core/app.py#L8-L38)
- [config.py:3-44](file://backend/core/config.py#L3-L44)

## 性能考虑

### 查询优化

系统采用了多种优化策略来提升周报查询性能：

1. **批量查询**: 使用单次查询获取所有相关数据，避免N+1查询问题
2. **索引优化**: 在常用查询字段上建立适当的数据库索引
3. **数据缓存**: 周报数据可以考虑短期缓存以减少重复查询

### AI调用优化

```mermaid
flowchart TD
A[AI请求] --> B[超时控制]
B --> C[错误重试]
C --> D[结果缓存]
D --> E[响应优化]
F[配置优化] --> G[连接池]
F --> H[并发限制]
F --> I[超时设置]
```

**图表来源**
- [todos.py:192-216](file://backend/api/v1/endpoints/todos.py#L192-L216)

### 前端性能

前端组件实现了以下性能优化：
- **懒加载**: 周报数据按需加载
- **虚拟滚动**: 大量任务时使用虚拟滚动
- **防抖处理**: 避免频繁的API调用

## 故障排除指南

### 常见问题及解决方案

#### 1. DeepSeek API 配置问题

**症状**: 调用AI接口返回503错误
**原因**: 缺少或错误的API密钥配置
**解决方法**:
1. 检查 `.env` 文件中的 `DEEPSEEK_API_KEY` 设置
2. 确认API密钥有效且具有相应权限
3. 验证网络连接正常

#### 2. 数据查询异常

**症状**: 获取周报数据时出现500错误
**原因**: 数据库连接问题或查询异常
**解决方法**:
1. 检查数据库连接配置
2. 验证数据库服务运行状态
3. 查看服务器日志获取详细错误信息

#### 3. AI生成失败

**症状**: AI总结生成接口返回502错误
**原因**: 外部API调用失败
**解决方法**:
1. 检查网络连接和防火墙设置
2. 验证API密钥的有效性
3. 查看外部服务状态

#### 4. 前端显示问题

**症状**: 周报界面无法正常显示
**原因**: 前端状态管理或API调用问题
**解决方法**:
1. 检查浏览器开发者工具中的网络请求
2. 验证API响应格式正确
3. 查看控制台是否有JavaScript错误

**章节来源**
- [todos.py:168-172](file://backend/api/v1/endpoints/todos.py#L168-L172)
- [todos.py:206-215](file://backend/api/v1/endpoints/todos.py#L206-L215)

## 结论

周报功能API提供了完整的任务管理和AI总结能力，通过清晰的分层架构和标准化的数据模型，实现了高效、可靠的周报生成功能。系统支持灵活的查询条件、可扩展的AI集成，以及友好的用户界面体验。

主要优势包括：
- **模块化设计**: 清晰的职责分离便于维护和扩展
- **数据完整性**: 完整的任务状态跟踪和进度日志管理
- **AI集成**: 灵活的外部服务集成能力
- **性能优化**: 多层次的性能优化策略
- **错误处理**: 完善的错误处理和故障恢复机制

未来可以考虑的功能增强包括：数据缓存策略、AI模型选择、多语言支持等。