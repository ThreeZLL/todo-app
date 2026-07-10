---
name: backend-rules
description: Backend development rules for this todo-app project. Use when working on FastAPI, SQLAlchemy 2 async, Pydantic v2, API endpoints, schemas, models, CRUD or service layers, permissions, migrations, uploads, security, logging, or backend tests.
---
# 后端开发规则（建议版）

## 定位

本规范用于指导 todo-app 及后续新建系统的后端开发。目标是建立稳定、安全、可测试、可迁移的 FastAPI 后端工程基线。

新模块必须遵守本规范；历史模块在被修改时应逐步收敛到本规范。

## 技术基线

- MUST：使用 FastAPI 作为 HTTP API 框架。
- MUST：使用 SQLAlchemy 2 async 作为 ORM 和数据库访问基线。
- MUST：使用 Pydantic v2 定义请求、响应和配置模型。
- MUST：使用 FastAPI Depends 管理数据库会话、认证用户和权限依赖。
- SHOULD：数据库迁移使用 Alembic；过渡期可使用幂等启动迁移，但必须集中管理、可重复执行。
- SHOULD：开发工具使用 ruff、mypy、pytest，并纳入 CI。

## 分层架构

- MUST：endpoints 只负责 HTTP 层：参数接收、鉴权、调用业务逻辑、转换响应和抛出 HTTPException。
- MUST：schemas 只定义 Pydantic 请求、响应、分页、错误模型。
- MUST：models 只定义 SQLAlchemy ORM 模型和关系。
- SHOULD：repositories 或 crud 只负责数据库读写，不承载复杂业务规则。
- SHOULD：services 负责业务规则、事务编排、跨表操作和外部服务调用。
- MUST：权限判断不能散落在前端，后端接口必须做最终校验。

## 项目结构

```text
backend/
├── api/v1/endpoints/      # HTTP 路由
├── core/                  # 配置、数据库、安全、权限、异常、中间件
├── models/                # SQLAlchemy ORM
├── schemas/               # Pydantic 模型
├── crud/                  # 数据访问层或 repository 层
├── services/              # 业务服务层
├── migrations/            # Alembic 或集中迁移脚本
└── tests/                 # 自动化测试
```

- MUST：每个 Python 包目录包含 `__init__.py`。
- MUST：应用入口使用 app factory，由 `core/app.py` 集中注册中间件、路由、异常处理器。
- SHOULD：随着业务增长，将复杂逻辑从 endpoint/crud 下沉到 service。

## API 设计

- MUST：API 使用 `/api/v1` 版本前缀。
- MUST：资源路径使用小写复数名词，多单词用连字符。
- MUST：GET 不修改资源，POST 创建资源，PUT/PATCH 更新资源，DELETE 删除资源。
- MUST：创建成功返回 201，删除成功返回 204，权限不足返回 403，资源不存在返回 404。
- MUST：每个路由声明 `summary`、必要的 `description` 和 `response_model`。
- SHOULD：错误响应保持统一结构，避免同一系统多种错误格式并存。


## 错误码规范

- MUST：业务异常应使用稳定错误码，避免前端依赖不稳定的错误文本。
- MUST：错误响应结构应统一，建议包含 `code`、`message`、`details`、`request_id`。
- SHOULD：错误码使用模块前缀，如 `USER_NOT_FOUND`、`TASK_FORBIDDEN`、`FILE_TOO_LARGE`。
- SHOULD：同类错误在不同接口中保持一致状态码和错误结构。
## 权限与数据访问

- MUST：认证用户必须通过统一依赖获取，禁止在业务代码中重复解析 token。
- MUST：管理员、部门负责人、普通用户等角色的数据可见性必须在后端查询层或服务层过滤。
- MUST：前端隐藏按钮只是体验优化，后端必须强校验。
- MUST：涉及任务、附件、快捷入口、字典、用户、角色等资源时，接口必须校验当前用户是否有权访问或修改。
- SHOULD：权限码集中定义，新增权限时同步更新初始化脚本、角色分配和前端权限判断。


## 数据权限模型

- MUST：列表查询和详情查询都必须校验数据可见范围。
- MUST：不能只在列表中过滤权限，详情、修改、删除、导出、下载和预览接口也必须校验。
- MUST：管理员、部门负责人、普通用户等不同角色的数据范围必须有统一模型和明确边界。
- SHOULD：数据权限逻辑集中在 service、权限依赖或访问控制模块中，避免散落在多个 endpoint。
## 数据库与迁移

