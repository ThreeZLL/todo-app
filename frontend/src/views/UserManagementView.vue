<script setup lang="ts">
/** 用户管理页面 */

import { onMounted, ref, computed, watch } from 'vue'
import * as userApi from '@/api/userManage'
import * as roleApi from '@/api/role'
import * as orgApi from '@/api/organization'
import type { UserManageItem, RoleItem, OrgTreeNode, RoleBrief } from '@/types/rbac'
import { useAuthStore } from '@/stores/auth'
import { usePermissionStore } from '@/stores/permission'

const authStore = useAuthStore()
const permStore = usePermissionStore()
const canManage = computed(() => permStore.hasPermission('user:manage') || permStore.isAdmin)
const canCreate = computed(() => permStore.hasPermission('user:create') || permStore.isAdmin)
const canResetPwd = computed(
  () => permStore.hasPermission('user:reset_password') || permStore.isAdmin,
)
const canAssignRole = computed(
  () => permStore.hasPermission('user:assign_role') || permStore.isAdmin,
)

// ===== 列表数据 =====
const users = ref<UserManageItem[]>([])
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(20)
const totalPages = ref(0)
const loading = ref(false)

// 搜索/筛选
const keyword = ref('')
const filterOrgId = ref<number | null>(null)
const filterStatus = ref<boolean | null>(null)

// 下拉数据
const roles = ref<RoleItem[]>([])
const orgTree = ref<OrgTreeNode[]>([])

// ===== 弹窗 =====
const showEditModal = ref(false)
const editMode = ref<'create' | 'edit'>('create')
const editingId = ref<number | null>(null)
const editForm = ref({
  username: '',
  password: '',
  real_name: '',
  phone: '',
  org_id: null as number | null,
  role_ids: [] as number[],
})

const showResetModal = ref(false)
const resetTarget = ref<UserManageItem | null>(null)
const resetPassword = ref('')
const resetPasswordConfirm = ref('')

const showRoleModal = ref(false)
const roleAssignTarget = ref<UserManageItem | null>(null)
const roleAssignIds = ref<number[]>([])

// ===== 计算属性 =====
const flattenedOrgs = computed(() => {
  const result: { id: number; name: string; type: string }[] = []
  for (const company of orgTree.value) {
    result.push({ id: company.id, name: company.name, type: 'company' })
    for (const dept of company.children) {
      result.push({ id: dept.id, name: `${company.name} / ${dept.name}`, type: 'department' })
    }
  }
  return result
})

// ===== 方法 =====
async function loadUsers() {
  loading.value = true
  try {
    const data = await userApi.getUsers({
      page: currentPage.value,
      size: pageSize.value,
      keyword: keyword.value || undefined,
      org_id: filterOrgId.value ?? undefined,
      is_active: filterStatus.value ?? undefined,
    })
    users.value = data.items
    total.value = data.total
    totalPages.value = data.pages
  } catch (error) {
    console.error('加载用户列表失败:', error)
  } finally {
    loading.value = false
  }
}

async function loadDropdownData() {
  try {
    const [roleData, orgData] = await Promise.all([
      roleApi.getRoles(),
      orgApi.getOrgTree(),
    ])
    roles.value = roleData
    orgTree.value = orgData
  } catch (error) {
    console.error('加载下拉数据失败:', error)
  }
}

function handleSearch() {
  currentPage.value = 1
  loadUsers()
}

function handlePageChange(page: number) {
  currentPage.value = page
  loadUsers()
}

// 创建/编辑
function openCreateModal() {
  editMode.value = 'create'
  editingId.value = null
  editForm.value = {
    username: '',
    password: '',
    real_name: '',
    phone: '',
    org_id: null,
    role_ids: [],
  }
  showEditModal.value = true
}

function openEditModal(user: UserManageItem) {
  editMode.value = 'edit'
  editingId.value = user.id
  editForm.value = {
    username: user.username,
    password: '',
    real_name: user.real_name || '',
    phone: user.phone || '',
    org_id: user.org_id,
    role_ids: [],
  }
  showEditModal.value = true
}

