<script setup lang="ts">
/** 机构管理页面 */

import { onMounted, ref, computed } from 'vue'
import * as orgApi from '@/api/organization'
import type { OrgTreeNode, OrgCreate, OrgType } from '@/types/rbac'
import { usePermissionStore } from '@/stores/permission'

const permStore = usePermissionStore()
const canManage = computed(() => permStore.hasPermission('org:manage') || permStore.isAdmin)

// ===== 数据 =====
const orgTree = ref<OrgTreeNode[]>([])
const loading = ref(false)
const expandedIds = ref<Set<number>>(new Set())
const selectedId = ref<number | null>(null)

// ===== 弹窗 =====
const showModal = ref(false)
const modalMode = ref<'create-company' | 'create-dept' | 'edit'>('create-company')
const formData = ref({
  name: '',
  type: 'company' as OrgType,
  parent_id: null as number | null,
  sort_order: 0,
  is_active: true,
})

// ===== 计算属性 =====
const selectedOrg = computed(() => {
  if (!selectedId.value) return null
  for (const company of orgTree.value) {
    if (company.id === selectedId.value) return company
    for (const dept of company.children) {
      if (dept.id === selectedId.value)
        return { ...dept, type: 'department', parent_id: company.id }
    }
  }
  return null
})

const selectedCompany = computed(() => {
  if (!selectedId.value) return null
  const company = orgTree.value.find((c) => c.id === selectedId.value)
  if (company) return company
  // 如果选中的是部门，找其父公司
  for (const c of orgTree.value) {
    if (c.children.some((d) => d.id === selectedId.value)) return c
  }
  return null
})

// ===== 方法 =====
async function loadOrgTree() {
  loading.value = true
  try {
    orgTree.value = await orgApi.getOrgTree()
  } catch (error) {
    console.error('加载机构树失败:', error)
  } finally {
    loading.value = false
  }
}

function toggleExpand(id: number) {
  if (expandedIds.value.has(id)) {
    expandedIds.value.delete(id)
  } else {
    expandedIds.value.add(id)
  }
}

function selectOrg(id: number) {
  selectedId.value = id
}

function openCreateCompanyModal() {
  modalMode.value = 'create-company'
  formData.value = {
    name: '',
    type: 'company',
    parent_id: null,
    sort_order: 0,
    is_active: true,
  }
  showModal.value = true
}

function openCreateDeptModal() {
  if (!selectedCompany.value) {
    alert('请先选择一个公司')
    return
  }
  modalMode.value = 'create-dept'
  formData.value = {
    name: '',
    type: 'department',
    parent_id: selectedCompany.value.id,
    sort_order: 0,
    is_active: true,
  }
  showModal.value = true
}

function openEditModal() {
  if (!selectedOrg.value) return
  modalMode.value = 'edit'
  const org = selectedOrg.value
  formData.value = {
    name: org.name,
    type: org.type as OrgType,
    parent_id: org.parent_id,
    sort_order: org.sort_order,
    is_active: org.is_active,
  }
  showModal.value = true
}

async function handleSubmit() {
  if (!formData.value.name.trim()) {
    alert('机构名称不能为空')
    return
  }

  try {
    if (modalMode.value === 'edit' && selectedId.value) {
      await orgApi.updateOrg(selectedId.value, {
        name: formData.value.name,
        sort_order: formData.value.sort_order,
        is_active: formData.value.is_active,
      })
    } else {
      const data: OrgCreate = {
        name: formData.value.name,
        type: formData.value.type,
        parent_id: formData.value.parent_id,
        sort_order: formData.value.sort_order,
      }
      await orgApi.createOrg(data)
    }
    showModal.value = false
    await loadOrgTree()
  } catch (error) {
    console.error('保存机构失败:', error)
  }
}

async function handleDelete() {
  if (!selectedId.value) return
  if (!confirm('确定要删除该机构吗？')) return
  try {
    await orgApi.deleteOrg(selectedId.value)
    selectedId.value = null
    await loadOrgTree()
  } catch (error) {
    console.error('删除机构失败:', error)
  }
}

async function handleToggleStatus() {
  if (!selectedOrg.value || !selectedId.value) return
  try {
    await orgApi.updateOrg(selectedId.value, {
      is_active: !selectedOrg.value.is_active,
    })
    await loadOrgTree()
  } catch (error) {
    console.error('更新状态失败:', error)
  }
}

// ===== 生命周期 =====
onMounted(() => {
  loadOrgTree()
})
</script>

