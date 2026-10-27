<script setup lang="ts">
import { getAccessToken } from '@/api/session'
import { computed, onMounted, ref } from 'vue'
import AttachmentPreview from '@/components/AttachmentPreview.vue'
import { showToast } from '@/composables/useToast'
import { usePermissionStore } from '@/stores/permission'
import { fetchConstructionUnits } from '@/api/digitalProject'
import * as outcomeApi from '@/api/digitalProjectOutcome'
import type { ConstructionUnit } from '@/types/digitalProject'
import type { DigitalProjectOutcome, DigitalProjectOutcomeAttachment, DigitalProjectOutcomePayload } from '@/types/digitalProjectOutcome'

const permissionStore = usePermissionStore()
const outcomes = ref<DigitalProjectOutcome[]>([])
const units = ref<ConstructionUnit[]>([])
const loading = ref(false)
const saving = ref(false)
const showForm = ref(false)
const editingId = ref<number | null>(null)
const pendingFiles = ref<File[]>([])
const filters = ref({ keyword: '', constructionUnitId: null as number | null })
const form = ref({
  construction_unit_id: null as number | null,
  project_name: '',
  construction_outcome: '',
})
const previewVisible = ref(false)
const previewUrl = ref('')
const previewName = ref('')
const previewType = ref('')
const fileDragging = ref(false)

const canCreate = computed(() => permissionStore.isAdmin || permissionStore.hasPermission('digital_project_outcome:create'))
const canUpdate = computed(() => permissionStore.isAdmin || permissionStore.hasPermission('digital_project_outcome:update'))
const canDelete = computed(() => permissionStore.isAdmin || permissionStore.hasPermission('digital_project_outcome:delete'))
const canSort = computed(() => permissionStore.isAdmin || permissionStore.hasPermission('digital_project_outcome:sort'))
const canAttachment = computed(() => permissionStore.isAdmin || permissionStore.hasPermission('digital_project_outcome:attachment'))
const editingOutcome = computed(() => outcomes.value.find((outcome) => outcome.id === editingId.value) ?? null)

const allowedExts = [
  '.pdf', '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx',
  '.png', '.jpg', '.jpeg', '.gif', '.webp', '.txt', '.csv',
]

function errMsg(e: unknown): string {
  if (e instanceof Error) return e.message
  if (typeof e === 'string') return e
  return JSON.stringify(e)
}

function resetForm(): void {
  editingId.value = null
  pendingFiles.value = []
  form.value = {
    construction_unit_id: units.value[0]?.id ?? null,
    project_name: '',
    construction_outcome: '',
  }
}

function openCreateForm(): void {
  resetForm()
  showForm.value = true
}

function startEdit(outcome: DigitalProjectOutcome): void {
  editingId.value = outcome.id
  pendingFiles.value = []
  form.value = {
    construction_unit_id: outcome.construction_unit_id,
    project_name: outcome.project_name,
    construction_outcome: outcome.construction_outcome || '',
  }
  showForm.value = true
}

function closeForm(): void {
  showForm.value = false
  resetForm()
}

function buildPayload(): DigitalProjectOutcomePayload | null {
  const unitId = form.value.construction_unit_id
  const name = form.value.project_name.trim()
  if (!unitId) {
    showToast('请选择编写单位')
    return null
  }
  if (!name) {
    showToast('请输入材料名称')
    return null
  }
  return {
    construction_unit_id: unitId,
    project_name: name,
    construction_outcome: form.value.construction_outcome.trim() || null,
    sort_order: editingId.value ? undefined : outcomes.value.length + 1,
  }
}

async function loadData(): Promise<void> {
  loading.value = true
  try {
    const [unitList, outcomeList] = await Promise.all([
      fetchConstructionUnits(false),
      outcomeApi.fetchDigitalProjectOutcomes({
        construction_unit_id: filters.value.constructionUnitId,
        keyword: filters.value.keyword.trim() || undefined,
      }),
    ])
    units.value = unitList
    outcomes.value = outcomeList
    if (!form.value.construction_unit_id) form.value.construction_unit_id = unitList[0]?.id ?? null
  } catch (e) {
    showToast('加载项目建设成效失败：' + errMsg(e))
  } finally {
    loading.value = false
  }
}

