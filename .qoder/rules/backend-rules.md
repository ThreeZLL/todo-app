# FastAPI + Python 后端开发规则

## 适用文件
- `backend/**/*.py`
- `*.py`

## 技术栈详情
- **框架**: FastAPI + Uvicorn
- **ORM**: SQLAlchemy 2.0+（主推）/ Tortoise-ORM（备选）；以下约定以 SQLAlchemy 为主
- **数据验证**: Pydantic v2
- **依赖注入**: FastAPI Depends
- **异步**: 优先使用 async/await
- **数据库迁移**: Alembic
- **任务队列**: Celery + Redis/RabbitMQ
- **缓存**: Redis
- **测试**: pytest + httpx (异步测试)

## 代码格式化与静态检查规范

### 工具链
- **格式化**: `ruff format` 或 `black`（行宽 100 字符）
- **Lint**: `ruff check`（替代 flake8, isort, pylint）
- **类型检查**: `mypy`（`--strict` 模式或逐步启用严格选项）
- **导入排序**: 由 `ruff` 自动处理（标准库 → 第三方 → 本地）

### 配置示例 (`pyproject.toml`)
```toml
[tool.ruff]
line-length = 100
target-version = "py311"

[tool.ruff.lint]
select = ["E", "F", "I", "N", "W", "UP", "B", "C4", "SIM"]

[tool.mypy]
strict = true
plugins = ["pydantic.mypy"]
```

### 强制要求
- 提交前必须通过 `ruff check` 和 `mypy` 检查
- CI 流水线中必须包含 lint 和类型检查步骤
- 项目根目录通过 `pyproject.toml` 统一工具配置

## 依赖管理规范

### 工具选择
- 使用 `uv` 或 `poetry` 进行依赖管理（推荐 `uv`，安装和解析速度更快）
- 使用 `pyproject.toml` 声明项目元数据和所有依赖

### 依赖分组
```toml
[project]
dependencies = ["fastapi>=0.110.0"]

[project.optional-dependencies]
dev = ["pytest", "ruff", "mypy"]
test = ["httpx", "pytest-asyncio"]
```

### 版本锁定
- `uv.lock` 或 `poetry.lock` 必须提交到版本库，确保环境可复现
- 定期更新依赖并运行完整测试（建议每月一次）
- 使用 Dependabot 或 Renovate 自动检测安全更新

## 项目结构规范

### 目录结构
```
backend/
├── api/
│   ├── v1/                  # API v1 版本
│   │   ├── endpoints/       # 各模块端点（按模块拆分文件）
│   │   └── dependencies/    # 路由级依赖项
│   └── deps.py              # 全局依赖注入
├── core/
│   ├── config.py            # 配置管理（Pydantic Settings）
│   ├── security.py          # 认证、授权、密码哈希
│   ├── database.py          # 数据库引擎与会话工厂
│   ├── exceptions.py        # 自定义异常和异常处理器
│   ├── logging.py           # 日志配置
│   └── cache.py             # Redis 缓存客户端
├── models/                  # SQLAlchemy ORM 模型
├── schemas/                 # Pydantic 请求/响应模型
├── services/                # 业务逻辑层（可复用、无 HTTP 耦合）
├── crud/                    # 数据库 CRUD 操作层
├── tasks/                   # Celery 异步任务
├── utils/                   # 工具函数
├── migrations/              # Alembic 迁移脚本
└── tests/                   # 测试目录
    ├── conftest.py          # 公共 Fixture
    ├── test_api/            # API 集成测试
    ├── test_services/       # 业务逻辑单元测试
    └── test_crud/           # CRUD 单元测试
```

### 模块初始化
- 每个 Python 包目录必须包含 `__init__.py`
- `__init__.py` 中通过 `__all__` 控制导出的公开接口
- 避免在 `__init__.py` 中执行副作用代码（如数据库连接、网络请求）

### 应用入口
- 使用 `app_factory` 模式创建 FastAPI 应用实例
- 在 `core/app.py` 中集中完成中间件、路由、异常处理器注册

## 编码规范

### 命名约定
| 元素 | 规范 | 示例 |
|------|------|------|
| 变量/函数 | `snake_case` | `user_name`, `get_user()` |
| 类名 | `PascalCase` | `UserModel`, `UserService` |
| 常量 | `UPPER_SNAKE_CASE` | `MAX_RETRY_COUNT` |
| 模块/包 | `snake_case` | `user_service.py` |
| 私有成员 | 前导下划线 | `_internal_helper()` |
| 类型变量 | `PascalCase` | `T`, `UserT` |

