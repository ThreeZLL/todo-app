// 权限管理 API 请求封装

import http from './http'
import type { PermissionTreeNode } from '@/types/rbac'

/** 获取权限树 */
export async function getPermissionTree(): Promise<PermissionTreeNode[]> {
  const response = await http.get<PermissionTreeNode[]>('/permissions/tree')
  return response.data
}