async function handleSaveUser() {
  if (!editForm.value.username.trim()) {
    alert('用户名不能为空')
    return
  }
  if (editMode.value === 'create' && !editForm.value.password.trim()) {
    alert('密码不能为空')
    return
  }
  try {
    if (editMode.value === 'create') {
      await userApi.createUser({
        username: editForm.value.username,
        password: editForm.value.password,
        real_name: editForm.value.real_name || undefined,
        phone: editForm.value.phone || undefined,
        org_id: editForm.value.org_id ?? undefined,
        role_ids: editForm.value.role_ids,
      })
    } else if (editingId.value) {
      await userApi.updateUser(editingId.value, {
        username: editForm.value.username.trim(),
        real_name: editForm.value.real_name || undefined,
        phone: editForm.value.phone || undefined,
        org_id: editForm.value.org_id ?? undefined,
      })
    }
    showEditModal.value = false
    if (editingId.value === authStore.user?.id) {
      await authStore.fetchCurrentUser()
    }
    await loadUsers()
  } catch (error) {
    console.error('保存用户失败:', error)
  }
}

// 状态切换
async function handleToggleStatus(user: UserManageItem) {
  try {
    await userApi.updateUserStatus(user.id, !user.is_active)
    await loadUsers()
  } catch (error) {
    console.error('更新状态失败:', error)
  }
}

// 删除
async function handleDelete(user: UserManageItem) {
  if (!confirm(`确定要删除用户"${user.username}"吗？`)) return
  try {
    await userApi.deleteUser(user.id)
    await loadUsers()
  } catch (error) {
    console.error('删除用户失败:', error)
  }
}

// 重置密码
function openResetModal(user: UserManageItem) {
  resetTarget.value = user
  resetPassword.value = ''
  resetPasswordConfirm.value = ''
  showResetModal.value = true
}

async function handleResetPassword() {
  if (!resetTarget.value) return
  if (!resetPassword.value || resetPassword.value.length < 6) {
    alert('密码至少 6 位')
    return
  }
  if (resetPassword.value !== resetPasswordConfirm.value) {
    alert('两次输入的密码不一致')
    return
  }
  try {
    await userApi.resetPassword(resetTarget.value.id, resetPassword.value)
    showResetModal.value = false
    alert('密码重置成功')
  } catch (error) {
    console.error('重置密码失败:', error)
  }
}

// 分配角色
function openRoleModal(user: UserManageItem) {
  roleAssignTarget.value = user
  roleAssignIds.value = user.roles.map((r: RoleBrief) => r.id)
  showRoleModal.value = true
}

async function handleAssignRoles() {
  if (!roleAssignTarget.value) return
  try {
    await userApi.assignUserRoles(roleAssignTarget.value.id, roleAssignIds.value)
    showRoleModal.value = false
    await loadUsers()
  } catch (error) {
    console.error('分配角色失败:', error)
  }
}

function toggleRoleId(id: number) {
  const idx = roleAssignIds.value.indexOf(id)
  if (idx >= 0) {
    roleAssignIds.value.splice(idx, 1)
  } else {
    roleAssignIds.value.push(id)
  }
}

// 格式化日期
function formatDate(dateStr: string): string {
  return new Date(dateStr).toLocaleDateString('zh-CN')
}

// ===== 生命周期 =====
onMounted(() => {
  loadUsers()
  loadDropdownData()
})

// 搜索防抖
let searchTimer: ReturnType<typeof setTimeout> | null = null
watch(keyword, () => {
  if (searchTimer) clearTimeout(searchTimer)
  searchTimer = setTimeout(() => {
    handleSearch()
  }, 300)
})
</script>

