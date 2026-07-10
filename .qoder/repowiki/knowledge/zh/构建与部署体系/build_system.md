该项目采用前后端分离的架构，目前处于**手动开发与脚本化运维**阶段，尚未建立自动化的 CI/CD 流水线或容器化构建流程。

### 1. 后端构建与运行 (FastAPI)
- **依赖管理**：使用 `requirements.txt` 锁定 Python 依赖（如 `fastapi`, `uvicorn`, `sqlalchemy`）。
- **启动方式**：通过根目录下的 `main.py` 作为入口，利用 `uvicorn.run` 启动服务。配置项（端口、数据库连接等）通过 `backend/core/config.py` 从 `.env` 文件读取。
- **开发模式**：支持热重载 (`reload=True`)，便于本地调试。

### 2. 前端构建与运行 (Vue 3 + Vite)
- **依赖管理**：使用 `package.json` 和 `npm` 管理前端依赖。
- **构建工具**：采用 **Vite** 进行开发和打包。
  - `npm run dev`：启动开发服务器（默认端口 5173），并通过 `vite.config.ts` 配置了代理，将 `/api` 请求转发至后端 `localhost:8000`。
  - `npm run build`：执行类型检查 (`vue-tsc`) 并打包生产资源到 `dist/` 目录。
- **代码质量**：集成了 `eslint`, `oxlint` 和 `prettier`，通过 `npm run lint` 和 `npm run format` 维持代码规范。

### 3. 数据库迁移与初始化
由于缺乏 Alembic 等自动化迁移工具，项目采用**手动 SQL 脚本 + Python 辅助脚本**的方式管理数据库演进：
- **SQL 脚本**：存放在 `backend/migrations/` 和 `scripts/` 目录下（如 `001_multi_user_collaboration.sql`）。
- **Python 迁移脚本**：`scripts/` 目录下包含用于特定业务逻辑初始化的脚本，例如 `init_rbac.py`（初始化 RBAC 权限数据）和 `migrate_add_updated_at.py`（直接操作 MySQL 添加字段和索引）。
- **执行方式**：开发者需手动连接数据库执行 SQL，或在特定环境下运行 Python 脚本。

### 4. 缺失的自动化设施
- **无容器化**：根目录及子目录中未发现 `Dockerfile` 或 `docker-compose.yml`，部署依赖宿主环境配置。
- **无 CI/CD**：未发现 `.github/workflows` 或 `.gitlab-ci.yml` 等持续集成配置。
- **无统一构建脚本**：缺少 `Makefile` 或 `build.sh` 来串联前后端的构建与测试流程，目前依赖开发者在两个终端分别启动服务。