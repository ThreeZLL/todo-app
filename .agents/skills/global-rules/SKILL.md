---
name: global-rules
description: Global engineering rules for this todo-app project. Use for cross-cutting development work involving architecture consistency, frontend-backend contract changes, permissions, data compatibility, dependency choices, security, validation, documentation, Git hygiene, or overall implementation quality.
---
# 全局工程开发规则（建议版）

## 定位

本规范适用于 todo-app 及后续同类业务系统的新功能、新模块和新项目建设。

规范目标不是迁就历史代码，而是定义后续开发的工程基线。新代码必须遵守；历史代码在被修改时，应同步向本规范收敛。如确需例外，必须在提交说明、评审说明或设计记录中写明原因。

## 规范等级

- MUST：强制要求，新增代码必须遵守。
- SHOULD：推荐要求，默认应遵守；确有成本或阶段限制时可说明原因后延后。
- MAY：可选实践，适合在项目规模扩大或复杂度上升时采用。

## AI 开发助手执行要求

- MUST：修改代码前先理解现有目录结构、接口类型、权限逻辑和状态管理方式。
- MUST：不得为了解决局部问题绕开现有架构，例如组件直接调用 axios、后端 endpoint 直接编写复杂 SQL。
- MUST：新增功能时同步修改前端类型、API 封装、后端 schema、权限校验和必要测试。
- MUST：不得删除现有业务逻辑、权限判断、异常处理，除非明确说明原因并经过确认。
- SHOULD：复杂功能先输出简短实现方案，再开始修改代码。
- SHOULD：优先复用现有组件、store、schema、工具函数和项目约定，不重复造轮子。

## 技术基线

- MUST：后端优先采用 FastAPI + SQLAlchemy 2 async + Pydantic v2。
- MUST：前端优先采用 Vue 3 + TypeScript + Vite + Pinia。
- MUST：所有新增接口、模型、前端类型、状态和页面逻辑必须保持一致演进。
- MUST：禁止引入没有明确用途的依赖；新增依赖必须说明使用场景。


## 依赖管理

- MUST：新增依赖前必须确认现有依赖是否已能满足需求。
- MUST：新增前端依赖后必须提交 `package-lock.json`。
- MUST：新增后端依赖后必须更新 `requirements.txt` 或 `requirements-dev.txt`。
- MUST：不得引入长期无人维护、下载量极低或安全风险较高的依赖。
- SHOULD：简单稳定的小工具能力优先自行实现；复杂格式解析、安全、加密、文档处理等高风险能力优先采用成熟依赖。
## 通用设计原则

- MUST：业务规则必须清晰表达在后端，不能只依赖前端限制。
- MUST：权限控制必须同时具备前端体验控制和后端强校验。
- MUST：用户输入必须前后端双层校验，后端校验为最终可信边界。
- MUST：涉及数据库结构变化时，必须同步更新模型、schema、迁移、API、前端类型和相关页面。
- SHOULD：单个模块应保持边界清晰，避免跨层直接访问内部实现。
- SHOULD：复杂业务流程先形成简短方案，再进入实现。

## 代码质量

- MUST：新增函数、接口、组件、store action 必须有明确职责，不做无关职责混杂。
- MUST：公开 API、复杂业务逻辑、非显然算法、权限判定和数据迁移必须有说明性注释或 docstring。
- SHOULD：简单 getter、局部事件处理、小型纯展示组件不强制写低价值注释。
- SHOULD：单个文件超过 500 行、单个函数超过 50 行时，应评估拆分；不能机械拆分，但必须关注可读性。
- MUST：禁止静默吞异常；所有异常必须被处理、转换、记录或继续抛出。
- MUST：禁止硬编码密钥、密码、token、生产地址和敏感配置。

## 命名规范

- MUST：Python 变量、函数、模块使用 snake_case。
- MUST：TypeScript 变量、函数使用 camelCase。
- MUST：类名、Vue 组件名、Pydantic/ORM 模型使用 PascalCase。
- MUST：常量使用 UPPER_SNAKE_CASE。
- SHOULD：命名表达业务含义，避免 data、item、temp 等长期存在的含混命名。

## 安全底线

- MUST：`.env`、密钥、上传文件、依赖目录、临时输出目录不得提交到仓库。
- MUST：上传、下载、预览、导出等文件能力必须进行权限校验和路径安全处理。
- MUST：管理类操作必须后端校验管理员或明确权限。
- MUST：敏感错误在生产环境不得暴露堆栈、SQL、内部路径或密钥信息。
- MUST：日志不得输出密码、token、验证码、身份证、手机号等敏感信息。

## 接口兼容性

- MUST：接口字段删除、改名、类型变化前，必须确认前端所有调用点、类型定义、筛选逻辑和展示文案。
- MUST：涉及历史数据的字段变更，必须考虑空值、默认值和旧数据兼容。
- SHOULD：对已上线接口，字段改名优先采用新增字段 + 兼容旧字段的过渡方式。
- SHOULD：枚举值、状态值新增时，应同步更新前端展示文案、筛选条件、权限逻辑和测试数据。

## 数据一致性

- MUST：后端响应字段变化时，必须同步更新前端 TypeScript 类型。
- MUST：新增枚举、字典、状态字段时，必须明确默认值、空值含义、迁移策略和筛选行为。
- MUST：删除类操作必须明确是软删除还是物理删除；涉及历史数据时优先软删除或停用。
- SHOULD：所有可排序数据应提供 sort_order 或明确排序规则。

## 验证要求

- MUST：提交前至少通过项目约定的后端语法检查和前端构建检查。
- MUST：新增后端接口应能被应用导入检查覆盖。
- SHOULD：核心业务、权限、迁移、文件处理应补自动化测试。
- SHOULD：修复 bug 时应补充能复现该 bug 的测试或验证说明。

## Git 与备份规范

- MUST：提交信息采用 Conventional Commits，如 feat、fix、refactor、docs、test、chore。
- MUST：提交前检查待提交文件，避免误提交 node_modules、uploads、dist、临时文件和敏感文件。
- SHOULD：大功能按独立提交或分支组织，避免一次提交混入无关变更。
- SHOULD：推送到 GitHub 前先完成本地构建验证。

## 文档要求

- MUST：新增系统级能力时，应同步更新 README、部署说明或规则文档。
- SHOULD：复杂功能应记录业务背景、权限模型、数据模型和主要接口。
- SHOULD：规则文档保持可执行，避免只写口号；每条规则最好能指导代码审查。