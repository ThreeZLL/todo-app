<script setup lang="ts">
/** 角色管理页面 */

import { onMounted, ref, computed } from 'vue'
import * as roleApi from '@/api/role'
import * as permApi from '@/api/permission'
import type { RoleItem, RoleCreate, PermissionTreeNode } from '@/types/rbac'
import { usePermissionStore } from '@/stores/permission'

const permStore = usePermissionStore()
const canManage = computed(() => permStore.hasPermission('role:manage') || permStore.isAdmin)
const canAssignPerm = computed(
  () => permStore.hasPermission('role:assign_permission') || permStore.isAdmin,
)

// ===== 数据 =====
const roles = ref<RoleItem[]>([])
const loading = ref(false)

// ===== 编辑弹窗 =====
const showEditModal = ref(false)
const editMode = ref<'create' | 'edit'>('create')
const editForm = ref<RoleCreate>({
  name: '',
  code: '',
  description: '',
  sort_order: 0,
})
const editingId = ref<number | null>(null)

// ===== 权限分配弹窗 =====
const showPermModal = ref(false)
const permTree = ref<PermissionTreeNode[]>([])
const checkedPermIds = ref<Set<number>>(new Set())
const assigningRoleId = ref<number | null>(null)

const permissionDescriptions: Record<string, string> = {
  'todo:view': '进入任务管理页面。',
  'todo:add': '创建新的待实施任务。',
  'todo:edit': '调整任务状态、日期和基础信息。',
  'todo:edit_text': '修改任务标题。',
  'todo:delete': '删除任务并放入回收站。',
  'todo:view_dept': '查看和管理本部门任务。',
  'todo:manage_assignees': '调整本部门任务负责人。',
  'weekly:view': '查看周报和进度汇总。',
  'user:manage': '查看和编辑用户资料。',
  'user:create': '新建用户账号。',
  'user:reset_password': '为用户重置密码。',
  'user:assign_role': '调整用户角色。',
  'role:manage': '新增、编辑、删除角色。',
  'role:assign_permission': '为角色分配权限。',
  'org:manage': '维护公司和部门结构。',
}
function permissionDescription(code: string): string {
  return permissionDescriptions[code] || '控制该功能入口或按钮的可见与可操作范围。'
}

// ===== 方法 =====
async function loadRoles() {
  loading.value = true
  try {
    roles.value = await roleApi.getRoles()
  } catch (error) {
    console.error('加载角色列表失败:', error)
  } finally {
    loading.value = false
  }
}

function openCreateModal() {
  editMode.value = 'create'
  editingId.value = null
  editForm.value = { name: '', code: '', description: '', sort_order: 0 }
  showEditModal.value = true
}

function openEditModal(role: RoleItem) {
  editMode.value = 'edit'
  editingId.value = role.id
  editForm.value = {
    name: role.name,
    code: role.code,
    description: role.description || '',
    sort_order: role.sort_order,
  }
  showEditModal.value = true
}

async function handleSaveRole() {
  if (!editForm.value.name.trim() || !editForm.value.code.trim()) {
    alert('角色名称和编码不能为空')
    return
  }
  try {
    if (editMode.value === 'create') {
      await roleApi.createRole(editForm.value)
    } else if (editingId.value) {
      await roleApi.updateRole(editingId.value, {
        name: editForm.value.name,
        description: editForm.value.description,
        sort_order: editForm.value.sort_order,
      })
    }
    showEditModal.value = false
    await loadRoles()
  } catch (error) {
    console.error('保存角色失败:', error)
  }
}

async function handleToggleStatus(role: RoleItem) {
  try {
    await roleApi.updateRole(role.id, { is_active: !role.is_active })
    await loadRoles()
  } catch (error) {
    console.error('更新状态失败:', error)
  }
}

async function handleDelete(role: RoleItem) {
  if (!confirm(`确定要删除角色"${role.name}"吗？`)) return
  try {
    await roleApi.deleteRole(role.id)
    await loadRoles()
  } catch (error) {
    console.error('删除角色失败:', error)
  }
}

// ===== 权限分配 =====
async function openPermModal(role: RoleItem) {
  assigningRoleId.value = role.id
  showPermModal.value = true
  try {
    const [tree, permIds] = await Promise.all([
      permApi.getPermissionTree(),
      roleApi.getRolePermissions(role.id),
    ])
    permTree.value = tree
    checkedPermIds.value = new Set(permIds)
  } catch (error) {
    console.error('加载权限数据失败:', error)
  }
}

function togglePermission(id: number) {
  if (checkedPermIds.value.has(id)) {
    checkedPermIds.value.delete(id)
  } else {
    checkedPermIds.value.add(id)
  }
}

