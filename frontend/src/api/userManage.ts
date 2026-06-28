// 用户管理 API 请求封装

import http from './http'
import type { PaginatedUsers, UserCreate, UserManageItem, UserUpdate } from '@/types/rbac'

/** 获取用户列表（分页） */
export async function getUsers(params: {
  page?: number
  size?: number
  keyword?: string
  org_id?: number
  is_active?: boolean
}): Promise<PaginatedUsers> {
  const response = await http.get<PaginatedUsers>('/users/', { params })
  return response.data
}

/** 创建用户 */
export async function createUser(data: UserCreate): Promise<UserManageItem> {
  const response = await http.post<UserManageItem>('/users/', data)
  return response.data
}

/** 更新用户信息 */
export async function updateUser(id: number, data: UserUpdate): Promise<UserManageItem> {
  const response = await http.put<UserManageItem>(`/users/${id}`, data)
  return response.data
}

/** 更新用户状态（启用/封存） */
export async function updateUserStatus(id: number, isActive: boolean): Promise<UserManageItem> {
  const response = await http.put<UserManageItem>(`/users/${id}/status`, {
    is_active: isActive,
  })
  return response.data
}

/** 重置用户密码 */
export async function resetPassword(id: number, newPassword: string): Promise<void> {
  await http.put(`/users/${id}/reset-password`, { new_password: newPassword })
}

/** 分配用户角色 */
export async function assignUserRoles(id: number, roleIds: number[]): Promise<UserManageItem> {
  const response = await http.put<UserManageItem>(`/users/${id}/roles`, {
    role_ids: roleIds,
  })
  return response.data
}

/** 删除用户 */
export async function deleteUser(id: number): Promise<void> {
  await http.delete(`/users/${id}`)
}