<template>
  <div class="ui-page ui-rollout org-management">
    <div class="org-header ui-page-header">
      <h2>机构管理</h2>
      <div class="header-actions" v-if="canManage">
        <button type="button" class="btn-primary ui-button ui-button-primary" @click="openCreateCompanyModal">新增公司</button>
        <button type="button"
          class="btn-secondary ui-button"
          :disabled="!selectedCompany"
          @click="openCreateDeptModal"
        >
          新增部门
        </button>
      </div>
    </div>

    <div class="org-body">
      <!-- 左侧机构树 -->
      <div class="org-tree-panel">
        <div v-if="loading" class="loading-text">加载中...</div>
        <div v-else-if="orgTree.length === 0" class="empty-text">暂无机构数据</div>
        <div v-else class="org-tree">
          <div v-for="company in orgTree" :key="company.id" class="org-node">
            <!-- 公司节点 -->
            <div
              class="org-item company"
              :class="{ active: selectedId === company.id }"
              @click="selectOrg(company.id)"
            >
              <span
                class="expand-icon"
                @click.stop="toggleExpand(company.id)"
              >
                <svg
                  v-if="company.children.length > 0"
                  :class="{ expanded: expandedIds.has(company.id) }"
                  width="16"
                  height="16"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="2"
                >
                  <polyline points="9 18 15 12 9 6" />
                </svg>
              </span>
              <span class="org-icon company-icon">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <path d="M3 21h18M3 7l9-4 9 4M5 21V7M19 21V7M9 21v-6h6v6" />
                </svg>
              </span>
              <span class="org-name">{{ company.name }}</span>
              <span v-if="!company.is_active" class="status-badge inactive">已禁用</span>
            </div>
            <!-- 部门列表 -->
            <div v-if="expandedIds.has(company.id) && company.children.length > 0" class="dept-list">
              <div
                v-for="dept in company.children"
                :key="dept.id"
                class="org-item department"
                :class="{ active: selectedId === dept.id }"
                @click="selectOrg(dept.id)"
              >
                <span class="dept-indent"></span>
                <span class="org-icon dept-icon">
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <rect x="3" y="3" width="18" height="18" rx="2" />
                    <line x1="3" y1="9" x2="21" y2="9" />
                  </svg>
                </span>
                <span class="org-name">{{ dept.name }}</span>
                <span v-if="!dept.is_active" class="status-badge inactive">已禁用</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 右侧详情 -->
      <div class="org-detail-panel">
        <div v-if="!selectedOrg" class="empty-detail">
          <p>请选择左侧的机构查看详情</p>
        </div>
        <div v-else class="detail-content">
          <div class="detail-header">
            <h3>{{ selectedOrg.name }}</h3>
            <span class="type-badge" :class="selectedOrg.type">
              {{ selectedOrg.type === 'company' ? '公司' : '部门' }}
            </span>
          </div>
          <div class="detail-info">
            <div class="info-row">
              <span class="info-label">排序</span>
              <span class="info-value">{{ selectedOrg.sort_order }}</span>
            </div>
            <div class="info-row">
              <span class="info-label">状态</span>
              <span class="info-value">
                <span class="status-dot" :class="{ active: selectedOrg.is_active }"></span>
                {{ selectedOrg.is_active ? '启用' : '禁用' }}
              </span>
            </div>
            <div v-if="selectedOrg.type === 'department'" class="info-row">
              <span class="info-label">所属公司</span>
              <span class="info-value">{{ selectedCompany?.name }}</span>
            </div>
          </div>
          <div v-if="canManage" class="detail-actions">
            <button type="button" class="btn-primary ui-button ui-button-primary" @click="openEditModal">编辑</button>
            <button type="button" class="btn-secondary ui-button" @click="handleToggleStatus">
              {{ selectedOrg.is_active ? '禁用' : '启用' }}
            </button>
            <button type="button" class="btn-danger ui-button ui-button-danger" @click="handleDelete">删除</button>
          </div>
        </div>
      </div>
    </div>

    <!-- 弹窗 -->
    <div v-if="showModal" class="modal-backdrop" @mousedown.self="showModal = false">
      <div class="modal-content ui-dialog">
        <h3>{{ modalMode === 'edit' ? '编辑机构' : '新增机构' }}</h3>
        <div class="form-group">
          <label>机构名称</label>
          <input class="ui-field" v-model="formData.name" type="text" placeholder="请输入机构名称" />
        </div>
        <div class="form-group">
          <label>排序</label>
          <input class="ui-field" v-model.number="formData.sort_order" type="number" min="0" />
        </div>
        <div v-if="modalMode === 'edit'" class="form-group">
          <label>状态</label>
          <label class="checkbox-label">
            <input v-model="formData.is_active" type="checkbox" />
            启用
          </label>
        </div>
        <div class="modal-actions">
          <button type="button" class="btn-secondary ui-button" @click="showModal = false">取消</button>
          <button type="button" class="btn-primary ui-button ui-button-primary" @click="handleSubmit">保存</button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.org-management {
  display: flex;
  flex-direction: column;
  height: 100%;
}

