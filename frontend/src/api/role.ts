// 角色管理 API 请求封装

import http from './http'
import type { RoleCreate, RoleItem, RoleUpdate } from '@/types/rbac'

/** 获取角色列表 */
export async function getRoles(): Promise<RoleItem[]> {
  const response = await http.get<RoleItem[]>('/roles/')
  return response.data
}

/** 创建角色 */
export async function createRole(data: RoleCreate): Promise<RoleItem> {
  const response = await http.post<RoleItem>('/roles/', data)
  return response.data
}

/** 更新角色 */
export async function updateRole(id: number, data: RoleUpdate): Promise<RoleItem> {
  const response = await http.put<RoleItem>(`/roles/${id}`, data)
  return response.data
}

/** 删除角色 */
export async function deleteRole(id: number): Promise<void> {
  await http.delete(`/roles/${id}`)
}

/** 获取角色已分配的权限 ID 列表 */
export async function getRolePermissions(roleId: number): Promise<number[]> {
  const response = await http.get<number[]>(`/roles/${roleId}/permissions`)
  return response.data
}

/** 分配角色权限（全量覆盖） */
export async function assignRolePermissions(
  roleId: number,
  permissionIds: number[],
): Promise<void> {
  await http.put(`/roles/${roleId}/permissions`, { permission_ids: permissionIds })
}
