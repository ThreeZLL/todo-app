// Vue Router 闁板秶鐤?+ 鐠侯垳鏁辩€瑰牆宕?
import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { usePermissionStore } from '@/stores/permission'
import { pageRoutes } from './pageRoutes'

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
      path: '/forbidden',
      name: 'forbidden',
      component: () => import('@/views/ForbiddenView.vue'),
      meta: { requiresAuth: true },
    },
    ...pageRoutes.map(page => ({
      path: page.path,
      name: page.name,
      component: () => import('@/components/TodoApp.vue'),
      meta: { requiresAuth: true, permission: page.permission,
        permissionsAny: 'permissionsAny' in page ? page.permissionsAny : undefined },
    })),
  ],
})

// 閸忋劌鐪崜宥囩枂鐎瑰牆宕奸敍姘崇箻閸忋儵銆夐棃銏犲閸忓牊浠径宥囨暏閹磋渹绗岄弶鍐
router.beforeEach(async (to) => {
  const authStore = useAuthStore()
  await authStore.initializeAuth()

  if (to.meta.requiresAuth && !authStore.isAuthenticated) {
    return { name: 'login' }
  }

  const permissionStore = usePermissionStore()
  const permission = to.meta.permission
  const permissionsAny = to.meta.permissionsAny
  if ((typeof permission === 'string' && !permissionStore.hasPermission(permission)) ||
      (Array.isArray(permissionsAny) && !permissionStore.hasAnyPermission(permissionsAny))) {
    const firstAllowed = pageRoutes.find(page =>
      (!page.permission || permissionStore.hasPermission(page.permission)) &&
      (!('permissionsAny' in page) || permissionStore.hasAnyPermission([...page.permissionsAny])))
    return { name: firstAllowed?.name ?? 'forbidden' }
  }

  if (to.name === 'login' && authStore.isAuthenticated) {
    return { name: 'home' }
  }

  return true
})

export default router

