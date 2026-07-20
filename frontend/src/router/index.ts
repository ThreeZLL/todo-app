// Vue Router 闁板秶鐤?+ 鐠侯垳鏁辩€瑰牆宕?
import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { usePermissionStore } from '@/stores/permission'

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

// 閸忋劌鐪崜宥囩枂鐎瑰牆宕奸敍姘崇箻閸忋儵銆夐棃銏犲閸忓牊浠径宥囨暏閹磋渹绗岄弶鍐
router.beforeEach(async (to) => {
  const authStore = useAuthStore()
  await authStore.initializeAuth()

  if (to.meta.requiresAuth && !authStore.isAuthenticated) {
    return { name: 'login' }
  }

  const permission = to.meta.permission
  if (typeof permission === 'string' && !usePermissionStore().hasPermission(permission)) {
    return { name: 'home' }
  }

  if (to.name === 'login' && authStore.isAuthenticated) {
    return { name: 'home' }
  }

  return true
})

export default router