function toggleMenuAll(node: PermissionTreeNode) {
  const allIds = [node.id, ...node.children.map((c) => c.id)]
  const allChecked = allIds.every((id) => checkedPermIds.value.has(id))
  if (allChecked) {
    allIds.forEach((id) => checkedPermIds.value.delete(id))
  } else {
    allIds.forEach((id) => checkedPermIds.value.add(id))
  }
}

function isMenuChecked(node: PermissionTreeNode): boolean {
  return checkedPermIds.value.has(node.id)
}

function isMenuPartial(node: PermissionTreeNode): boolean {
  return (
    !isMenuChecked(node) && node.children.some((c) => checkedPermIds.value.has(c.id))
  )
}

function isMenuAllChecked(node: PermissionTreeNode): boolean {
  return [node.id, ...node.children.map((c) => c.id)].every((id) =>
    checkedPermIds.value.has(id),
  )
}

async function handleSavePermissions() {
  if (!assigningRoleId.value) return
  try {
    await roleApi.assignRolePermissions(assigningRoleId.value, [
      ...checkedPermIds.value,
    ])
    showPermModal.value = false
    await loadRoles()
  } catch (error) {
    console.error('保存权限失败:', error)
  }
}

// ===== 生命周期 =====
onMounted(() => {
  loadRoles()
})
</script>

<template>
  <div class="ui-page ui-rollout role-management">
    <div class="role-header ui-page-header">
      <h2>角色管理</h2>
      <button type="button" v-if="canManage" class="btn-primary ui-button ui-button-primary" @click="openCreateModal">
        新增角色
      </button>
    </div>

    <!-- 角色列表 -->
    <div class="table-container ui-table-scroll">
      <table class="data-table ui-data-table">
        <thead>
          <tr>
            <th>角色名称</th>
            <th>编码</th>
            <th>描述</th>
            <th>用户数</th>
            <th>状态</th>
            <th v-if="canManage || canAssignPerm">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-if="loading">
            <td :colspan="6" class="loading-cell">加载中...</td>
          </tr>
          <tr v-else-if="roles.length === 0">
            <td :colspan="6" class="empty-cell">暂无角色数据</td>
          </tr>
          <tr v-for="role in roles" :key="role.id">
            <td>
              {{ role.name }}
              <span v-if="role.code === 'admin'" class="system-badge">系统内置</span>
            </td>
            <td><code class="code-tag">{{ role.code }}</code></td>
            <td class="desc-cell">{{ role.description || '-' }}</td>
            <td>{{ role.user_count }}</td>
            <td>
              <span class="status-dot" :class="{ active: role.is_active }"></span>
              {{ role.is_active ? '启用' : '禁用' }}
            </td>
            <td v-if="canManage || canAssignPerm" class="actions-cell">
              <button type="button"
                v-if="canManage"
                class="action-btn"
                :disabled="role.code === 'admin'"
                @click="openEditModal(role)"
              >编辑</button>
              <button type="button"
                v-if="canAssignPerm"
                class="action-btn"
                :disabled="role.code === 'admin'"
                @click="openPermModal(role)"
              >分配权限</button>
              <button type="button"
                v-if="canManage"
                class="action-btn"
                :disabled="role.code === 'admin'"
                @click="handleToggleStatus(role)"
              >
                {{ role.is_active ? '禁用' : '启用' }}
              </button>
              <button type="button"
                v-if="canManage"
                class="action-btn danger"
                :disabled="role.code === 'admin'"
                @click="handleDelete(role)"
              >删除</button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- 编辑弹窗 -->
    <div v-if="showEditModal" class="modal-backdrop" @mousedown.self="showEditModal = false">
      <div class="modal-content ui-dialog">
        <h3>{{ editMode === 'create' ? '新增角色' : '编辑角色' }}</h3>
        <div class="form-group">
          <label>角色名称</label>
          <input class="ui-field" v-model="editForm.name" type="text" placeholder="请输入角色名称" />
        </div>
        <div class="form-group">
          <label>角色编码</label>
          <input class="ui-field"
            v-model="editForm.code"
            type="text"
            placeholder="如 admin、manager"
            :disabled="editMode === 'edit'"
          />
          <span v-if="editMode === 'edit'" class="hint-text">编码创建后不可修改</span>
        </div>
        <div class="form-group">
          <label>描述</label>
          <textarea class="ui-field" v-model="editForm.description" rows="2" placeholder="角色描述（选填）"></textarea>
        </div>
        <div class="form-group">
          <label>排序</label>
          <input class="ui-field" v-model.number="editForm.sort_order" type="number" min="0" />
        </div>
        <div class="modal-actions">
          <button type="button" class="btn-secondary ui-button" @click="showEditModal = false">取消</button>
          <button type="button" class="btn-primary ui-button ui-button-primary" @click="handleSaveRole">保存</button>
        </div>
      </div>
    </div>

    <!-- 权限分配弹窗 -->
    <div v-if="showPermModal" class="modal-backdrop" @mousedown.self="showPermModal = false">
      <div class="modal-content perm-modal ui-dialog">
        <h3>分配权限</h3>
        <div class="perm-tree">
          <div v-for="menu in permTree" :key="menu.id" class="perm-menu-group">
            <label class="perm-menu-label">
              <input
                type="checkbox"
                :checked="isMenuAllChecked(menu)"
                :indeterminate.prop="isMenuPartial(menu)"
                @change="toggleMenuAll(menu)"
              />
              <span class="menu-name">{{ menu.name }}</span>
              <code class="code-tag">{{ menu.code }}</code>
              <small class="perm-desc">{{ permissionDescription(menu.code) }}</small>
            </label>
            <div class="perm-buttons">
              <label
                v-for="btn in menu.children"
                :key="btn.id"
                class="perm-btn-label"
              >
                <input
                  type="checkbox"
                  :checked="checkedPermIds.has(btn.id)"
                  @change="togglePermission(btn.id)"
                />
                <span>{{ btn.name }}</span>
                <small class="perm-desc">{{ permissionDescription(btn.code) }}</small>
              </label>
            </div>
          </div>
        </div>
        <div class="modal-actions">
          <button type="button" class="btn-secondary ui-button" @click="showPermModal = false">取消</button>
          <button type="button" class="btn-primary ui-button ui-button-primary" @click="handleSavePermissions">保存</button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.role-management {
  display: flex;
  flex-direction: column;
  height: 100%;
}

