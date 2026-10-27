# Todo App

Vue 3 + TypeScript 前端、FastAPI 后端、MySQL 数据库的任务与办公管理系统。

本仓库提供源码，不是安装程序，不包含 MySQL 安装包、个人配置、业务数据库或上传附件。对方应使用自己的数据库、管理员账号及 API 密钥。

## 获取与更新代码

```powershell
git clone --branch refactor/fastapi-vue https://github.com/ThreeZLL/todo-app.git
Set-Location todo-app
```

后续更新前先备份自己的数据库、上传附件和 `.env`，保存本地代码修改，再执行：

```powershell
git pull --ff-only
```

依赖文件变化后，重新安装对应依赖；数据库结构变化时，应先核对迁移说明。不要通过导入开发者的业务数据库来初始化新环境。

## Windows 单机运行

1. 安装 Python 3.12、满足 `frontend/package.json` 要求的 Node.js 和兼容项目的 MySQL。
2. 创建自己的 MySQL 数据库和数据库账号，按模型及迁移文件准备表结构。现有启动迁移用于补充部分结构，不能视为完整的空库安装器。
3. 在项目根目录创建虚拟环境并安装依赖：

   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   Copy-Item .env.example .env
   Set-Location frontend
   npm.cmd ci
   Set-Location ..
   ```

4. 编辑自己的 `.env`。模板是 HTTPS 生产环境示例；本机 HTTP 开发使用以下设置，同时填写自己的数据库连接和随机密钥：

   ```dotenv
   DB_HOST=127.0.0.1
   APP_ENV=development
   APP_HOST=127.0.0.1
   APP_PORT=8000
   DEBUG=true
   ALLOWED_ORIGINS=http://127.0.0.1:5173,http://localhost:5173
   ALLOWED_HOSTS=127.0.0.1,localhost
   AUTH_COOKIE_SECURE=false
   ```

   `DEBUG=true` 和关闭安全 Cookie 仅用于本机开发。不要将此配置用于公网部署。`SECRET_KEY` 应由对方自行生成，不使用模板默认值。

5. 数据库表结构准备好后，执行 `python -m scripts.init_rbac` 初始化基础角色权限，再执行 `python create_admin.py` 交互创建管理员；两个命令均应使用 `.venv\Scripts\python.exe`。
6. 双击 `start.bat`，浏览器访问 http://127.0.0.1:5173/ 。运行期间保持服务进程运行。

详细启动及排错说明见 [Windows 本地启动](docs/local-startup.md)。其中开发者本机的绝对路径应替换为对方机器上的实际路径。

## 可选功能与数据

- AI 功能需要联网，并由使用者在自己的 `.env` 配置服务密钥。
- Word/Excel 转 PDF 依赖 Windows 上的 Office 或支持 COM 的 WPS；旧 DOC 预览另有 LibreOffice 依赖，见代码及相关说明。
- “用 WPS 打开”功能见 [WPS 配置说明](docs/wps-native-open.md)。
- 数据库及 `uploads` 必须另行备份；部分题库练习状态保存在浏览器，详见 [题库数据保护说明](docs/question-bank-data-protection.md)。

## 提交前检查

```powershell
.\.venv\Scripts\python.exe -m compileall -q backend main.py create_admin.py scripts
.\.venv\Scripts\python.exe -c "from main import app; print(len(app.routes))"
Set-Location frontend
npm.cmd run build
```

提交前检查暂存区，确保没有 `.env`、密钥、数据库备份、业务附件、日志、依赖目录或临时输出。