### 导入规范
```python
# 块 1: 标准库
import json
from collections.abc import AsyncGenerator

# 块 2: 第三方库
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

# 块 3: 本地模块
from app.core.database import get_db
from app.schemas.user import UserCreate, UserResponse
```

### 类型注解
- **所有函数参数和返回值必须标注类型**
- Pydantic 模型字段必须标注类型
- 业务逻辑避免使用 `Any`，优先用 `Union` / `Optional`（Python 3.10+ 用 `|`）
- 泛型包装类型（如 `APIResponse`、`PaginatedResponse`）中允许使用 `Any` 作为动态字段类型

### 文档字符串
- 使用 Google 风格 docstring
- 公开函数必须写 docstring，包含参数、返回值、异常说明
```python
def create_user(user: UserCreate) -> UserResponse:
    """创建新用户。

    Args:
        user: 用户创建请求数据。

    Returns:
        创建成功的用户信息。

    Raises:
        DuplicateEmailError: 邮箱已存在。
    """
    ...
```

### 通用原则
- **禁止**使用可变对象作为函数默认参数（`def foo(lst=[])`）
- **禁止**使用 `except: pass` 静默忽略异常
- `if x is None` 而非 `if x == None`
- 优先用 `isinstance(x, (A, B))` 而非 `type(x) in [A, B]`
- 文件尾部保留一个空行

## API 设计规范

### 路由设计
- 遵循 RESTful 资源命名，使用**复数名词**: `/users`, `/articles`
- URL 路径小写，多单词用连字符: `/user-profiles`
- 嵌套路由不超过 2 层: `/users/{user_id}/posts`
- 查询参数用于过滤/分页，不要用于修改资源状态

### HTTP 方法语义
| 方法  | 操作       | 状态码 |
|-------|-----------|--------|
| GET   | 查询资源   | 200    |
| POST  | 创建资源   | 201    |
| PUT   | 全量替换   | 200    |
| PATCH | 部分更新   | 200    |
| DELETE| 删除资源   | 204    |

### 统一响应格式
```python
class APIResponse(BaseModel):
    success: bool
    message: str
    data: Any | None = None
    error: str | None = None
```

### 分页规范
- 统一传参: `?page=1&size=20`（page 从 1 开始，size 默认 20，上限 100）
- 响应体包含分页元数据:
```python
class PaginatedResponse(BaseModel):
    items: list[T]
    total: int
    page: int
    size: int
    pages: int  # 总页数
```

### API 版本控制
- URL 前缀标识版本: `/api/v1/`, `/api/v2/`
- 大版本不兼容时升级版本号，小版本保持向后兼容

### API 文档规范
- 每个路由使用 `tags` 参数分组: `router = APIRouter(tags=["用户管理"])`
- 路由函数必须添加 `summary` 和 `description`:
  ```python
  @router.post("/users", summary="创建用户", description="创建新用户账号并发送验证邮件")
  ```
- 响应模型通过 `response_model` 显式指定，确保 Swagger 文档准确
- 使用 `Field(description="...", example="...")` 为 Pydantic 模型字段提供说明和示例
- 错误响应通过 `responses` 参数声明各状态码对应的模型:
  ```python
  @router.get("/users/{user_id}", responses={404: {"model": ErrorResponse}})
  ```

## 错误处理规范

### 异常层次
```python
class AppError(Exception):
    """应用基础异常。"""
    def __init__(self, message: str, code: str = "INTERNAL_ERROR", status: int = 500):
        self.message = message
        self.code = code
        self.status = status

class NotFoundError(AppError): ...          # 404
class ValidationError(AppError): ...         # 422
class AuthenticationError(AppError): ...     # 401
class PermissionDeniedError(AppError): ...   # 403
class DuplicateError(AppError): ...          # 409
```

### 全局异常处理器
- 在 `core/exceptions.py` 中统一注册 `@app.exception_handler`
- 生产环境返回通用错误信息，不暴露堆栈和内部细节
- 验证错误（Pydantic `ValidationError`）统一格式化为字段级错误列表

