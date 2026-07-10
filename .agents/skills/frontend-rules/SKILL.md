---
name: frontend-rules
description: Frontend development rules for this todo-app project. Use when working on Vue 3, TypeScript, Vite, Pinia, frontend API wrappers, permissions, routing, UI behavior, accessibility, responsive layout, or frontend build quality.
---
# 前端开发规则（建议版）

## 定位

本规范用于指导 todo-app 及后续新建系统的前端开发。目标是建立类型安全、交互一致、权限清晰、可维护的 Vue 3 + TypeScript 前端工程基线。

新页面、新组件、新 store、新 API 封装必须遵守本规范；历史代码在被修改时应逐步收敛。

## 技术基线

- MUST：使用 Vue 3 Composition API 和 `<script setup lang="ts">`。
- MUST：使用 TypeScript 定义 API、状态、组件数据和业务类型。
- MUST：使用 Pinia 管理跨组件业务状态。
- MUST：HTTP 请求统一通过 `src/api/*` 和 `src/api/http.ts` 封装。
- SHOULD：使用 Vue Router 管理页面级路由或视图切换。
- SHOULD：UI 风格保持项目内一致；没有引入 UI 框架时，不得混用第三方 UI 样式体系。

## 目录结构

```text
frontend/src/
├── api/          # API 请求封装
├── assets/       # 全局样式和静态资源
├── components/   # 可复用组件和业务组件
├── composables/  # 可复用组合式逻辑
├── router/       # 路由配置
├── stores/       # Pinia 状态
├── types/        # TypeScript 类型
├── utils/        # 工具函数
└── views/        # 页面视图
```

- MUST：后端接口对应的 TypeScript 类型放入 `types/`。
- MUST：组件不得直接散落 axios 调用，必须走 `api/` 封装。
- SHOULD：复杂页面拆成 view + 业务组件 + 通用组件。

## TypeScript 规范

- MUST：API 响应、请求参数、store state、复杂组件状态必须有明确类型。
- MUST：禁止使用 any 规避类型设计；确需未知数据时使用 unknown 并做类型收窄。
- MUST：泛型响应类型默认值应使用 unknown，而不是 any。
- MUST：事件回调中访问 DOM target 时必须做类型断言或空值检查。
- SHOULD：业务状态使用联合类型限制可选值，如 `'pending' | 'active'`。

## Vue 组件规范

- MUST：组件使用 Composition API。
- MUST：props 和 emits 必须显式定义类型。
- MUST：v-for 必须提供稳定唯一 key。
- MUST：按钮必须显式写 `type="button"`，除非确实是表单提交。
- MUST：异步操作必须处理 loading、错误和禁用状态。
- SHOULD：模板中避免复杂表达式，复杂逻辑放到 computed 或函数。
- SHOULD：组件超过 400-500 行时评估拆分；优先按业务块拆分，而不是机械拆分。

## API 封装规范

- MUST：每个后端资源模块对应一个 `api/*.ts` 文件。
- MUST：API 函数只负责请求和返回数据，不直接操作组件状态。
- MUST：接口路径、参数、响应类型集中定义，组件不得拼接复杂 URL。
- MUST：上传文件使用 FormData，不手动设置 multipart Content-Type boundary。
- SHOULD：下载和预览 URL 由 API 层统一生成。


## API 错误处理

- MUST：401 由统一 HTTP 拦截器处理，执行 token 刷新、跳转登录或重新登录流程，组件不得各自实现一套登录过期逻辑。
- MUST：403 统一显示无权限提示或进入无权限页面。
- MUST：404 根据场景显示资源不存在、关闭弹窗或返回列表页。
- SHOULD：业务错误码由 API 层、错误处理模块或统一文案表转换为用户可理解文案。
- SHOULD：请求失败时保留必要调试信息，但生产环境不得暴露内部路径、SQL、堆栈或敏感配置。
## Pinia Store 规范