<template>
  <div class="ui-page ui-rollout user-management">
    <div class="user-header ui-page-header">
      <h2>用户管理</h2>
      <button type="button" v-if="canCreate" class="btn-primary ui-button ui-button-primary" @click="openCreateModal">
        创建用户
      </button>
    </div>

    <!-- 搜索/筛选 -->
    <div class="filter-bar ui-toolbar">
      <input
        v-model="keyword"
        class="ui-field search-input"
        type="text"
        placeholder="搜索用户名/姓名/手机号"
      />
      <select v-model="filterOrgId" class="ui-field filter-select" @change="handleSearch">
        <option :value="null">全部机构</option>
        <option v-for="org in flattenedOrgs" :key="org.id" :value="org.id">
          {{ org.name }}
        </option>
      </select>
      <select v-model="filterStatus" class="ui-field filter-select" @change="handleSearch">
        <option :value="null">全部状态</option>
        <option :value="true">正常</option>
        <option :value="false">封存</option>
      </select>
    </div>

    <!-- 用户列表 -->
    <div class="table-container ui-table-scroll">
      <table class="data-table ui-data-table">
        <thead>
          <tr>
            <th>用户名</th>
            <th>姓名</th>
            <th>手机号</th>
            <th>所属机构</th>
            <th>角色</th>
            <th>状态</th>
            <th>创建时间</th>
            <th v-if="canManage || canResetPwd || canAssignRole">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-if="loading">
            <td :colspan="8" class="loading-cell">加载中...</td>
          </tr>
          <tr v-else-if="users.length === 0">
            <td :colspan="8" class="empty-cell">暂无用户数据</td>
          </tr>
          <tr v-for="user in users" :key="user.id">
            <td>{{ user.username }}</td>
            <td>{{ user.real_name || '-' }}</td>
            <td>{{ user.phone || '-' }}</td>
            <td>{{ user.org_name || '-' }}</td>
            <td>
              <span v-if="user.roles.length === 0" class="text-muted">-</span>
              <span v-else class="role-tags">
                <span v-for="role in user.roles" :key="role.id" class="role-tag">
                  {{ role.name }}
                </span>
              </span>
            </td>
            <td>
              <span class="status-badge" :class="{ active: user.is_active }">
                {{ user.is_active ? '正常' : '封存' }}
              </span>
            </td>
            <td class="text-muted">{{ formatDate(user.created_at) }}</td>
            <td v-if="canManage || canResetPwd || canAssignRole" class="actions-cell">
              <button type="button" v-if="canManage" class="action-btn" @click="openEditModal(user)">编辑</button>
              <button type="button" v-if="canResetPwd" class="action-btn" @click="openResetModal(user)">重置密码</button>
              <button type="button"
                v-if="canAssignRole"
                class="action-btn"
                :disabled="user.is_admin"
                @click="openRoleModal(user)"
              >分配角色</button>
              <button type="button"
                v-if="canManage"
                class="action-btn"
                :disabled="user.id === authStore.user?.id || (user.is_admin && user.is_active)"
                @click="handleToggleStatus(user)"
              >
                {{ user.is_active ? '封存' : '启用' }}
              </button>
              <button type="button"
                v-if="canManage"
                class="action-btn danger"
                :disabled="user.id === authStore.user?.id || user.is_admin"
                @click="handleDelete(user)"
              >删除</button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- 分页 -->
    <div v-if="totalPages > 1" class="pagination">
      <button type="button"
        class="page-btn ui-button"
        :disabled="currentPage <= 1"
        @click="handlePageChange(currentPage - 1)"
      >上一页</button>
      <span class="page-info">{{ currentPage }} / {{ totalPages }}</span>
      <button type="button"
        class="page-btn ui-button"
        :disabled="currentPage >= totalPages"
        @click="handlePageChange(currentPage + 1)"
      >下一页</button>
    </div>

    <!-- 创建/编辑弹窗 -->
    <div v-if="showEditModal" class="modal-backdrop" @mousedown.self="showEditModal = false">
      <div class="modal-content ui-dialog">
        <h3>{{ editMode === 'create' ? '创建用户' : '编辑用户' }}</h3>
        <div class="form-group">
          <label>用户名</label>
          <input class="ui-field"
            v-model="editForm.username"
            type="text"
            autocomplete="off"
            placeholder="请输入用户名"
          />
        </div>
        <div v-if="editMode === 'create'" class="form-group">
          <label>密码</label>
          <input class="ui-field" v-model="editForm.password" type="password" autocomplete="new-password" placeholder="至少 6 位" />
        </div>
        <div class="form-group">
          <label>姓名</label>
          <input class="ui-field" v-model="editForm.real_name" type="text" placeholder="请输入姓名" />
        </div>
        <div class="form-group">
          <label>手机号</label>
          <input class="ui-field" v-model="editForm.phone" type="text" placeholder="请输入手机号" />
        </div>
        <div class="form-group">
          <label>所属机构</label>
          <select class="ui-field" v-model="editForm.org_id">
            <option :value="null">无</option>
            <option v-for="org in flattenedOrgs" :key="org.id" :value="org.id">
              {{ org.name }}
            </option>
          </select>
        </div>
        <div v-if="editMode === 'create'" class="form-group">
          <label>角色</label>
          <div class="checkbox-group">
            <label
              v-for="role in roles.filter((r) => r.is_active)"
              :key="role.id"
              class="checkbox-item"
            >
              <input
                type="checkbox"
                :value="role.id"
                v-model="editForm.role_ids"
              />
              {{ role.name }}
            </label>
          </div>
        </div>
        <div class="modal-actions">
          <button type="button" class="btn-secondary ui-button" @click="showEditModal = false">取消</button>
          <button type="button" class="btn-primary ui-button ui-button-primary" @click="handleSaveUser">保存</button>
        </div>
      </div>
    </div>

    <!-- 重置密码弹窗 -->
    <div v-if="showResetModal" class="modal-backdrop" @mousedown.self="showResetModal = false">
      <div class="modal-content ui-dialog">
        <h3>重置密码</h3>
        <p class="modal-hint">正在为用户 <strong>{{ resetTarget?.username }}</strong> 重置密码</p>
        <div class="form-group">
          <label>新密码</label>
          <input class="ui-field" v-model="resetPassword" type="password" autocomplete="new-password" placeholder="至少 6 位" />
        </div>
        <div class="form-group">
          <label>确认密码</label>
          <input class="ui-field" v-model="resetPasswordConfirm" type="password" autocomplete="new-password" placeholder="再次输入新密码" />
        </div>
        <div class="modal-actions">
          <button type="button" class="btn-secondary ui-button" @click="showResetModal = false">取消</button>
          <button type="button" class="btn-primary ui-button ui-button-primary" @click="handleResetPassword">确认重置</button>
        </div>
      </div>
    </div>

    <!-- 分配角色弹窗 -->
    <div v-if="showRoleModal" class="modal-backdrop" @mousedown.self="showRoleModal = false">
      <div class="modal-content ui-dialog">
        <h3>分配角色</h3>
        <p class="modal-hint">为用户 <strong>{{ roleAssignTarget?.username }}</strong> 分配角色</p>
        <div class="checkbox-group">
          <label
            v-for="role in roles.filter((r) => r.is_active)"
            :key="role.id"
            class="checkbox-item"
          >
            <input
              type="checkbox"
              :checked="roleAssignIds.includes(role.id)"
              @change="toggleRoleId(role.id)"
            />
            {{ role.name }}
            <span v-if="role.description" class="text-muted text-small">{{ role.description }}</span>
          </label>
        </div>
        <div class="modal-actions">
          <button type="button" class="btn-secondary ui-button" @click="showRoleModal = false">取消</button>
          <button type="button" class="btn-primary ui-button ui-button-primary" @click="handleAssignRoles">保存</button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.user-management {
  display: flex;
  flex-direction: column;
  height: 100%;
}

