// 认证状态管理 Store

import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import * as authApi from '@/api/auth'
import type { UserInfo } from '@/api/auth'
import { setAccessToken } from '@/api/session'
import { usePermissionStore } from '@/stores/permission'

export const useAuthStore = defineStore('auth', () => {
  const accessToken = ref<string | null>(null)
  const user = ref<UserInfo | null>(null)
  const initialized = ref(false)
  let initializing: Promise<void> | null = null

  const isAuthenticated = computed(() => !!accessToken.value)

  function syncPermissions(currentUser: UserInfo, permissions?: string[]): void {
    const permStore = usePermissionStore()
    const perms = [...(permissions || currentUser.permissions || [])]
    if (currentUser.is_admin && !perms.includes('*')) {
      perms.push('*')
    }
    permStore.setPermissions(perms)
  }

  function clearLocalAuth(): void {
    accessToken.value = null
    setAccessToken(null)
    user.value = null
    const permStore = usePermissionStore()
    permStore.clear()
  }

  async function login(
    username: string,
    password: string,
    captchaId: string,
    captchaText: string,
  ): Promise<void> {
    const tokenData = await authApi.login(username, password, captchaId, captchaText)
    accessToken.value = tokenData.access_token
    setAccessToken(tokenData.access_token)
    user.value = tokenData.user
    initialized.value = true
    syncPermissions(tokenData.user, tokenData.permissions)
  }

  async function refreshAccessToken(): Promise<boolean> {
    try {
      const tokenData = await authApi.refreshToken()
      accessToken.value = tokenData.access_token
      setAccessToken(tokenData.access_token)
      user.value = tokenData.user
      initialized.value = true
      syncPermissions(tokenData.user, tokenData.permissions)
      return true
    } catch {
      clearLocalAuth()
      return false
    }
  }

  async function fetchCurrentUser(): Promise<void> {
    if (!accessToken.value) return
    try {
      user.value = await authApi.getCurrentUser()
      syncPermissions(user.value)
    } catch {
      logout()
    }
  }

  async function initializeAuth(): Promise<void> {
    if (initialized.value) return
    if (initializing) {
      await initializing
      return
    }

    initializing = (async () => {
      if (!accessToken.value) {
        const refreshed = await refreshAccessToken()
        if (!refreshed) {
          initialized.value = true
          return
        }
      }

      // 刷新响应已包含用户和权限，仅在已有令牌但缺少用户信息时补查。
      if (!user.value) {
        await fetchCurrentUser()
      }
      initialized.value = true
    })()

    try {
      await initializing
    } finally {
      initializing = null
    }
  }

  function logout(): void {
    clearLocalAuth()
    initialized.value = true
    void authApi.logout().catch(() => undefined)
  }

  return {
    accessToken,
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