- MUST：新增表或字段必须同步更新 ORM model、schema、CRUD/service、API、前端类型和迁移。
- MUST：迁移必须幂等或由 Alembic 版本管理，能在已有环境重复执行而不破坏数据。
- MUST：外键、常用筛选字段、排序字段应建立索引。
- MUST：字典类数据必须定义启用/停用策略，避免被引用后硬删除造成历史数据断链。
- SHOULD：迁移脚本中包含必要的默认数据初始化。
- SHOULD：复杂查询应避免 N+1，使用 selectinload/joinedload 或批量查询。
- MUST：禁止拼接 SQL 字符串处理用户输入；必须使用参数绑定或 ORM 表达式。


## 迁移回滚与备份

- MUST：生产环境执行破坏性迁移前必须备份数据库。
- MUST：删除字段、删除表、批量更新历史数据前必须提供回滚或恢复方案。
- MUST：迁移脚本必须考虑重复执行、部分执行失败和历史空值数据。
- SHOULD：迁移脚本先在测试环境验证，再进入生产环境。
## 事务规范

- SHOULD：复杂业务由 service 层控制事务边界。
- MUST：同一业务操作涉及多表写入时，要保证原子性。
- SHOULD：CRUD 层是否 commit 必须有项目统一约定；新系统推荐由 service/endpoint 控制 commit。
- MUST：异常发生时必须 rollback 或由上下文管理器自动回滚。

## Pydantic 与类型

- MUST：所有请求体和响应体使用 Pydantic 模型。
- MUST：所有函数参数和返回值标注类型。
- MUST：禁止长期使用 Any 规避类型设计；动态字段应使用泛型或明确的 dict/list 类型。
- MUST：字段使用 Field 提供描述、长度、范围、正则或示例。
- SHOULD：URL、文件名、状态枚举、字典 ID 等字段在 schema 层做基础校验。

## 异步与外部调用

- MUST：路由函数使用 async def。
- MUST：数据库操作使用 AsyncSession。
- MUST：外部 HTTP 调用使用 httpx.AsyncClient，禁止在 async 函数中直接使用 requests 或 urllib.request。
- MUST：阻塞型文件处理、Office/PDF 转换、CPU 密集任务必须隔离到线程池、进程池或任务队列。
- SHOULD：长耗时任务使用任务队列，如 Celery/RQ/Arq，并提供任务状态查询。

## 文件上传、下载与预览

- MUST：上传文件限制大小、扩展名和必要的 MIME 检查。
- MUST：保存文件时防路径穿越，不能信任用户传入的文件名。
- MUST：下载、预览、转换接口必须校验资源访问权限。
- MUST：上传目录不得提交到 Git。
- SHOULD：数据库保存原始展示名和实际存储路径/存储名，便于下载展示和防重名。

## 安全规范

- MUST：密码使用 bcrypt/argon2 等安全哈希存储。
- MUST：JWT 密钥、数据库密码、第三方 token 只能来自环境变量。
- MUST：生产环境关闭或限制 API 文档访问。
- MUST：CORS 生产环境使用白名单。
- SHOULD：加入 TrustedHost、限流、请求体大小限制和安全响应头。

## 日志与异常

- MUST：全局异常处理不能暴露生产内部细节。
- MUST：关键操作失败应记录日志，日志不得包含敏感信息。
- SHOULD：请求日志包含 method、path、status、耗时、request_id。
- SHOULD：业务异常使用统一异常层次，并映射为稳定错误码。


## 审计日志

- MUST：用户、角色、权限、附件、字典、重要业务数据的新增、修改、删除应记录审计日志。
- SHOULD：审计日志至少包含操作人、操作时间、操作类型、资源类型、资源 ID、结果和 request_id。
- MUST：审计日志不得记录密码、token、验证码、密钥等敏感内容。
- SHOULD：审计日志查询应具备权限控制、分页和必要筛选条件。
## 测试与质量门禁

- MUST：新增核心接口应补 API 测试或最小验证脚本。
- SHOULD：权限、迁移、文件上传下载、批量更新、数据过滤必须重点测试。
- SHOULD：引入 pytest、pytest-asyncio、httpx AsyncClient。
- SHOULD：CI 至少包含 ruff check、mypy、pytest、依赖安全扫描。
- MUST：提交前至少确保后端可导入、基础编译通过。

## 后端提交检查清单

- 是否新增/修改数据库结构，并同步迁移？
- 是否同步更新 schema、前端类型、API 封装？
- 是否有后端权限校验，而不仅是前端隐藏？
- 是否处理空值、默认值、历史数据兼容？
- 是否避免 N+1、循环 UPDATE、同步阻塞 I/O？
- 是否通过后端编译、应用导入和必要测试？