.user-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}

.user-header h2 {
  font-size: 20px;
  color: var(--gray-800);
  margin: 0;
  font-weight: 700;
}

/* 筛选栏 */
.filter-bar {
  display: flex;
  gap: 12px;
  margin-bottom: 16px;
}

.search-input {
  flex: 1;
  max-width: 300px;
  padding: 8px 12px;
  border: 1px solid var(--gray-200);
  border-radius: var(--radius-md);
  font-size: 14px;
  transition: border-color 0.15s;
}

.search-input:focus {
  outline: none;
  border-color: var(--primary-400);
  box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.1);
}

.filter-select {
  padding: 8px 12px;
  border: 1px solid var(--gray-200);
  border-radius: var(--radius-md);
  font-size: 14px;
  background: #fff;
  cursor: pointer;
  min-width: 120px;
}

.filter-select:focus {
  outline: none;
  border-color: var(--primary-400);
}

/* 表格 */
.table-container {
  background: #fff;
  border: 1px solid var(--gray-200);
  border-radius: var(--radius-lg);
  overflow: hidden;
  flex: 1;
  overflow-y: auto;
}

.data-table {
  width: 100%;
  border-collapse: collapse;
}

.data-table th {
  background: var(--gray-50);
  padding: 12px 16px;
  text-align: left;
  font-size: 13px;
  font-weight: 600;
  color: var(--gray-600);
  border-bottom: 1px solid var(--gray-200);
  white-space: nowrap;
  position: sticky;
  top: 0;
  z-index: 1;
}

.data-table td {
  padding: 10px 16px;
  font-size: 14px;
  color: var(--gray-800);
  border-bottom: 1px solid var(--gray-100);
}