async function saveOutcome(): Promise<void> {
  const payload = buildPayload()
  if (!payload) return
  saving.value = true
  try {
    const saved = editingId.value === null
      ? await outcomeApi.createDigitalProjectOutcome(payload)
      : await outcomeApi.updateDigitalProjectOutcome(editingId.value, payload)
    for (const file of pendingFiles.value) {
      await outcomeApi.uploadDigitalProjectOutcomeAttachment(saved.id, file)
    }
    showToast(editingId.value === null ? '成效已新建' : '成效已更新', 1000)
    closeForm()
    await loadData()
  } catch (e) {
    showToast('保存失败：' + errMsg(e))
  } finally {
    saving.value = false
  }
}

async function removeOutcome(outcome: DigitalProjectOutcome): Promise<void> {
  if (!confirm(`确认删除材料“${outcome.project_name}”？`)) return
  try {
    await outcomeApi.deleteDigitalProjectOutcome(outcome.id)
    await loadData()
  } catch (e) {
    showToast('删除失败：' + errMsg(e))
  }
}

async function moveOutcome(index: number, direction: -1 | 1): Promise<void> {
  const target = index + direction
  if (target < 0 || target >= outcomes.value.length) return
  const next = [...outcomes.value]
  const current = next[index]
  const swap = next[target]
  if (!current || !swap) return
  next[index] = swap
  next[target] = current
  outcomes.value = next.map((item, idx) => ({ ...item, sort_order: idx + 1 }))
  try {
    await outcomeApi.reorderDigitalProjectOutcomes(outcomes.value.map((item, idx) => ({ id: item.id, sort_order: idx + 1 })))
  } catch (e) {
    showToast('排序保存失败：' + errMsg(e))
    await loadData()
  }
}

function appendPendingFiles(files: File[]): void {
  const validFiles = files.filter((file) => {
    const ext = '.' + (file.name.split('.').pop() ?? '').toLowerCase()
    return allowedExts.includes(ext)
  })
  if (validFiles.length < files.length) {
    showToast(`已忽略 ${files.length - validFiles.length} 个不支持的文件`)
  }
  pendingFiles.value.push(...validFiles)
}

function onPendingFilesChange(e: Event): void {
  appendPendingFiles(Array.from((e.target as HTMLInputElement).files ?? []))
  ;(e.target as HTMLInputElement).value = ''
}

function onFileDragEnter(): void {
  fileDragging.value = true
}

function onFileDragLeave(e: DragEvent): void {
  const el = e.currentTarget as HTMLElement
  if (!el.contains(e.relatedTarget as Node)) fileDragging.value = false
}

function onFileDrop(e: DragEvent): void {
  fileDragging.value = false
  appendPendingFiles(Array.from(e.dataTransfer?.files ?? []))
}

async function uploadAttachment(outcome: DigitalProjectOutcome, e: Event): Promise<void> {
  const files = Array.from((e.target as HTMLInputElement).files ?? [])
  ;(e.target as HTMLInputElement).value = ''
  if (files.length === 0) return
  try {
    for (const file of files) {
      await outcomeApi.uploadDigitalProjectOutcomeAttachment(outcome.id, file)
    }
    await loadData()
  } catch (error) {
    showToast('附件上传失败：' + errMsg(error))
  }
}

function canInlinePreview(fileType: string): boolean {
  return ['pdf', 'png', 'jpg', 'jpeg', 'gif', 'webp', 'doc', 'docx', 'xlsx', 'xls', 'csv'].includes(fileType.toLowerCase())
}

function openPreview(outcome: DigitalProjectOutcome, attachment: DigitalProjectOutcomeAttachment): void {
  previewUrl.value = outcomeApi.getDigitalProjectOutcomeAttachmentUrl(outcome.id, attachment.id, true)
  previewName.value = attachment.file_name
  previewType.value = attachment.file_type.toLowerCase()
  previewVisible.value = true
}

function closePreview(): void {
  previewVisible.value = false
  previewUrl.value = ''
}

