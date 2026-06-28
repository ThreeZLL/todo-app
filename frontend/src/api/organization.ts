// 机构管理 API 请求封装

import http from './http'
import type { OrgCreate, OrgTreeNode, OrgUpdate } from '@/types/rbac'

/** 获取机构树 */
export async function getOrgTree(): Promise<OrgTreeNode[]> {
  const response = await http.get<OrgTreeNode[]>('/organizations/')
  return response.data
}

/** 获取所有机构（扁平列表） */
export async function getAllOrgs(): Promise<OrgTreeNode[]> {
  const response = await http.get<OrgTreeNode[]>('/organizations/all')
  return response.data
}

/** 创建机构 */
export async function createOrg(data: OrgCreate): Promise<OrgTreeNode> {
  const response = await http.post<OrgTreeNode>('/organizations/', data)
  return response.data
}

/** 更新机构 */
export async function updateOrg(id: number, data: OrgUpdate): Promise<OrgTreeNode> {
  const response = await http.put<OrgTreeNode>(`/organizations/${id}`, data)
  return response.data
}

/** 删除机构 */
export async function deleteOrg(id: number): Promise<void> {
  await http.delete(`/organizations/${id}`)
}
