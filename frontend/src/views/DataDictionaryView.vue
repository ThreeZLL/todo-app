<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import * as todoApi from '@/api/todo'
import * as digitalProjectApi from '@/api/digitalProject'
import { showToast } from '@/composables/useToast'
import type { WorkType } from '@/types/todo'
import type { ConstructionUnit, DictionaryItemPayload, ProjectProgressType, ProjectType } from '@/types/digitalProject'

type DictionaryKey = 'work-type' | 'construction-unit' | 'project-progress' | 'project-type'
type DictionaryItem = WorkType | ConstructionUnit | ProjectProgressType | ProjectType

const activeKey = ref<DictionaryKey>('work-type')
const loading = ref(false)
const saving = ref(false)
const editingId = ref<number | null>(null)
const form = ref<DictionaryItemPayload>({ name: '', sort_order: 0, is_active: true })
const workTypes = ref<WorkType[]>([])
const constructionUnits = ref<ConstructionUnit[]>([])
const projectProgressTypes = ref<ProjectProgressType[]>([])
const projectTypes = ref<ProjectType[]>([])

const dictionaryTabs: { key: DictionaryKey; label: string }[] = [
  { key: 'work-type', label: '工作类型' },
  { key: 'construction-unit', label: '建设单位' },
  { key: 'project-progress', label: '项目进度' },
  { key: 'project-type', label: '项目类型' },
]

const activeTitle = computed(() => dictionaryTabs.find((item) => item.key === activeKey.value)?.label ?? '')
const items = computed<DictionaryItem[]>(() => {
  if (activeKey.value === 'work-type') return workTypes.value
  if (activeKey.value === 'construction-unit') return constructionUnits.value
  if (activeKey.value === 'project-progress') return projectProgressTypes.value
  return projectTypes.value
})

function errMsg(e: unknown): string {
  if (e instanceof Error) return e.message
  if (typeof e === 'string') return e
  return JSON.stringify(e)
}

function resetForm(): void {
  editingId.value = null
  form.value = { name: '', sort_order: 0, is_active: true }
}

function switchDictionary(key: DictionaryKey): void {
  if (activeKey.value === key) return
  activeKey.value = key
  resetForm()
}

async function loadItems(): Promise<void> {
  loading.value = true
  try {
    const [types, units, progressTypes, typeList] = await Promise.all([
      todoApi.fetchWorkTypes(true),
      digitalProjectApi.fetchConstructionUnits(true),
      digitalProjectApi.fetchProjectProgressTypes(true),
      digitalProjectApi.fetchProjectTypes(true),
    ])
    workTypes.value = types
    constructionUnits.value = units
    projectProgressTypes.value = progressTypes
    projectTypes.value = typeList
  } catch (e) {
    showToast('加载数据字典失败：' + errMsg(e))
  } finally {
    loading.value = false
  }
}

function startEdit(item: DictionaryItem): void {
  editingId.value = item.id
  form.value = { name: item.name, sort_order: item.sort_order, is_active: item.is_active }
}

async function submitForm(): Promise<void> {
  const name = form.value.name.trim()
  if (!name) {
    showToast(`请输入${activeTitle.value}名称`)
    return
  }
  saving.value = true
  const payload = { ...form.value, name }
  try {
    if (activeKey.value === 'work-type') {
      if (editingId.value === null) await todoApi.createWorkType(payload)
      else await todoApi.updateWorkType(editingId.value, payload)
    } else if (activeKey.value === 'construction-unit') {
      if (editingId.value === null) await digitalProjectApi.createConstructionUnit(payload)
      else await digitalProjectApi.updateConstructionUnit(editingId.value, payload)
    } else if (activeKey.value === 'project-progress') {
      if (editingId.value === null) await digitalProjectApi.createProjectProgressType(payload)
      else await digitalProjectApi.updateProjectProgressType(editingId.value, payload)
    } else if (editingId.value === null) {
      await digitalProjectApi.createProjectType(payload)
    } else {
      await digitalProjectApi.updateProjectType(editingId.value, payload)
    }
    showToast(editingId.value === null ? `${activeTitle.value}已新增` : `${activeTitle.value}已保存`)
    resetForm()
    await loadItems()
  } catch (e) {
    showToast('保存失败：' + errMsg(e))
  } finally {
    saving.value = false
  }
}

async function toggleActive(item: DictionaryItem): Promise<void> {
  try {
    const payload = { is_active: !item.is_active }
    if (activeKey.value === 'work-type') await todoApi.updateWorkType(item.id, payload)
    else if (activeKey.value === 'construction-unit') await digitalProjectApi.updateConstructionUnit(item.id, payload)
    else if (activeKey.value === 'project-progress') await digitalProjectApi.updateProjectProgressType(item.id, payload)
    else await digitalProjectApi.updateProjectType(item.id, payload)
    await loadItems()
  } catch (e) {
    showToast('状态更新失败：' + errMsg(e))
  }
}

async function removeItem(item: DictionaryItem): Promise<void> {
  if (!confirm(`确认删除${activeTitle.value}“${item.name}”？已被业务引用时无法删除。`)) return
  try {
    if (activeKey.value === 'work-type') await todoApi.deleteWorkType(item.id)
    else if (activeKey.value === 'construction-unit') await digitalProjectApi.deleteConstructionUnit(item.id)
    else if (activeKey.value === 'project-progress') await digitalProjectApi.deleteProjectProgressType(item.id)
    else await digitalProjectApi.deleteProjectType(item.id)
    showToast(`${activeTitle.value}已删除`)
    if (editingId.value === item.id) resetForm()
    await loadItems()
  } catch (e) {
    showToast('删除失败：' + errMsg(e))
  }
}