async function downloadAttachment(outcome: DigitalProjectOutcome, attachment: DigitalProjectOutcomeAttachment): Promise<void> {
  const url = outcomeApi.getDigitalProjectOutcomeAttachmentUrl(outcome.id, attachment.id, false)
  const token = getAccessToken()
  try {
    const resp = await fetch(url, { headers: token ? { Authorization: `Bearer ${token}` } : {} })
    if (!resp.ok) throw new Error(`下载失败 ${resp.status}`)
    const blob = await resp.blob()
    const blobUrl = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = blobUrl
    link.download = attachment.file_name
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    setTimeout(() => URL.revokeObjectURL(blobUrl), 1000)
  } catch (e) {
    showToast('下载失败：' + errMsg(e))
  }
}

async function removeAttachment(outcome: DigitalProjectOutcome, attachment: DigitalProjectOutcomeAttachment): Promise<void> {
  if (!confirm(`确认删除附件“${attachment.file_name}”？`)) return
  try {
    await outcomeApi.deleteDigitalProjectOutcomeAttachment(outcome.id, attachment.id)
    await loadData()
  } catch (e) {
    showToast('附件删除失败：' + errMsg(e))
  }
}

function resetFilters(): void {
  filters.value = { keyword: '', constructionUnitId: null }
  loadData()
}

onMounted(() => {
  resetForm()
  loadData()
})
</script>

