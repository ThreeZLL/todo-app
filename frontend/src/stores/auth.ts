// 认证状态管理 Store

import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import * as authApi from '@/api/auth'
import type { UserInfo } from '@/api/auth'
import { usePermissionStore } from '@/stores/permission'

export const useAuthStore = defineStore('auth', () => {
  // ===== State =====
  const accessToken = ref<string | null>(localStorage.getItem('access_token'))
  const refreshJwt = ref<string | null>(localStorage.getItem('refresh_token'))
  const user = ref<UserInfo | null>(null)
  const initialized = ref(false)
  let initializing: Promise<void> | null = null

  // ===== Getters =====
  const isAuthenticated = computed(() => !!accessToken.value)

  // ===== Actions =====

  function syncPermissions(currentUser: UserInfo, permissions?: string[]): void {
    const permStore = usePermissionStore()
    const perms = [...(permissions || currentUser.permissions || [])]
    if (currentUser.is_admin && !perms.includes('*')) {
      perms.push('*')
    }
    permStore.setPermissions(perms)
  }

  /** 用户登录 */
  async function login(
    username: string,
    password: string,
    captchaId: string,
    captchaText: string,
  ): Promise<void> {
    const tokenData = await authApi.login(username, password, captchaId, captchaText)
    accessToken.value = tokenData.access_token
    refreshJwt.value = tokenData.refresh_token
    user.value = tokenData.user
    initialized.value = true
    localStorage.setItem('access_token', tokenData.access_token)
    localStorage.setItem('refresh_token', tokenData.refresh_token)
    syncPermissions(tokenData.user, tokenData.permissions)
  }

  /** 刷新 access_token，成功返回 true */
  async function refreshAccessToken(): Promise<boolean> {
    if (!refreshJwt.value) return false
    try {
      const tokenData = await authApi.refreshToken(refreshJwt.value)
      accessToken.value = tokenData.access_token
      refreshJwt.value = tokenData.refresh_token
      user.value = tokenData.user
      initialized.value = true
      localStorage.setItem('access_token', tokenData.access_token)
      localStorage.setItem('refresh_token', tokenData.refresh_token)
      syncPermissions(tokenData.user, tokenData.permissions)
      return true
    } catch {
      return false
    }
  }

  /** 获取当前用户信息（用于页面刷新后恢复） */
  async function fetchCurrentUser(): Promise<void> {
    if (!accessToken.value) return
    try {
      user.value = await authApi.getCurrentUser()
      syncPermissions(user.value)
    } catch {
      logout()
    }
  }

  /** 初始化登录态，确保页面渲染前用户和权限已恢复 */
  async function initializeAuth(): Promise<void> {
    if (initialized.value) return
    if (initializing) {
      await initializing
      return
    }

    initializing = (async () => {
      if (!accessToken.value) {
        const permStore = usePermissionStore()
        permStore.clear()
        initialized.value = true
        return
      }

      await fetchCurrentUser()
      initialized.value = true
    })()

    try {
      await initializing
    } finally {
      initializing = null
    }
  }

  /** 退出登录 */
  function logout(): void {
    accessToken.value = null
    refreshJwt.value = null
    user.value = null
    initialized.value = true
    localStorage.removeItem('access_token')
    localStorage.removeItem('refresh_token')
    const permStore = usePermissionStore()
    permStore.clear()
  }

  return {
    accessToken,
    refreshJwt,
    user,
    initialized,
    isAuthenticated,
    login,
    refreshAccessToken,
    fetchCurrentUser,
    initializeAuth,
    logout,
  }
})
