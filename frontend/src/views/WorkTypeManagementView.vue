<script setup lang="ts">
import { onMounted, ref } from 'vue'
import * as todoApi from '@/api/todo'
import type { WorkType } from '@/types/todo'
import { showToast } from '@/composables/useToast'

const items = ref<WorkType[]>([])
const loading = ref(false)
const editingId = ref<number | null>(null)
const form = ref({ name: '', sort_order: 0, is_active: true })

function errMsg(e: unknown): string {
  if (e instanceof Error) return e.message
  if (typeof e === 'string') return e
  return JSON.stringify(e)
}

async function loadItems(): Promise<void> {
  loading.value = true
  try {
    items.value = await todoApi.fetchWorkTypes(true)
  } catch (e) {
    showToast('加载工作类型失败：' + errMsg(e))
  } finally {
    loading.value = false
  }
}

function resetForm(): void {
  editingId.value = null
  form.value = { name: '', sort_order: 0, is_active: true }
}

function startEdit(item: WorkType): void {
  editingId.value = item.id
  form.value = { name: item.name, sort_order: item.sort_order, is_active: item.is_active }
}

async function submitForm(): Promise<void> {
  const name = form.value.name.trim()
  if (!name) {
    showToast('请输入工作类型名称')
    return
  }
  try {
    if (editingId.value === null) {
      await todoApi.createWorkType({ ...form.value, name })
      showToast('工作类型已创建')
    } else {
      await todoApi.updateWorkType(editingId.value, { ...form.value, name })
      showToast('工作类型已更新')
    }
    resetForm()
    await loadItems()
  } catch (e) {
    showToast('保存失败：' + errMsg(e))
  }
}

async function toggleActive(item: WorkType): Promise<void> {
  try {
    await todoApi.updateWorkType(item.id, { is_active: !item.is_active })
    await loadItems()
  } catch (e) {
    showToast('状态更新失败：' + errMsg(e))
  }
}

async function removeItem(item: WorkType): Promise<void> {
  if (!confirm(`确认删除工作类型“${item.name}”？已被待办引用时无法删除。`)) return
  try {
    await todoApi.deleteWorkType(item.id)
    showToast('工作类型已删除')
    await loadItems()
  } catch (e) {
    showToast('删除失败：' + errMsg(e))
  }
}

onMounted(loadItems)
</script>

<template>
  <section class="ui-page ui-rollout work-type-page">
    <div class="work-type-toolbar ui-toolbar"><h2 class="ui-inline-title">工作类型</h2>
      <input v-model="form.name" class="ui-field work-type-input" type="text" placeholder="工作类型名称" @keydown.enter="submitForm" />
      <input v-model.number="form.sort_order" class="ui-field work-type-order" type="number" min="0" title="排序" />
      <label class="work-type-active"><input v-model="form.is_active" type="checkbox" /> 启用</label>
      <button class="work-type-primary ui-button ui-button-primary" type="button" @click="submitForm">{{ editingId === null ? '新增' : '保存' }}</button>
      <button v-if="editingId !== null" class="work-type-secondary ui-button" type="button" @click="resetForm">取消</button>
    </div>

    <div v-if="loading" class="work-type-empty">加载中...</div>
    <table v-else class="work-type-table ui-data-table">
      <thead>
        <tr><th>名称</th><th>排序</th><th>状态</th><th>操作</th></tr>
      </thead>
      <tbody>
        <tr v-for="item in items" :key="item.id">
          <td>{{ item.name }}</td>
          <td>{{ item.sort_order }}</td>
          <td><span class="work-type-status" :class="{ inactive: !item.is_active }">{{ item.is_active ? '启用' : '停用' }}</span></td>
          <td class="work-type-actions">
            <button type="button" @click="startEdit(item)">编辑</button>
            <button type="button" @click="toggleActive(item)">{{ item.is_active ? '停用' : '启用' }}</button>
            <button class="danger" type="button" @click="removeItem(item)">删除</button>
          </td>
        </tr>
        <tr v-if="items.length === 0"><td colspan="4" class="work-type-empty">暂无工作类型</td></tr>
      </tbody>
    </table>
  </section>
</template>

<style scoped>
.work-type-page { display: flex; flex-direction: column; gap: 14px; }
.work-type-toolbar { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.work-type-input { min-width: 220px; flex: 1; height: 36px; border: 1px solid var(--gray-200); border-radius: 8px; padding: 0 12px; }
.work-type-order { width: 90px; height: 36px; border: 1px solid var(--gray-200); border-radius: 8px; padding: 0 10px; }
.work-type-active { display: inline-flex; align-items: center; gap: 6px; color: var(--gray-600); font-size: 14px; }
.work-type-primary, .work-type-secondary, .work-type-actions button { height: 34px; border: 1px solid var(--gray-200); border-radius: 8px; padding: 0 12px; cursor: pointer; background: #fff; color: var(--gray-700); }
.work-type-primary { border-color: var(--primary-500); background: var(--primary-500); color: #fff; }
.work-type-table { width: 100%; border-collapse: collapse; background: #fff; border: 1px solid var(--gray-100); border-radius: 8px; overflow: hidden; }
.work-type-table th, .work-type-table td { padding: 12px; border-bottom: 1px solid var(--gray-100); text-align: left; font-size: 14px; }
.work-type-table th { background: var(--gray-50); color: var(--gray-600); font-weight: 600; }
.work-type-status { color: var(--success-600); }
.work-type-status.inactive { color: var(--gray-400); }
.work-type-actions { display: flex; gap: 6px; }
.work-type-actions .danger { color: var(--danger-600); }
.work-type-empty { padding: 18px; color: var(--gray-400); text-align: center; }
</style>