<template>
  <section class="ui-page ui-rollout digital-project-outcomes">
    <div class="project-toolbar ui-toolbar"><h2 class="ui-inline-title">项目建设成效</h2>
      <div class="project-filters">
        <input v-model="filters.keyword" class="ui-field filter-input keyword" type="text" placeholder="搜索材料名称/主要内容" @keydown.enter="loadData" />
        <select v-model="filters.constructionUnitId" class="ui-field filter-input" @change="loadData">
          <option :value="null">全部编写单位</option>
          <option v-for="unit in units" :key="unit.id" :value="unit.id">{{ unit.name }}</option>
        </select>
        <button class="filter-btn ui-button" type="button" @click="loadData">查询</button>
        <button class="filter-btn ghost ui-button" type="button" @click="resetFilters">重置</button>
      </div>
      <button v-if="canCreate" class="primary-btn ui-button ui-button-primary" type="button" @click="openCreateForm">新建</button>
    </div>

    <div v-if="loading" class="project-state">加载中...</div>
    <div v-else-if="outcomes.length === 0" class="project-state">暂无项目建设成效</div>
    <div v-else class="project-table-wrap ui-table-scroll">
      <table class="project-table ui-data-table">
        <thead>
          <tr>
            <th class="col-index">序号</th>
            <th>编写单位</th>
            <th>材料名称</th>
            <th>主要内容</th>
            <th>附件</th>
            <th class="col-actions">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(outcome, index) in outcomes" :key="outcome.id">
            <td class="col-index">{{ index + 1 }}</td>
            <td>{{ outcome.construction_unit?.name || '-' }}</td>
            <td class="project-name">{{ outcome.project_name }}</td>
            <td class="outcome-cell" :title="outcome.construction_outcome || ''">{{ outcome.construction_outcome || '-' }}</td>
            <td class="attachment-cell">
              <div class="attachment-list">
                <span v-if="outcome.attachments.length === 0" class="muted">无</span>
                <span v-for="attachment in outcome.attachments" :key="attachment.id" class="attachment-chip">
                  <span class="attachment-name" :title="attachment.file_name">{{ attachment.file_name }}</span>
                  <button v-if="canInlinePreview(attachment.file_type)" type="button" @click="openPreview(outcome, attachment)">预览</button>
                  <button type="button" @click="downloadAttachment(outcome, attachment)">下载</button>
                  <button v-if="canAttachment" class="danger" type="button" @click="removeAttachment(outcome, attachment)">删除</button>
                </span>
              </div>
              <label v-if="canAttachment" class="upload-inline">
                上传
                <input type="file" multiple accept=".pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.png,.jpg,.jpeg,.gif,.webp,.txt,.csv" @change="uploadAttachment(outcome, $event)" />
              </label>
            </td>
            <td class="col-actions">
              <button v-if="canSort" class="icon-btn" type="button" title="上移" :disabled="index === 0" @click="moveOutcome(index, -1)">↑</button>
              <button v-if="canSort" class="icon-btn" type="button" title="下移" :disabled="index === outcomes.length - 1" @click="moveOutcome(index, 1)">↓</button>
              <button v-if="canUpdate" class="text-btn" type="button" @click="startEdit(outcome)">编辑</button>
              <button v-if="canDelete" class="text-btn danger" type="button" @click="removeOutcome(outcome)">删除</button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <div v-if="showForm" class="modal-overlay">
      <div class="project-modal ui-dialog">
        <div class="modal-head">
          <h3>{{ editingId === null ? '新建项目建设成效' : '编辑项目建设成效' }}</h3>
          <button class="close-btn" type="button" @click="closeForm">×</button>
        </div>
        <div class="project-form">
          <label>
            <span>编写单位</span>
            <select class="ui-field" v-model="form.construction_unit_id">
              <option v-for="unit in units" :key="unit.id" :value="unit.id">{{ unit.name }}</option>
            </select>
          </label>
          <label>
            <span>材料名称</span>
            <input class="ui-field" v-model="form.project_name" type="text" maxlength="200" />
          </label>
          <label class="wide">
            <span>主要内容</span>
            <textarea class="ui-field" v-model="form.construction_outcome" rows="6" maxlength="10000"></textarea>
          </label>
          <label v-if="canAttachment" class="wide attachment-drop-field">
            <span>新增附件</span>
            <div
              class="attachment-drop-zone"
              :class="{ active: fileDragging }"
              @dragover.prevent
              @dragenter.prevent="onFileDragEnter"
              @dragleave="onFileDragLeave"
              @drop.prevent="onFileDrop"
            >
              <input type="file" multiple accept=".pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.png,.jpg,.jpeg,.gif,.webp,.txt,.csv" @change="onPendingFilesChange" />
              <span>{{ fileDragging ? '松开以上传附件' : '拖拽文件到此处，或点击选择附件' }}</span>
            </div>
          </label>
          <div v-if="editingOutcome" class="wide edit-attachments">
            <div class="edit-attachments-title">已有附件</div>
            <div v-if="editingOutcome.attachments.length === 0" class="empty-attachments">暂无附件</div>
            <div v-else class="edit-attachment-list">
              <div v-for="attachment in editingOutcome.attachments" :key="attachment.id" class="edit-attachment-item">
                <span class="attachment-name" :title="attachment.file_name">{{ attachment.file_name }}</span>
                <div class="attachment-actions">
                  <button v-if="canInlinePreview(attachment.file_type)" type="button" @click="openPreview(editingOutcome, attachment)">预览</button>
                  <button type="button" @click="downloadAttachment(editingOutcome, attachment)">下载</button>
                  <button v-if="canAttachment" class="danger" type="button" @click="removeAttachment(editingOutcome, attachment)">删除</button>
                </div>
              </div>
            </div>
          </div>
          <div v-if="pendingFiles.length > 0" class="pending-files wide">
            <span v-for="(file, index) in pendingFiles" :key="file.name + index" class="pending-file">
              {{ file.name }}
              <button type="button" @click="pendingFiles.splice(index, 1)">×</button>
            </span>
          </div>
        </div>
        <div class="modal-actions">
          <button class="filter-btn ghost ui-button" type="button" :disabled="saving" @click="closeForm">取消</button>
          <button class="primary-btn ui-button ui-button-primary" type="button" :disabled="saving" @click="saveOutcome">{{ saving ? '保存中...' : '保存' }}</button>
        </div>
      </div>
    </div>

    <AttachmentPreview
      :visible="previewVisible"
      :url="previewUrl"
      :file-name="previewName"
      :file-type="previewType"
      @close="closePreview"
    />
  </section>
</template>