onMounted(loadItems)
</script>

<template>
  <section class="ui-page ui-rollout dictionary-page">
    <div class="dictionary-layout">
      <aside class="dictionary-tabs" aria-label="数据字典分类">
        <button
          v-for="tab in dictionaryTabs"
          :key="tab.key"
          class="dictionary-tab"
          :class="{ active: activeKey === tab.key }"
          type="button"
          @click="switchDictionary(tab.key)"
        >{{ tab.label }}</button>
      </aside>

      <div class="dictionary-main">
        <div class="dictionary-toolbar ui-toolbar"><h2 class="ui-inline-title">{{ activeTitle }}</h2>
          <input v-model="form.name" class="ui-field dictionary-input name" type="text" :placeholder="activeTitle + '名称'" @keydown.enter="submitForm" />
          <input v-model.number="form.sort_order" class="ui-field dictionary-input order" type="number" min="0" title="排序" />
          <label class="dictionary-active"><input v-model="form.is_active" type="checkbox" /> 启用</label>
          <button class="dictionary-primary ui-button ui-button-primary" type="button" :disabled="saving" @click="submitForm">{{ editingId === null ? '新增' : '保存' }}</button>
          <button v-if="editingId !== null" class="dictionary-secondary ui-button" type="button" :disabled="saving" @click="resetForm">取消</button>
        </div>

        <div v-if="loading" class="dictionary-empty">加载中...</div>
        <table v-else class="dictionary-table ui-data-table">
          <thead>
            <tr><th>名称</th><th>排序</th><th>状态</th><th>操作</th></tr>
          </thead>
          <tbody>
            <tr v-for="item in items" :key="item.id">
              <td>{{ item.name }}</td>
              <td>{{ item.sort_order }}</td>
              <td><span class="dictionary-status" :class="{ inactive: !item.is_active }">{{ item.is_active ? '启用' : '停用' }}</span></td>
              <td class="dictionary-actions">
                <button type="button" @click="startEdit(item)">编辑</button>
                <button type="button" @click="toggleActive(item)">{{ item.is_active ? '停用' : '启用' }}</button>
                <button class="danger" type="button" @click="removeItem(item)">删除</button>
              </td>
            </tr>
            <tr v-if="items.length === 0"><td colspan="4" class="dictionary-empty">暂无{{ activeTitle }}</td></tr>
          </tbody>
        </table>
      </div>
    </div>
  </section>
</template>

<style scoped>
.dictionary-page { display: flex; flex-direction: column; gap: 12px; }
.dictionary-layout { display: grid; grid-template-columns: 150px minmax(0, 1fr); gap: 14px; align-items: start; }
.dictionary-tabs { display: flex; flex-direction: column; gap: 6px; }
.dictionary-tab { height: 32px; border: 1px solid var(--gray-200); border-radius: 8px; background: #fff; color: var(--gray-600); text-align: left; padding: 0 12px; cursor: pointer; }
.dictionary-tab.active { border-color: var(--primary-500); background: var(--primary-50); color: var(--primary-700); font-weight: 650; }
.dictionary-main { min-width: 0; display: flex; flex-direction: column; gap: 12px; }
.dictionary-toolbar { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; padding: 10px; border: 1px solid var(--gray-100); border-radius: var(--radius-md); background: #f8fafc; }
.dictionary-input { height: 32px; border: 1px solid var(--gray-200); border-radius: 8px; padding: 0 12px; color: var(--gray-700); }
.dictionary-input.name { min-width: 220px; flex: 1; }
.dictionary-input.order { width: 90px; }
.dictionary-active { display: inline-flex; align-items: center; gap: 6px; color: var(--gray-600); font-size: 14px; }
.dictionary-primary, .dictionary-secondary, .dictionary-actions button { height: 32px; border: 1px solid var(--gray-200); border-radius: 8px; padding: 0 12px; cursor: pointer; background: #fff; color: var(--gray-700); }
.dictionary-primary { border-color: var(--primary-600); background: var(--primary-600); color: #fff; }
.dictionary-table { width: 100%; border-collapse: collapse; background: #fff; border: 1px solid var(--gray-100); border-radius: 8px; overflow: hidden; }
.dictionary-table th, .dictionary-table td { padding: 8px 10px; border-bottom: 1px solid var(--gray-100); text-align: left; font-size: 14px; }
.dictionary-table th { background: #f3f6fb; color: var(--gray-600); font-weight: 600; }
.dictionary-status { color: var(--success-600); }
.dictionary-status.inactive { color: var(--gray-400); }
.dictionary-actions { display: flex; gap: 6px; white-space: nowrap; }
.dictionary-actions .danger { color: var(--danger-600); }
.dictionary-empty { padding: 18px; color: var(--gray-400); text-align: center; }
@media (max-width: 760px) {
  .dictionary-layout { grid-template-columns: 1fr; }
  .dictionary-tabs { flex-direction: row; flex-wrap: wrap; }
  .dictionary-tab { text-align: center; }
}
</style>