.org-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.org-header h2 {
  font-size: 20px;
  color: var(--gray-800);
  margin: 0;
  font-weight: 700;
}

.header-actions {
  display: flex;
  gap: 10px;
}

.org-body {
  display: flex;
  gap: 20px;
  flex: 1;
  min-height: 0;
}

/* 左侧机构树 */
.org-tree-panel {
  width: 320px;
  flex-shrink: 0;
  background: #fff;
  border: 1px solid var(--gray-200);
  border-radius: var(--radius-lg);
  padding: 12px;
  overflow-y: auto;
}

.loading-text,
.empty-text {
  text-align: center;
  color: var(--gray-400);
  padding: 40px 0;
  font-size: 14px;
}

.org-item {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 10px;
  border-radius: var(--radius-md);
  cursor: pointer;
  transition: background 0.15s;
  font-size: 14px;
}

.org-item:hover {
  background: var(--primary-50);
}

.org-item.active {
  background: var(--primary-100);
  color: var(--primary-700);
  font-weight: 600;
}

.expand-icon {
  display: flex;
  align-items: center;
  width: 16px;
  height: 16px;
}

.expand-icon svg {
  transition: transform 0.2s;
}

.expand-icon svg.expanded {
  transform: rotate(90deg);
}

.org-icon {
  display: flex;
  align-items: center;
  color: var(--gray-400);
}

.org-item.active .org-icon {
  color: var(--primary-600);
}

.org-name {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.dept-indent {
  width: 16px;
}

.dept-list {
  padding-left: 8px;
}

.status-badge.inactive {
  font-size: 11px;
  padding: 2px 6px;
  background: var(--gray-200);
  color: var(--gray-500);
  border-radius: var(--radius-sm);
}

/* 右侧详情 */
.org-detail-panel {
  flex: 1;
  background: #fff;
  border: 1px solid var(--gray-200);
  border-radius: var(--radius-lg);
  padding: 24px;
  overflow-y: auto;
}

.empty-detail {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
  color: var(--gray-400);
  font-size: 14px;
}

.detail-header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 24px;
  padding-bottom: 16px;
  border-bottom: 1px solid var(--gray-100);
}

.detail-header h3 {
  font-size: 18px;
  color: var(--gray-800);
  margin: 0;
  font-weight: 600;
}

.type-badge {
  font-size: 12px;
  padding: 3px 8px;
  border-radius: var(--radius-sm);
  font-weight: 500;
}

.type-badge.company {
  background: var(--primary-100);
  color: var(--primary-700);
}

.type-badge.department {
  background: var(--gray-100);
  color: var(--gray-600);
}

.detail-info {
  margin-bottom: 24px;
}

.info-row {
  display: flex;
  align-items: center;
  padding: 10px 0;
}

.info-label {
  width: 100px;
  color: var(--gray-500);
  font-size: 14px;
}

.info-value {
  color: var(--gray-800);
  font-size: 14px;
  display: flex;
  align-items: center;
  gap: 6px;
}

.status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--gray-300);
}

.status-dot.active {
  background: #22c55e;
}

.detail-actions {
  display: flex;
  gap: 10px;
  margin-top: 20px;
}

/* 按钮 */
.btn-primary,
.btn-secondary,
.btn-danger {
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

.btn-secondary:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.btn-danger {
  background: #fef2f2;
  color: #dc2626;
  border: 1px solid #fecaca;
}

.btn-danger:hover {
  background: #fee2e2;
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
  box-shadow: 0 10px 40px rgba(0, 0, 0, 0.15);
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
.form-group input[type='number'] {
  width: 100%;
  padding: 8px 12px;
  border: 1px solid var(--gray-200);
  border-radius: var(--radius-md);
  font-size: 14px;
  transition: border-color 0.15s;
  box-sizing: border-box;
}

.form-group input:focus {
  outline: none;
  border-color: var(--primary-400);
  box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.1);
}

.checkbox-label {
  display: flex !important;
  align-items: center;
  gap: 6px;
  cursor: pointer;
}

.checkbox-label input[type='checkbox'] {
  cursor: pointer;
}

.modal-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 24px;
}
</style>