### 错误响应格式
```json
{
  "success": false,
  "message": "用户不存在",
  "data": null,
  "error": {
    "code": "NOT_FOUND",
    "details": {"user_id": "xxx"}
  }
}
```

## 日志规范

### 配置要求
- 使用 `structlog` 或标准 `logging` 输出结构化 JSON 日志
- 环境变量控制日志级别: `LOG_LEVEL=INFO|DEBUG|WARNING|ERROR`
- 开发环境输出彩色控制台，生产环境输出 JSON 到 stdout

### 日志内容
- 每条日志包含: `timestamp`, `level`, `module`, `request_id`, `message`
- 通过中间件自动为每个请求生成 `request_id`（UUID），传递到依赖中
- 用户敏感信息（密码、token、身份证等）**严禁**输出到日志

### 日志级别使用
| 级别     | 使用场景                           |
|----------|-----------------------------------|
| DEBUG    | 调试信息，仅开发环境               |
| INFO     | 常规操作记录（请求开始/结束、创建成功）|
| WARNING  | 预期内的异常（如重试、限流）       |
| ERROR    | 非预期错误，需要人工关注           |
| CRITICAL | 系统级故障（数据库连接失败、磁盘满）|

## 安全规范

### 认证与授权
- JWT 双 Token 机制: access_token（15-30 分钟过期）+ refresh_token（7 天过期）
- 密码使用 `bcrypt`/`argon2` 哈希存储，**禁止**明文存储
- Token 签名密钥从环境变量读取，禁止硬编码
- 敏感端点需校验权限（RBAC 或 ABAC）

### 输入安全
- 所有用户输入通过 Pydantic 模型校验，禁止手动拼接 SQL
- 严格校验 URL 参数和路径参数类型
- 文件上传限制大小和类型，校验文件内容 MIME

### 网络安全
- 配置 CORS 中间件，生产环境只允许白名单域名
- 使用 `TrustedHostMiddleware` 防止 Host 头攻击
- 生产环境强制 HTTPS（通过反向代理实现）
- 使用 `slowapi` 或其他中间件实现接口限流

## 中间件规范

### 内置中间件
- `CORSMiddleware` — 跨域配置
- `TrustedHostMiddleware` — Host 头校验
- `GZipMiddleware` — 响应压缩（大于 1KB 的响应体）

### 自定义中间件
- **请求日志中间件**: 记录 method、path、status_code、耗时
- **Request ID 中间件**: 从 `X-Request-ID` 请求头读取或生成 UUID，注入到请求上下文
- 自定义中间件统一放在 `core/middleware.py`，通过 `app.add_middleware()` 注册

### 中间件注册顺序
注册顺序即执行顺序（洋葱模型），推荐从外到内:
1. `RequestIDMiddleware`（最外层，最先处理请求）
2. `CORSMiddleware`
3. `TrustedHostMiddleware`
4. `GZipMiddleware`
5. `LoggingMiddleware`（最内层，可记录最终状态码和响应体大小）

## 数据库规范

### ORM 使用
- 全程使用异步会话: `AsyncSession` + `async with`
- 禁止使用 `sync` 方式的数据库操作
- 使用 `selectinload` / `joinedload` 显式控制关联加载，防止 N+1 查询

### 会话管理
```python
async def get_db() -> AsyncGenerator[AsyncSession]:
    async with async_session() as session:
        yield session
```
- 依赖注入方式注入 db session，路由和 service 函数签名为 `db: AsyncSession = Depends(get_db)`

### 迁移管理
- 使用 Alembic 管理数据库版本，所有 schema 变更必须通过迁移脚本
- 迁移文件命名清晰: `xxxx_add_user_email_unique_constraint.py`
- 禁止手动修改数据库结构

### 查询优化
- 高频查询使用 Redis 缓存，设置合理 TTL
- 为常用查询条件、外键列、排序列建立索引
- **严禁**在循环内执行数据库查询 — 批量查询后内存组装
- 批量操作使用 `bulk_insert` / `bulk_update`
- 使用 `explain` 分析慢查询

### 事务管理
- 显式控制事务边界，`async with session.begin()`
- Service 层负责事务管理，CRUD 层不提交事务

## 异步编程规范
- 路由处理函数统一使用 `async def`
- 所有 I/O 操作（数据库、缓存、外部 API）必须异步
- 并行 I/O 使用 `asyncio.gather()`，注意异常处理
- CPU 密集型任务使用 `asyncio.to_thread()` 或 Celery 异步处理
- **禁止**在异步函数中直接调用同步阻塞库（如需使用，放到线程池）

