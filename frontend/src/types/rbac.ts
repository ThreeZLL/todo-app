// RBAC 权限管理系统类型定义

/** 机构类型 */
export type OrgType = 'company' | 'department'

/** 权限类型 */
export type PermissionType = 'menu' | 'button'

/** 机构（简要） */
export interface OrgBrief {
  id: number
  name: string
  sort_order: number
  is_active: boolean
}

/** 机构树节点 */
export interface OrgTreeNode {
  id: number
  name: string
  type: OrgType
  parent_id: number | null
  sort_order: number
  is_active: boolean
  children: OrgBrief[]
}

/** 创建机构请求 */
export interface OrgCreate {
  name: string
  type: OrgType
  parent_id: number | null
  sort_order: number
}

/** 更新机构请求 */
export interface OrgUpdate {
  name?: string
  sort_order?: number
  is_active?: boolean
}

/** 权限树节点 */
export interface PermissionTreeNode {
  id: number
  name: string
  code: string
  type: PermissionType
  parent_id: number | null
  sort_order: number
  children: PermissionTreeNode[]
}

/** 角色简要信息 */
export interface RoleBrief {
  id: number
  name: string
  code: string
}

/** 角色信息 */
export interface RoleItem {
  id: number
  name: string
  code: string
  description: string | null
  is_active: boolean
  sort_order: number
  created_at: string
  user_count: number
}

/** 创建角色请求 */
export interface RoleCreate {
  name: string
  code: string
  description?: string
  sort_order: number
}

/** 更新角色请求 */
export interface RoleUpdate {
  name?: string
  description?: string
  is_active?: boolean
  sort_order?: number
}

/** 用户管理信息 */
export interface UserManageItem {
  id: number
  username: string
  real_name: string | null
  phone: string | null
  org_id: number | null
  org_name: string | null
  is_active: boolean
  is_admin: boolean
  roles: RoleBrief[]
  created_at: string
}

/** 分页用户列表响应 */
export interface PaginatedUsers {
  items: UserManageItem[]
  total: number
  page: number
  size: number
  pages: number
}

/** 创建用户请求 */
export interface UserCreate {
  username: string
  password: string
  real_name?: string
  phone?: string
  org_id?: number
  role_ids: number[]
}

/** 更新用户请求 */
export interface UserUpdate {
  username?: string
  real_name?: string
  phone?: string
  org_id?: number
}
