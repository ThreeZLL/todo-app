// Vue Router 閰嶇疆 + 璺敱瀹堝崼

import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/login',
      name: 'login',
      component: () => import('@/views/LoginView.vue'),
      meta: { requiresAuth: false },
    },
    {
      path: '/',
      name: 'home',
      component: () => import('@/components/TodoApp.vue'),
      meta: { requiresAuth: true },
    },
    {
      path: '/python-learning',
      name: 'python-learning',
      component: () => import('@/components/TodoApp.vue'),
      meta: { requiresAuth: true },
    },
  ],
})

// 鍏ㄥ眬鍓嶇疆瀹堝崼锛氳繘鍏ラ〉闈㈠墠鍏堟仮澶嶇敤鎴蜂笌鏉冮檺
router.beforeEach(async (to) => {
  const authStore = useAuthStore()
  await authStore.initializeAuth()

  if (to.meta.requiresAuth && !authStore.isAuthenticated) {
    return { name: 'login' }
  }

  if (to.name === 'login' && authStore.isAuthenticated) {
    return { name: 'home' }
  }

  return true
})

export default router