## 任务队列规范
- 耗时操作（邮件发送、报表生成、数据导入导出等）使用 Celery 异步处理
- 任务定义放在 `tasks/` 目录下，按模块拆分
- Celery 任务函数内获取数据库连接时开启独立会话
- 任务结果使用 Redis 作为 backend，设置合理过期时间
- 为关键任务添加重试机制（最大重试次数 + 指数退避）

## 配置与环境规范

### 配置管理
- 使用 Pydantic `BaseSettings` 管理配置，支持 `.env` 文件
- 配置项归类: `DatabaseSettings`、`RedisSettings`、`AuthSettings` 等
- 敏感信息（密钥、密码、Token）仅从环境变量读取，不进版本库

### 环境分类
| 环境   | 配置文件           | 特点                   |
|--------|--------------------|-----------------------|
| dev    | `.env.dev`         | 热重载、调试日志       |
| test   | `.env.test`        | 独立测试数据库         |
| staging| `.env.staging`     | 接近生产配置           |
| prod   | 仅系统环境变量     | 最高安全、性能优化     |

## 测试规范

### 框架选择
- 使用 `pytest` + `httpx.AsyncClient` 进行异步测试
- 使用 `pytest-asyncio` 支持异步 fixture 和测试函数

### 测试组织
- `test_api/` — 集成测试，测试完整请求-响应流程
- `test_services/` — 单元测试，mock 外部依赖
- `test_crud/` — 数据库操作测试

### 编写规范
- 测试函数命名: `test_{功能}_{场景}_{预期结果}`，如 `test_create_user_duplicate_email_returns_409`
- 使用 Fixture 管理公共依赖（测试数据库、测试客户端、Mock 对象）
- 测试数据库使用独立库或内存 SQLite，避免污染开发/生产数据
- 每个测试独立、可重复执行，不依赖执行顺序
- 关键业务逻辑覆盖率达到 80% 以上

### Fixture 示例
```python
# conftest.py - 公共 Fixture
@pytest.fixture
async def test_db() -> AsyncGenerator[AsyncSession]:
    """创建独立的测试数据库会话，测试后自动回滚。"""
    async with async_test_session() as session:
        async with session.begin():
            yield session
        await session.rollback()

@pytest.fixture
async def client(test_db: AsyncSession) -> AsyncGenerator[AsyncClient]:
    """创建带测试数据库依赖的 HTTP 测试客户端。"""
    app.dependency_overrides[get_db] = lambda: test_db
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()
```

## 监控与可观测性规范

### 健康检查
- 必须实现 `/health` 端点，返回服务状态和各依赖状态:
  ```python
  @router.get("/health")
  async def health_check():
      return {
          "status": "healthy",
          "checks": {
              "database": "ok",
              "redis": "ok",
              "celery": "ok"
          }
      }
  ```
- Kubernetes 环境额外提供: `/health/ready`（就绪探针）、`/health/live`（存活探针）

### 指标监控
- 使用 `prometheus-fastapi-instrumentator` 暴露 `/metrics` 端点
- 至少监控: 请求总数、请求延迟分位数（P50/P90/P99）、错误率、数据库连接池状态

### 链路追踪
- 使用 OpenTelemetry 进行分布式链路追踪
- `request_id` 通过 `traceparent` 请求头传递到下游服务

## Git 工作流与 CI/CD 规范

### 分支策略
- `main` — 生产分支，仅通过 PR 合并，开启分支保护
- `develop` — 开发主分支
- `feature/*` — 功能分支，从 develop 切出
- `fix/*` — 缺陷修复分支
- `release/*` — 发布准备分支

### Commit 规范
- 遵循 Conventional Commits: `<type>(<scope>): <description>`
- Type: `feat` | `fix` | `refactor` | `docs` | `test` | `chore` | `perf` | `ci`
- 示例: `feat(user): add email verification endpoint`

### CI 流水线检查项
1. `ruff check` — 代码风格检查
2. `mypy` — 类型检查
3. `pytest --cov` — 测试 + 覆盖率报告（低于 80% 失败）
4. `pip-audit` 或 `safety check` — 依赖安全漏洞扫描