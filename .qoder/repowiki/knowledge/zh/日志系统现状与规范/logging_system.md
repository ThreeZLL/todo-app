## 1. 使用的系统与方式
- **框架**：后端基于 FastAPI，底层由 Uvicorn ASGI 服务器驱动。日志输出主要依赖 Python 标准库 `logging` 以及 Uvicorn 内置的日志配置。
- **级别策略**：在入口文件 `main.py` 中，通过 `uvicorn.run` 的 `log_level` 参数控制全局日志级别。开发环境（`settings.debug=True`）设置为 `debug`，生产环境设置为 `info`。
- **结构化程度**：目前采用传统的文本日志格式，未引入结构化日志框架（如 `structlog` 或 `json-logs`）。日志内容主要为简单的字符串格式化。

## 2. 核心文件与位置
- **入口配置**：`main.py` —— 负责启动 Uvicorn 并设定初始日志级别。
- **应用工厂**：`backend/core/app.py` —— 定义了模块级 logger (`logger = logging.getLogger(__name__)`)，并在启动迁移异常处理中使用 `logger.warning`。
- **配置管理**：`backend/core/config.py` —— 通过 `debug` 字段间接影响日志的详细程度。

## 3. 架构与约定
- **分散式 Logger**：遵循 Python 惯例，各模块通过 `logging.getLogger(__name__)` 获取独立的 logger 实例，便于通过模块路径过滤日志。
- **启动期容错日志**：在 `app.py` 的 `run_startup_migrations` 中，对于非阻塞性的数据库迁移错误，使用 `warning` 级别记录并允许应用继续启动，体现了“可用性优先”的设计思路。
- **脚本与工具输出**：在 `scripts/` 目录下的初始化脚本（如 `init_rbac.py`）以及根目录的工具脚本（如 `create_admin.py`）中，大量直接使用 `print()` 向控制台输出状态信息，而非接入统一的日志系统。

## 4. 开发者应遵循的规则
- **禁止硬编码 Print**：在后端业务逻辑（`backend/` 目录下）中，严禁使用 `print()` 进行调试或状态输出，必须使用 `logging` 模块。
- **合理使用日志级别**：
  - `DEBUG`：仅用于开发阶段的详细变量追踪。
  - `INFO`：记录关键业务流程节点（如用户登录、任务创建）。
  - `WARNING`：记录可恢复的异常或非预期但非致命的情况（如配置缺失使用默认值）。
  - `ERROR`：记录导致请求失败或功能不可用的异常。
- **敏感信息脱敏**：在记录日志时，严禁明文记录用户密码、Token 或密钥等敏感信息。
- **异步环境注意**：由于项目使用 `aiomysql` 等异步组件，确保日志调用不会阻塞事件循环（标准 `logging` 通常是同步的，在高并发场景下后续可考虑接入异步日志处理器）。