<style scoped>
.digital-projects, .digital-project-outcomes { display: flex; flex-direction: column; gap: 12px; }
.project-toolbar { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 10px; border: 1px solid var(--gray-100); border-radius: var(--radius-md); background: #f8fafc; }
.project-filters { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; min-width: 0; }
.filter-input { height: 32px; border: 1px solid var(--gray-200); border-radius: var(--radius-md); padding: 0 10px; color: var(--gray-700); background: #fff; font-size: 13px; outline: none; transition: var(--transition-fast); }
.filter-input:focus { border-color: var(--primary-400); box-shadow: 0 0 0 3px rgba(47, 125, 246, .12); }
.filter-input.keyword { min-width: 240px; }
.filter-btn, .primary-btn, .text-btn, .icon-btn { height: 32px; border: 1px solid var(--gray-200); border-radius: var(--radius-sm); padding: 0 12px; background: #fff; color: var(--gray-700); cursor: pointer; font: inherit; font-size: 13px; transition: var(--transition-fast); }
.filter-btn:hover, .text-btn:hover, .icon-btn:hover:not(:disabled) { border-color: var(--primary-200); background: var(--primary-50); color: var(--primary-600); }
.primary-btn { border-color: var(--primary-600); background: var(--primary-600); color: #fff; font-weight: 650; }
.primary-btn:hover:not(:disabled) { background: var(--primary-600); border-color: var(--primary-600); }
.filter-btn.ghost { background: var(--gray-50); }
.project-state { padding: 30px; text-align: center; color: var(--gray-500); background: var(--gray-50); border: 1px dashed var(--gray-200); border-radius: var(--radius-md); }
.project-table-wrap { overflow-x: auto; border: 1px solid var(--gray-200); border-radius: var(--radius-md); background: #fff; }
.project-table { width: 100%; border-collapse: separate; border-spacing: 0; font-size: 13px; table-layout: fixed; }
.digital-projects .project-table { min-width: 1280px; }
.digital-project-outcomes .project-table { min-width: 980px; }
.project-table th, .project-table td { padding: 8px 12px; border-bottom: 1px solid var(--gray-100); vertical-align: top; text-align: left; color: var(--gray-700); line-height: 1.45; }
.project-table tbody tr:hover { background: var(--gray-50); }
.project-table th { position: sticky; top: 0; z-index: 1; background: #f3f6fb; color: var(--gray-600); font-weight: 650; white-space: nowrap; }
.project-table tbody tr:last-child td { border-bottom: none; }
.col-index { width: 58px; text-align: center; color: var(--gray-500); }
.col-actions { width: 220px; white-space: nowrap; }
.project-name { width: 180px; font-weight: 700; color: var(--gray-800); }
.intro-cell, .outcome-cell { color: var(--gray-700); }
.intro-cell span, .outcome-cell { display: -webkit-box; -webkit-line-clamp: 4; -webkit-box-orient: vertical; overflow: hidden; }
.vendor-cell { width: 126px; word-break: break-word; }
.amount-cell { text-align: right; white-space: nowrap; font-variant-numeric: tabular-nums; }
.attachment-cell { width: 270px; }
.attachment-list { display: flex; flex-direction: column; gap: 7px; }
.attachment-chip { display: grid; grid-template-columns: minmax(0, 1fr) auto auto auto; align-items: center; gap: 6px; min-width: 0; padding: 4px 0; }
.attachment-name { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--gray-700); }
.attachment-chip button, .upload-inline, .attachment-actions button { border: none; background: none; color: var(--primary-600); cursor: pointer; font-size: 12px; padding: 0; line-height: 1.4; }
.attachment-chip button:hover, .upload-inline:hover, .attachment-actions button:hover { color: var(--primary-700); text-decoration: underline; }
.attachment-chip .danger, .text-btn.danger, .attachment-actions .danger { color: var(--danger-600); }
.upload-inline { display: inline-flex; margin-top: 8px; }
.upload-inline input { display: none; }
.muted { color: var(--gray-400); }
.text-btn { padding: 0 10px; }
.icon-btn { width: 38px; padding: 0; font-size: 16px; }
.icon-btn:disabled { opacity: .35; cursor: not-allowed; }
.modal-overlay { position: fixed; inset: 0; z-index: 1000; display: flex; align-items: center; justify-content: center; padding: 24px; background: rgba(15, 23, 42, .5); }
.project-modal { width: min(920px, calc(100vw - 32px)); max-height: calc(100vh - 48px); display: flex; flex-direction: column; overflow: hidden; background: #fff; border-radius: var(--radius-lg); box-shadow: var(--shadow-xl); }
.digital-project-outcomes .project-modal { width: min(820px, calc(100vw - 32px)); }
.modal-head { display: flex; align-items: center; justify-content: space-between; padding: 16px 20px; background: #f8fafc; border-bottom: 1px solid var(--gray-100); }
.modal-head h3 { margin: 0; font-size: 18px; color: var(--gray-800); font-weight: 700; }
.close-btn { display: inline-flex; align-items: center; justify-content: center; width: 32px; height: 32px; border: none; border-radius: var(--radius-sm); background: white; color: var(--gray-500); font-size: 22px; line-height: 1; cursor: pointer; transition: var(--transition-fast); }
.close-btn:hover { background: var(--gray-100); color: var(--gray-700); }
.project-form { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; padding: 16px 20px; overflow-y: auto; }
.project-form label { display: flex; flex-direction: column; gap: 6px; min-width: 0; color: var(--gray-600); font-size: 13px; font-weight: 600; }
.project-form input, .project-form select, .project-form textarea { width: 100%; border: 1px solid var(--gray-200); border-radius: var(--radius-sm); padding: 8px 10px; color: var(--gray-700); font: inherit; font-size: 13px; background: #fff; box-sizing: border-box; outline: none; transition: var(--transition-fast); }
.project-form input:focus, .project-form select:focus, .project-form textarea:focus { border-color: var(--primary-400); box-shadow: 0 0 0 3px rgba(47, 125, 246, .12); }
.project-form textarea { min-height: 96px; resize: vertical; line-height: 1.45; }
.project-form .wide { grid-column: 1 / -1; }
.attachment-drop-field input { display: none; }
.attachment-drop-zone { min-height: 88px; border: 1px dashed var(--gray-300); border-radius: var(--radius-sm); display: grid; place-items: center; padding: 16px; color: var(--gray-600); background: #fff; cursor: pointer; transition: var(--transition-fast); text-align: center; font-size: 13px; }
.attachment-drop-zone:hover, .attachment-drop-zone.active { border-color: var(--primary-400); background: var(--primary-50); color: var(--primary-600); }
.edit-attachments { border: 1px solid var(--gray-100); border-radius: var(--radius-sm); padding: 12px; background: var(--gray-50); }
.edit-attachments-title { margin-bottom: 8px; color: var(--gray-700); font-size: 13px; font-weight: 650; }
.empty-attachments { color: var(--gray-400); font-size: 13px; }
.edit-attachment-list { display: flex; flex-direction: column; gap: 8px; }
.edit-attachment-item { display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: center; gap: 12px; padding: 8px 10px; border: 1px solid var(--gray-100); border-radius: var(--radius-sm); background: #fff; }
.attachment-actions { display: flex; align-items: center; gap: 10px; white-space: nowrap; }
.pending-files { display: flex; flex-wrap: wrap; gap: 8px; padding: 0 24px 14px; }
.pending-file { display: inline-flex; align-items: center; gap: 5px; max-width: 260px; padding: 4px 8px; border: 1px solid var(--primary-100); border-radius: 999px; background: var(--primary-50); color: var(--primary-700); font-size: 12px; }
.pending-file button { border: none; background: none; color: var(--gray-500); cursor: pointer; }
.modal-actions { display: flex; justify-content: flex-end; gap: 8px; padding: 12px 20px 16px; border-top: 1px solid var(--gray-100); }
@media (max-width: 820px) {
  .project-toolbar { align-items: stretch; flex-direction: column; }
  .project-filters { display: grid; grid-template-columns: 1fr; }
  .filter-input.keyword, .filter-input { width: 100%; min-width: 0; }
  .project-form { grid-template-columns: 1fr; }
  .edit-attachment-item { grid-template-columns: 1fr; }
  .attachment-actions { flex-wrap: wrap; }
}
</style>
