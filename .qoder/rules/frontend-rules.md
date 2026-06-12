---
trigger: always_on
alwaysApply: true
---
# Vue 3 + TypeScript 前端开发规则

## 适用文件
- `frontend/**/*.vue`
- `frontend/**/*.ts`
- `frontend/**/*.js`

## 技术栈详情
- **框架**: Vue 3 (Composition API)
- **语言**: TypeScript 5.0+
- **构建**: Vite
- **包管理**: npm
- **状态管理**: Pinia
- **路由**: Vue Router（可选，单页应用可不引入）
- **UI 库**: 可选（Element Plus / Naive UI 等）；当前项目使用纯手写 CSS，无 UI 框架
- **HTTP**: Axios

## 代码结构规范

### 目录结构
frontend/
├── src/
│ ├── api/ # API 请求封装
│ ├── assets/ # 静态资源
│ ├── components/ # 公共组件
│ │ └── common/ # 通用组件
│ │ └── business/ # 业务组件
│ ├── composables/ # 组合式函数
│ ├── layouts/ # 布局组件
│ ├── router/ # 路由配置
│ ├── stores/ # Pinia 状态
│ ├── types/ # TypeScript 类型定义
│ ├── utils/ # 工具函数
│ └── views/ # 页面视图
├── public/ # 公共资源
└── index.html


### ✅ 正确示例 - Vue 组件

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useUserStore } from '@/stores/user'
import type { UserInfo } from '@/types/user'

// Props 定义
interface Props {
  userId: number
  showActions?: boolean
}

const props = withDefaults(defineProps<Props>(), {
  showActions: false
})

// Emits 定义
interface Emits {
  (e: 'update', value: UserInfo): void
  (e: 'delete'): void
}

const emit = defineEmits<Emits>()

// 状态管理
const userStore = useUserStore()
const userInfo = ref<UserInfo | null>(null)
const loading = ref(false)

// 计算属性
const displayName = computed(() => {
  return userInfo.value?.name || 'Unknown'
})

// 方法
const fetchUserInfo = async () => {
  loading.value = true
  try {
    userInfo.value = await userStore.fetchUser(props.userId)
  } catch (error) {
    console.error('Failed to fetch user:', error)
  } finally {
    loading.value = false
  }
}

// 生命周期
onMounted(() => {
  fetchUserInfo()
})
</script>

<template>
  <div class="user-card" :class="{ 'with-actions': showActions }">
    <div v-if="loading" class="loading-skeleton" />
    <div v-else-if="userInfo" class="user-content">
      <h3>{{ displayName }}</h3>
      <p>{{ userInfo.email }}</p>
      <div v-if="showActions" class="actions">
        <button @click="emit('update', userInfo)">更新</button>
        <button @click="emit('delete')">删除</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.user-card {
  padding: 16px;
  border-radius: 8px;
  border: 1px solid #e0e0e0;
}

.user-card.with-actions {
  border-color: #1890ff;
}

.loading-skeleton {
  height: 80px;
  background: linear-gradient(90deg, #f0f0f0 25%, #e0e0e0 50%, #f0f0f0 75%);
  background-size: 200% 100%;
  animation: loading 1.5s infinite;
}

@keyframes loading {
  0% { background-position: 200% 0; }
  100% { background-position: -200% 0; }
}
</style>

### ✅ 错误示例 - Vue 组件

<!-- 不要这样写 -->
<script>
export default {
  data() {
    return {
      userInfo: null  // 没有类型定义
    }
  },
  mounted() {
    // 直接在组件中调用 API
    axios.get('/api/user/1').then(res => {
      this.userInfo = res.data  // 直接修改数据
    })
  }
}
</script>

<template>
  <div>
    {{ userInfo.name }}  <!-- 在加载完成前会报错 -->
  </div>
</template>

TypeScript 规范
所有变量、函数参数和返回值必须有明确类型

使用 interface 定义对象类型，type 定义联合类型和工具类型

避免使用 any，必要时使用 unknown

为 API 响应定义完整类型

// 类型定义示例
interface APIResponse<T = any> {
  success: boolean
  message: string
  data: T
  error?: string
}

interface User {
  id: number
  name: string
  email: string
  avatar?: string
  createdAt: string
  updatedAt: string
}


状态管理规范 (Pinia)
// stores/user.ts
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import type { User } from '@/types/user'

export const useUserStore = defineStore('user', () => {
  // state
  const currentUser = ref<User | null>(null)
  const token = ref<string | null>(localStorage.getItem('token'))
  
  // getters
  const isLoggedIn = computed(() => !!token.value && !!currentUser.value)
  
  // actions
  async function login(email: string, password: string) {
    const response = await api.post<APIResponse<User>>('/auth/login', { email, password })
    if (response.data.success) {
      currentUser.value = response.data.data
      token.value = response.data.data.token
      localStorage.setItem('token', token.value)
    }
  }
  
  return { currentUser, token, isLoggedIn, login }
})


性能规范
使用 v-if 而非 v-show 处理条件渲染

为 v-for 提供唯一的 key

路由懒加载（使用 Vue Router 时）: `() => import('@/views/Home.vue')`

使用 `<Suspense>` 处理异步组件

图片使用懒加载和 WebP 格式

## 错误处理规范

### Axios 响应拦截器
- 拦截器捕获错误后，除输出 `console.error` 外，**必须**通过统一通知机制告知用户
- 当前项目使用 `alert` 过渡，后续可替换为 toast 组件
- 错误信息取自 `error.response?.data?.detail || error.message || '请求失败'`

```typescript
// http.ts - 响应拦截器示例
http.interceptors.response.use(
  (response) => response,
  (error) => {
    const message = error.response?.data?.detail || error.message || '请求失败'
    console.error('[API Error]', message, error)
    // 统一用户通知（可替换为 toast）
    alert(‘请求失败：’ + message)
    return Promise.reject(new Error(message))
  },
)
```

### 组件内错误处理
- 组件内手动触发的操作（添加、删除等）使用 `try-catch` 包裹，对异常显示明确错误提示
- Store action 中的加载类操作（`loadTasks` 等）捕获异常后写入 `error` 状态，由模板展示错误状态

## composables 使用说明

- `composables/` 目录用于存放**可复用的组合式函数**（如 `useDebounce`、`useIntersectionObserver` 等）
- 简单项目可将业务逻辑集中到 Pinia Store，`composables/` 按需使用
- 公共的表单验证、段落观察等可提取为 composable

## 代码格式化
使用 ESLint + Prettier

缩进：2 空格

单引号用于字符串

语句末尾不加分号

每行最多 100 个字符