.role-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.role-header h2 {
  font-size: 20px;
  color: var(--gray-800);
  margin: 0;
  font-weight: 700;
}

/* 表格 */
.table-container {
  background: #fff;
  border: 1px solid var(--gray-200);
  border-radius: var(--radius-lg);
  overflow: hidden;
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
}

.data-table td {
  padding: 12px 16px;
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

.code-tag {
  background: var(--gray-100);
  color: var(--gray-600);
  padding: 2px 6px;
  border-radius: var(--radius-sm);
  font-size: 12px;
  font-family: monospace;
}

.desc-cell {
  color: var(--gray-500);
  max-width: 200px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.status-dot {
  display: inline-block;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--gray-300);
  margin-right: 6px;
}

.status-dot.active {
  background: #22c55e;
}

.actions-cell {
  display: flex;
  gap: 6px;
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

.system-badge {
  display: inline-block;
  padding: 1px 6px;
  margin-left: 6px;
  font-size: 11px;
  font-weight: 500;
  color: var(--primary-600);
  background: var(--primary-50);
  border: 1px solid var(--primary-200);
  border-radius: 4px;
  vertical-align: middle;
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
  width: 420px;
  max-width: 90vw;
  max-height: 85vh;
  overflow-y: auto;
  box-shadow: 0 10px 40px rgba(0, 0, 0, 0.15);
}

.perm-modal {
  width: 560px;
}

.modal-content h3 {
  font-size: 18px;
  color: var(--gray-800);
  margin: 0 0 20px;
  font-weight: 600;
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
.form-group input[type='number'],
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

.hint-text {
  font-size: 12px;
  color: var(--gray-400);
  margin-top: 4px;
}

/* 权限树 */
.perm-tree {
  margin-bottom: 20px;
}

.perm-menu-group {
  margin-bottom: 16px;
  padding-bottom: 16px;
  border-bottom: 1px solid var(--gray-100);
}

.perm-menu-group:last-child {
  border-bottom: none;
}

.perm-menu-label {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 600;
  color: var(--gray-700);
  margin-bottom: 8px;
  cursor: pointer;
}

.perm-menu-label .menu-name {
  font-size: 14px;
}

.perm-buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  padding-left: 24px;
}

.perm-btn-label {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 13px;
  color: var(--gray-600);
  cursor: pointer;
}

.perm-btn-label input[type='checkbox'],
.perm-menu-label input[type='checkbox'] {
  cursor: pointer;
}

.modal-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 24px;
}

.perm-desc {
  display: block;
  margin-left: 6px;
  color: var(--gray-400);
  font-size: 12px;
  line-height: 1.5;
}
.perm-btn-label { align-items: flex-start; }
</style>
