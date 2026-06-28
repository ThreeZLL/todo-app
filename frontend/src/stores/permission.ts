// 权限管理 Store

import { computed, ref } from 'vue'
import { defineStore } from 'pinia'

export const usePermissionStore = defineStore('permission', () => {
  // ===== State =====
  const permissions = ref<string[]>([])

  // ===== Getters =====
  /** 是否有指定权限（*通配符表示全部权限） */
  function hasPermission(code: string): boolean {
    return permissions.value.includes('*') || permissions.value.includes(code)
  }

  /** 是否有任意一个权限（*通配符表示全部权限） */
  function hasAnyPermission(codes: string[]): boolean {
    return permissions.value.includes('*') || codes.some((code) => permissions.value.includes(code))
  }

  /** 是否有全部权限 */
  function hasAllPermissions(codes: string[]): boolean {
    return codes.every((code) => permissions.value.includes(code))
  }

  /** 是否为管理员（拥有*通配符权限） */
  const isAdmin = computed(() => permissions.value.includes('*'))

  // ===== Actions =====
  /** 设置权限列表 */
  function setPermissions(perms: string[]): void {
    permissions.value = perms
  }

  /** 清空权限 */
  function clear(): void {
    permissions.value = []
  }

  return {
    permissions,
    hasPermission,
    hasAnyPermission,
    hasAllPermissions,
    isAdmin,
    setPermissions,
    clear,
  }
})
