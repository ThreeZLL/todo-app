---
trigger: always_on
alwaysApply: true
---
# 项目全局开发规则

## 技术栈概览
- **后端**: Python 3.12+ with FastAPI
- **前端**: Vue 3 + TypeScript + Vite
- **包管理**: 后端使用 `pip` + `requirements.txt`，前端使用 `npm`

## 通用开发原则

### 代码质量
- 所有代码必须有适当的类型注解（Python 使用 typing，前端使用 TypeScript）
- 函数和方法必须包含 docstring/注释，说明参数、返回值和功能
- 遵循 DRY（Don't Repeat Yourself）原则
- 单个文件不超过 500 行，单个函数不超过 50 行

### 命名规范
- **变量/函数**: `snake_case` (Python) / `camelCase` (TypeScript)
- **类名**: `PascalCase` (统一)
- **常量**: `UPPER_SNAKE_CASE` (统一)
- **私有属性/方法**: 前缀下划线 `_` (Python) / 不导出 (TypeScript)

### 错误处理
- 所有外部调用（API、数据库、文件IO）必须有异常处理
- 错误信息必须清晰、可追溯
- 后端统一使用 FastAPI 的 HTTPException
- 前端统一使用 try-catch 配合统一错误处理

### 安全规范
- 禁止硬编码密钥、密码、token
- 所有用户输入必须验证和清理
- 使用环境变量管理敏感配置，配置文件通过 `.env` 读取
- `.env` 文件必须加入 `.gitignore`，禁止提交到版本库
- 仓库中只提交 `.env.example`（隐去所有敏感值，仅保留字段名和示例占位符）
- API 接口必须有适当的权限验证

## 项目结构约定
project/
├── backend/ # 后端代码
├── frontend/ # 前端代码
├── docker/ # Docker 配置
└── docs/ # 文档


## Git 提交规范
- feat: 新功能
- fix: 修复bug
- docs: 文档更新
- style: 代码格式调整
- refactor: 重构
- test: 测试相关
- chore: 构建/工具配置