- MUST：跨组件共享状态放入 store，组件局部状态留在组件内。
- MUST：store action 负责调用 API 并维护 state 一致性。
- MUST：筛选、分页、排序等派生数据优先使用 computed。
- SHOULD：store 中避免直接处理复杂 DOM 或 UI 弹窗逻辑。
- SHOULD：失败后需要回滚或刷新状态的操作，应在 action 中明确处理。

## 权限控制规范

- MUST：菜单显示由权限 store 控制。
- MUST：按钮、编辑控件、危险操作入口由权限 store 控制。
- MUST：前端权限控制只负责体验；后端必须强校验。
- MUST：新增权限时，前端权限码、后端权限校验、角色初始化必须同步更新。
- SHOULD：普通用户无权限时显示只读标签，而不是隐藏所有上下文信息。


## 路由与权限守卫

- MUST：需要登录的页面必须通过路由守卫校验认证状态。
- MUST：页面刷新后必须先恢复用户信息和权限状态，再渲染受保护页面，避免出现空菜单、无数据或需要二次刷新的问题。
- MUST：无权限访问页面时，应跳转 403 页面或显示明确无权限提示。
- SHOULD：页面级权限由路由 meta 配置，按钮级权限由权限 store 或权限指令控制。
- SHOULD：路由守卫、权限 store、菜单展示和后端权限码应保持同源或可追溯映射。
## 表单与输入校验

- MUST：必填、长度、URL、数字范围、文件类型等基础校验必须前端先做。
- MUST：后端返回错误必须通过统一 toast/通知展示给用户。
- MUST：新增和编辑表单尽量复用同一套校验逻辑。
- SHOULD：频繁操作的成功提示应谨慎使用，避免打扰用户。
- SHOULD：危险操作必须二次确认，如删除、重置密码、禁用账号。

## UI 与交互一致性

- MUST：同一类操作使用一致的按钮样式、文案和位置。
- MUST：列表、筛选、搜索的作用范围必须清晰；跨分组搜索等特殊行为应符合用户预期。
- MUST：弹窗、表格、表单、标签、筛选栏保持统一视觉密度。
- MUST：文本不得溢出容器或遮挡操作按钮。
- SHOULD：小型成功操作可静默完成，失败操作必须提示。
- SHOULD：空状态、加载中、错误状态都应有清晰反馈。

## 样式规范

- MUST：优先复用现有 CSS 变量、间距、边框、颜色体系。
- MUST：避免组件内随意引入新色系或巨大视觉差异。
- MUST：响应式布局必须考虑窄屏，不得出现按钮和文本重叠。
- SHOULD：通用样式放入全局样式，组件特有样式使用 scoped。
- SHOULD：不要嵌套过深的卡片，不为纯装饰增加复杂 DOM。

## 性能规范

- MUST：大型列表必须关注分页、筛选和渲染成本。
- MUST：避免在模板中反复调用高成本函数。
- SHOULD：路由页面使用懒加载。
- SHOULD：图片使用合适尺寸和压缩格式；大量图片应懒加载。
- SHOULD：复杂文档、Excel、PDF 预览逻辑应按需加载依赖。

## 可访问性与可用性

- MUST：交互元素使用 button、a、input 等语义化标签。
- MUST：输入框应有 placeholder 或 label；图标按钮应有 title 或可理解文本。
- MUST：颜色不能作为唯一状态表达，重要状态需要文字辅助。
- SHOULD：关键操作支持键盘确认或取消，如 Enter 保存、Esc 取消。

## 构建与质量门禁

- MUST：提交前通过 `npm run build` 或项目约定构建命令。
- SHOULD：提交前运行 lint 和 format。
- SHOULD：新增复杂逻辑补单元测试或组件测试。
- MUST：构建警告需要判断是否可接受；新增警告应说明原因。

## 前端提交检查清单

- 是否新增/修改了后端接口对应的 TypeScript 类型？
- 是否所有请求都通过 api 层封装？
- 是否有前端权限控制，同时确认后端有强校验？
- 是否处理 loading、错误、空状态？
- 是否考虑移动端或窄屏布局？
- 是否避免了无意义成功提示和危险操作误触？
- 是否通过前端构建检查？