.data-table tbody tr:last-child td {
  border-bottom: none;
}

.data-table tbody tr:hover {
  background: var(--gray-50);
}

.loading-cell,
.empty-cell {
  text-align: center;
  color: var(--gray-400);
  padding: 40px 0;
}

.text-muted {
  color: var(--gray-400);
}

.text-small {
  font-size: 12px;
  margin-left: 4px;
}

.role-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.role-tag {
  background: var(--primary-50);
  color: var(--primary-700);
  padding: 2px 8px;
  border-radius: var(--radius-sm);
  font-size: 12px;
}

.status-badge {
  font-size: 12px;
  padding: 2px 8px;
  border-radius: var(--radius-sm);
  font-weight: 500;
}

.status-badge.active {
  background: #dcfce7;
  color: #16a34a;
}

.status-badge:not(.active) {
  background: #fef3c7;
  color: #d97706;
}

.actions-cell {
  display: flex;
  gap: 4px;
  white-space: nowrap;
}

.action-btn {
  background: none;
  border: none;
  color: var(--primary-600);
  cursor: pointer;
  font-size: 13px;
  padding: 2px 4px;
  transition: color 0.15s;
}

.action-btn:hover {
  color: var(--primary-700);
  text-decoration: underline;
}

.action-btn.danger {
  color: #dc2626;
}

.action-btn:disabled {
  color: var(--gray-300);
  cursor: not-allowed;
}

/* 分页 */
.pagination {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  padding: 16px 0;
}

.page-btn {
  padding: 6px 14px;
  border: 1px solid var(--gray-200);
  border-radius: var(--radius-md);
  background: #fff;
  color: var(--gray-700);
  cursor: pointer;
  font-size: 13px;
  transition: all 0.15s;
}

.page-btn:hover:not(:disabled) {
  border-color: var(--primary-400);
  color: var(--primary-600);
}

.page-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.page-info {
  font-size: 14px;
  color: var(--gray-600);
}

/* 按钮 */
.btn-primary,
.btn-secondary {
  padding: 7px 16px;
  border-radius: var(--radius-md);
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  border: none;
  transition: all 0.15s;
}

.btn-primary {
  background: linear-gradient(135deg, var(--primary-500), var(--primary-600));
  color: #fff;
  box-shadow: 0 2px 6px rgba(59, 130, 246, 0.2);
}

.btn-primary:hover {
  box-shadow: 0 4px 12px rgba(59, 130, 246, 0.3);
  transform: translateY(-1px);
}

.btn-secondary {
  background: var(--gray-100);
  color: var(--gray-700);
}

.btn-secondary:hover {
  background: var(--gray-200);
}

/* 弹窗 */
.modal-backdrop {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.3);
 
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
}

.modal-content {
  background: #fff;
  border-radius: var(--radius-lg);
  padding: 28px;
  width: 460px;
  max-width: 90vw;
  max-height: 85vh;
  overflow-y: auto;
  box-shadow: 0 10px 40px rgba(0, 0, 0, 0.15);
}

.modal-content h3 {
  font-size: 18px;
  color: var(--gray-800);
  margin: 0 0 20px;
  font-weight: 600;
}

.modal-hint {
  font-size: 14px;
  color: var(--gray-500);
  margin: 0 0 20px;
}

.form-group {
  margin-bottom: 16px;
}

.form-group label {
  display: block;
  margin-bottom: 6px;
  font-size: 13px;
  color: var(--gray-600);
  font-weight: 500;
}

.form-group input[type='text'],
.form-group input[type='password'],
.form-group select,
.form-group textarea {
  width: 100%;
  padding: 8px 12px;
  border: 1px solid var(--gray-200);
  border-radius: var(--radius-md);
  font-size: 14px;
  transition: border-color 0.15s;
  box-sizing: border-box;
  font-family: inherit;
}

.form-group input:focus,
.form-group select:focus,
.form-group textarea:focus {
  outline: none;
  border-color: var(--primary-400);
  box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.1);
}

.form-group input:disabled {
  background: var(--gray-50);
  color: var(--gray-400);
  cursor: not-allowed;
}

.checkbox-group {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.checkbox-item {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  color: var(--gray-700);
  cursor: pointer;
}

.checkbox-item input[type='checkbox'] {
  cursor: pointer;
}

.modal-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 24px;
}
</style>
