<script setup lang="ts">
import { getAccessToken } from '@/api/session'
import { computed, nextTick, onMounted, ref } from 'vue'
import AttachmentPreview from '@/components/AttachmentPreview.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import YearDropdown from '@/components/YearDropdown.vue'
import { showToast } from '@/composables/useToast'
import { usePermissionStore } from '@/stores/permission'
import * as digitalProjectApi from '@/api/digitalProject'
import type { ConstructionUnit, DigitalProject, DigitalProjectAttachment, DigitalProjectPayload, ProjectProgressType, ProjectType } from '@/types/digitalProject'

const permissionStore = usePermissionStore()
const projects = ref<DigitalProject[]>([])
const units = ref<ConstructionUnit[]>([])
const progressTypes = ref<ProjectProgressType[]>([])
const projectTypes = ref<ProjectType[]>([])
const loading = ref(false)
const saving = ref(false)
const showForm = ref(false)
const editingId = ref<number | null>(null)
const pendingFiles = ref<File[]>([])
const filters = ref({ keyword: '', constructionUnitId: null as number | null, progressId: null as number | null, projectTypeId: null as number | null, startYear: null as number | null, endYear: null as number | null })
const selectedProjectId = ref<number | null>(null)
const deleteTarget = ref<DigitalProject | null>(null)
const deleting = ref(false)
const selectedProject = computed(() => projects.value.find(project => project.id === selectedProjectId.value))
const currentYear = new Date().getFullYear()
const yearOptions = [
  ...Array.from({ length: currentYear - 1900 + 1 }, (_, index) => currentYear - index),
  ...Array.from({ length: 10 }, (_, index) => currentYear + index + 1),
]
const totals = computed(() => {
  // Sum hundredths of a ten-thousand yuan to avoid fractional display drift.
  const budget = projects.value.reduce((sum, project) => sum + Math.round(Number(project.budget_amount ?? 0) * 100), 0)
  const contract = projects.value.reduce((sum, project) => sum + Math.round(Number(project.contract_amount ?? 0) * 100), 0)
  return { budget: budget / 100, contract: contract / 100 }
})
let loadVersion = 0
const form = ref({
  construction_unit_id: null as number | null,
  project_name: '',
  project_type_id: null as number | null,
  system_intro: '',
  vendor: '',
  project_progress_id: null as number | null,
  start_date: '',
  end_date: '',
  budget_amount: null as number | null,
  contract_amount: null as number | null,
})
const previewVisible = ref(false)
const previewUrl = ref('')
const previewName = ref('')
const previewType = ref('')
const attachmentProjectId = ref<number | null>(null)
const attachmentCloseButton = ref<HTMLButtonElement | null>(null)
let attachmentTrigger: HTMLButtonElement | null = null
const attachmentProject = computed(() => projects.value.find((project) => project.id === attachmentProjectId.value) ?? null)
const draggingProjectId = ref<number | null>(null)
const dragOverProjectId = ref<number | null>(null)

const canCreate = computed(() => permissionStore.isAdmin || permissionStore.hasPermission('digital_project:create'))
const canUpdate = computed(() => permissionStore.isAdmin || permissionStore.hasPermission('digital_project:update'))
const canDelete = computed(() => permissionStore.isAdmin || permissionStore.hasPermission('digital_project:delete'))
const canSort = computed(() => permissionStore.isAdmin || permissionStore.hasPermission('digital_project:sort'))
const canAttachment = computed(() => permissionStore.isAdmin || permissionStore.hasPermission('digital_project:attachment'))
const editingProject = computed(() => projects.value.find((project) => project.id === editingId.value) ?? null)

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
    project_type_id: null as number | null,
    system_intro: '',
    vendor: '',
    project_progress_id: null as number | null,
    start_date: '',
    end_date: '',
    budget_amount: null,
    contract_amount: null,
  }
}

function toMonthInput(value: string | null): string {
  return value ? value.slice(0, 7) : ''
}

function toDatePayload(value: string): string | null {
  return value ? value + '-01' : null
}

function formatMonth(value: string | null): string {
  return value ? value.slice(0, 7) : '-'
}

function openCreateForm(): void {
  resetForm()
  showForm.value = true
}

function startEdit(project: DigitalProject): void {
  editingId.value = project.id
  pendingFiles.value = []
  form.value = {
    construction_unit_id: project.construction_unit_id,
    project_name: project.project_name,
    project_type_id: project.project_type_id,
    system_intro: project.system_intro || '',
    vendor: project.vendor || '',
    project_progress_id: project.project_progress_id,
    start_date: toMonthInput(project.start_date),
    end_date: toMonthInput(project.end_date),
    budget_amount: project.budget_amount === null ? null : Number(project.budget_amount),
    contract_amount: project.contract_amount === null ? null : Number(project.contract_amount),
  }
  showForm.value = true
}

function closeForm(): void {
  showForm.value = false
  resetForm()
}

function buildPayload(): DigitalProjectPayload | null {
  const unitId = form.value.construction_unit_id
  const name = form.value.project_name.trim()
  if (!unitId) {
    showToast('请选择建设单位')
    return null
  }
  if (!name) {
    showToast('请输入项目名称')
    return null
  }
  if (form.value.start_date && form.value.end_date && form.value.end_date < form.value.start_date) {
    showToast('项目结束时间不能早于开始时间')
    return null
  }
  return {
    construction_unit_id: unitId,
    project_name: name,
    project_type_id: form.value.project_type_id,
    system_intro: form.value.system_intro.trim() || null,
    vendor: form.value.vendor.trim() || null,
    project_progress_id: form.value.project_progress_id,
    start_date: toDatePayload(form.value.start_date),
    end_date: toDatePayload(form.value.end_date),
    budget_amount: form.value.budget_amount,
    contract_amount: form.value.contract_amount,
    sort_order: editingId.value ? undefined : projects.value.length + 1,
  }
}

async function loadData(): Promise<void> {
  const version = ++loadVersion
  loading.value = true
  selectedProjectId.value = null
  try {
    const [unitList, progressList, typeList, projectList] = await Promise.all([
      digitalProjectApi.fetchConstructionUnits(false),
      digitalProjectApi.fetchProjectProgressTypes(false),
      digitalProjectApi.fetchProjectTypes(false),
      digitalProjectApi.fetchDigitalProjects({
        construction_unit_id: filters.value.constructionUnitId,
        progress: filters.value.progressId,
        project_type_id: filters.value.projectTypeId,
        keyword: filters.value.keyword.trim() || undefined,
        start_year: filters.value.startYear,
        end_year: filters.value.endYear,
      }),
    ])
    if (version !== loadVersion) return
    units.value = unitList
    progressTypes.value = progressList
    projectTypes.value = typeList
    projects.value = projectList
    if (!form.value.construction_unit_id) form.value.construction_unit_id = unitList[0]?.id ?? null
    if (!form.value.project_progress_id) form.value.project_progress_id = progressList[0]?.id ?? null
  } catch (e) {
    if (version !== loadVersion) return
    projects.value = []
    showToast('加载项目建设情况失败：' + errMsg(e))
  } finally {
    if (version === loadVersion) loading.value = false
  }
}

async function saveProject(): Promise<void> {
  const payload = buildPayload()
  if (!payload) return
  saving.value = true
  try {
    const saved = editingId.value === null
      ? await digitalProjectApi.createDigitalProject(payload)
      : await digitalProjectApi.updateDigitalProject(editingId.value, payload)
    for (const file of pendingFiles.value) {
      await digitalProjectApi.uploadDigitalProjectAttachment(saved.id, file)
    }
    showToast(editingId.value === null ? '项目已新建' : '项目已更新', 1000)
    closeForm()
    await loadData()
  } catch (e) {
    showToast('保存失败：' + errMsg(e))
  } finally {
    saving.value = false
  }
}

function requestDelete(): void {
  if (canDelete.value && selectedProject.value && !loading.value && !deleting.value) {
    deleteTarget.value = selectedProject.value
  }
}

async function removeProject(): Promise<void> {
  const project = deleteTarget.value
  if (!canDelete.value || !project || deleting.value) return
  deleting.value = true
  try {
    await digitalProjectApi.deleteDigitalProject(project.id)
    deleteTarget.value = null
    selectedProjectId.value = null
    await loadData()
  } catch (e) {
    showToast('删除失败：' + errMsg(e))
  } finally {
    deleting.value = false
  }
}

async function saveProjectOrder(nextProjects: DigitalProject[]): Promise<void> {
  projects.value = nextProjects.map((item, idx) => ({ ...item, sort_order: idx + 1 }))
  try {
    await digitalProjectApi.reorderDigitalProjects(projects.value.map((item, idx) => ({ id: item.id, sort_order: idx + 1 })))
  } catch (e) {
    showToast('排序保存失败：' + errMsg(e))
    await loadData()
  }
}

function onProjectDragStart(project: DigitalProject, e: DragEvent): void {
  if (!canSort.value) return
  draggingProjectId.value = project.id
  e.dataTransfer?.setData('text/plain', String(project.id))
  if (e.dataTransfer) e.dataTransfer.effectAllowed = 'move'
}

function onProjectDragOver(project: DigitalProject, e: DragEvent): void {
  if (!canSort.value || draggingProjectId.value === null || draggingProjectId.value === project.id) return
  e.preventDefault()
  dragOverProjectId.value = project.id
  if (e.dataTransfer) e.dataTransfer.dropEffect = 'move'
}

async function onProjectDrop(targetProject: DigitalProject): Promise<void> {
  if (!canSort.value || draggingProjectId.value === null || draggingProjectId.value === targetProject.id) return
  const sourceIndex = projects.value.findIndex((item) => item.id === draggingProjectId.value)
  const targetIndex = projects.value.findIndex((item) => item.id === targetProject.id)
  if (sourceIndex < 0 || targetIndex < 0) return
  const next = [...projects.value]
  const [moved] = next.splice(sourceIndex, 1)
  if (!moved) return
  next.splice(targetIndex, 0, moved)
  await saveProjectOrder(next)
}

function onProjectDragEnd(): void {
  draggingProjectId.value = null
  dragOverProjectId.value = null
}

const fileDragging = ref(false)
const allowedExts = [
  '.pdf', '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx',
  '.png', '.jpg', '.jpeg', '.gif', '.webp', '.txt', '.csv',
]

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

async function uploadAttachment(project: DigitalProject, e: Event): Promise<void> {
  const files = Array.from((e.target as HTMLInputElement).files ?? [])
  ;(e.target as HTMLInputElement).value = ''
  if (files.length === 0) return
  try {
    for (const file of files) {
      await digitalProjectApi.uploadDigitalProjectAttachment(project.id, file)
    }
    await loadData()
  } catch (error) {
    showToast('附件上传失败：' + errMsg(error))
  }
}

function canInlinePreview(fileType: string): boolean {
  return ['pdf', 'png', 'jpg', 'jpeg', 'gif', 'webp', 'doc', 'docx', 'xlsx', 'xls', 'csv'].includes(fileType.toLowerCase())
}

async function openAttachments(project: DigitalProject, event: MouseEvent): Promise<void> {
  attachmentTrigger = event.currentTarget as HTMLButtonElement
  attachmentProjectId.value = project.id
  await nextTick()
  attachmentCloseButton.value?.focus()
}

function closeAttachments(): void {
  if (previewVisible.value) return
  attachmentProjectId.value = null
  attachmentTrigger?.focus()
  attachmentTrigger = null
}

function openPreview(project: DigitalProject, attachment: DigitalProjectAttachment): void {
  previewUrl.value = digitalProjectApi.getDigitalProjectAttachmentUrl(project.id, attachment.id, true)
  previewName.value = attachment.file_name
  previewType.value = attachment.file_type.toLowerCase()
  previewVisible.value = true
}

function closePreview(): void {
  previewVisible.value = false
  previewUrl.value = ''
}

async function downloadAttachment(project: DigitalProject, attachment: DigitalProjectAttachment): Promise<void> {
  const url = digitalProjectApi.getDigitalProjectAttachmentUrl(project.id, attachment.id, false)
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

async function removeAttachment(project: DigitalProject, attachment: DigitalProjectAttachment): Promise<void> {
  if (!confirm(`确认删除附件“${attachment.file_name}”？`)) return
  try {
    await digitalProjectApi.deleteDigitalProjectAttachment(project.id, attachment.id)
    await loadData()
  } catch (e) {
    showToast('附件删除失败：' + errMsg(e))
  }
}

function formatAmount(value: string | number | null): string {
  if (value === null || value === undefined || value === '') return '-'
  const numberValue = Number(value)
  return Number.isFinite(numberValue) ? numberValue.toLocaleString(undefined, { maximumFractionDigits: 2 }) : String(value)
}


function resetFilters(): void {
  filters.value = { keyword: '', constructionUnitId: null, progressId: null, projectTypeId: null, startYear: null, endYear: null }
  loadData()
}

onMounted(() => {
  resetForm()
  loadData()
})
</script>

<template>
  <section class="ui-page ui-rollout digital-projects">
    <div class="project-toolbar ui-toolbar"><h2 class="ui-inline-title">项目建设情况</h2>
      <div class="project-filters">
        <input v-model="filters.keyword" class="ui-field filter-input keyword" type="text" placeholder="模糊搜索项目名称或厂家" aria-label="模糊搜索项目名称或厂家" @keydown.enter="loadData" />
        <select v-model="filters.constructionUnitId" class="ui-field filter-input" @change="loadData">
          <option :value="null">全部建设单位</option>
          <option v-for="unit in units" :key="unit.id" :value="unit.id">{{ unit.name }}</option>
        </select>
        <select v-model="filters.projectTypeId" class="ui-field filter-input" aria-label="项目类型" @change="loadData">
          <option :value="null">全部项目类型</option>
          <option v-for="type in projectTypes" :key="type.id" :value="type.id">{{ type.name }}</option>
        </select>
        <select v-model="filters.progressId" class="ui-field filter-input" @change="loadData">
          <option :value="null">全部项目进度</option>
          <option v-for="progress in progressTypes" :key="progress.id" :value="progress.id">{{ progress.name }}</option>
        </select>
        <YearDropdown v-model="filters.startYear" label="全部开始年份" :years="yearOptions" @change="loadData" />
        <YearDropdown v-model="filters.endYear" label="全部结束年份" :years="yearOptions" @change="loadData" />
        <button class="filter-btn ui-button" type="button" @click="loadData">查询</button>
        <button class="filter-btn ghost ui-button" type="button" @click="resetFilters">重置</button>
      </div>
      <div class="project-toolbar-actions">
        <button v-if="canCreate" class="primary-btn ui-button ui-button-primary" type="button" @click="openCreateForm">新建</button>
        <button v-if="canDelete" class="filter-btn danger ui-button" type="button" :disabled="!selectedProject || loading || deleting" @click="requestDelete">删除</button>
      </div>
    </div>

    <div v-if="loading" class="project-state">加载中...</div>
    <div v-else-if="projects.length === 0" class="project-state">暂无项目建设情况</div>
    <div v-else class="project-table-wrap ui-table-scroll">
      <table class="project-table ui-data-table">
        <colgroup>
          <col v-if="canDelete" class="col-select-width" />
          <col class="col-index-width" />
          <col class="col-unit-width" />
          <col class="col-name-width" />
          <col class="col-intro-width" />
          <col class="col-attachment-width" />
          <col class="col-type-width" />
          <col class="col-vendor-width" />
          <col class="col-progress-width" />
          <col class="col-date-width" />
          <col class="col-date-width" />
          <col class="col-money-width" />
          <col class="col-money-width" />
        </colgroup>
        <thead>
          <tr>
            <th v-if="canDelete" scope="col">选择</th>
            <th class="col-index">序号</th>
            <th>建设单位</th>
            <th>项目名称</th>
            <th>系统介绍</th>
            <th>附件</th>
            <th>项目类型</th>
            <th>厂家</th>
            <th>项目进度</th>
            <th>项目开始时间</th>
            <th>项目结束时间</th>
            <th>预算（万元）</th>
            <th>合同（万元）</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="(project, index) in projects"
            :key="project.id"
            :class="{ dragging: draggingProjectId === project.id, 'drag-over': dragOverProjectId === project.id, 'is-selected': selectedProjectId === project.id }"
            @dragover="onProjectDragOver(project, $event)"
            @drop.prevent="onProjectDrop(project)"
            @dragend="onProjectDragEnd"
            @dragleave="dragOverProjectId = null"
          >
            <td v-if="canDelete" class="select-cell">
              <input v-model="selectedProjectId" type="radio" name="selected-digital-project" :value="project.id" :aria-label="`选择项目：${project.project_name}`" :disabled="deleting" />
            </td>
            <td class="col-index" :class="{ 'sort-handle': canSort }" :draggable="canSort" :title="canSort ? '拖拽序号调整排序' : ''" @dragstart.stop="onProjectDragStart(project, $event)">{{ index + 1 }}</td>
            <td class="unit-cell" :title="project.construction_unit?.name || ''">{{ project.construction_unit?.name || '-' }}</td>
            <td class="project-name">
              <button v-if="canUpdate" class="project-name-link" type="button" :aria-label="`编辑项目：${project.project_name}`" @click="startEdit(project)">{{ project.project_name }}</button>
              <span v-else>{{ project.project_name }}</span>
            </td>
            <td class="intro-cell" :title="project.system_intro || ''"><div class="intro-scroll" tabindex="0">{{ project.system_intro || '-' }}</div></td>
            <td class="attachment-cell">
              <button
                v-if="project.attachments.length > 0"
                class="attachment-count"
                type="button"
                aria-haspopup="dialog"
                :aria-label="`${project.project_name}：查看 ${project.attachments.length} 个附件`"
                @click="openAttachments(project, $event)"
              >附件（{{ project.attachments.length }}）</button>
              <span v-else class="muted">—</span>
            </td>
            <td>{{ project.project_type?.name || '-' }}</td>
            <td class="vendor-cell" :title="project.vendor || ''">{{ project.vendor || '-' }}</td>
            <td>{{ project.project_progress_type?.name || project.project_progress || '-' }}</td>
            <td>{{ formatMonth(project.start_date) }}</td>
            <td>{{ formatMonth(project.end_date) }}</td>
            <td class="amount-cell">{{ formatAmount(project.budget_amount) }}</td>
            <td class="amount-cell">{{ formatAmount(project.contract_amount) }}</td>
          </tr>
        </tbody>
      </table>
    </div>

    <div v-if="!loading" class="project-totals" role="status">
      <span>当前查询结果：共 <strong>{{ projects.length }}</strong> 个项目</span>
      <span>预算合计（万元）：<strong>{{ formatAmount(totals.budget) }}</strong></span>
      <span>合同合计（万元）：<strong>{{ formatAmount(totals.contract) }}</strong></span>
    </div>

    <ConfirmDialog
      :visible="deleteTarget !== null"
      :message="`确定要删除项目“${deleteTarget?.project_name ?? ''}”吗？`"
      hint="删除后将从项目列表中移除，请谨慎操作"
      :confirm-text="deleting ? '删除中…' : '确认删除'"
      :busy="deleting"
      @cancel="deleteTarget = null"
      @confirm="removeProject"
    />

    <div v-if="attachmentProject" class="modal-overlay" @click.self="closeAttachments" @keydown.esc.stop.prevent="closeAttachments">
      <div class="project-modal attachment-modal ui-dialog" role="dialog" aria-modal="true" aria-labelledby="project-attachments-title">
        <div class="modal-head">
          <h3 id="project-attachments-title">项目附件（{{ attachmentProject.attachments.length }}）</h3>
          <button ref="attachmentCloseButton" class="close-btn" type="button" aria-label="关闭附件列表" @click="closeAttachments">×</button>
        </div>
        <div class="attachment-modal-body">
          <p class="attachment-project-name">{{ attachmentProject.project_name }}</p>
          <div v-if="attachmentProject.attachments.length === 0" class="empty-attachments">暂无附件</div>
          <div v-else class="edit-attachment-list">
            <div v-for="attachment in attachmentProject.attachments" :key="attachment.id" class="edit-attachment-item">
              <span class="attachment-file-name">{{ attachment.file_name }}</span>
              <div class="attachment-actions">
                <button v-if="canInlinePreview(attachment.file_type)" type="button" @click="openPreview(attachmentProject, attachment)">预览</button>
                <button type="button" @click="downloadAttachment(attachmentProject, attachment)">下载</button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div v-if="showForm" class="modal-overlay">
      <div class="project-modal ui-dialog">
        <div class="modal-head">
          <h3>{{ editingId === null ? '新建项目建设情况' : '编辑项目建设情况' }}</h3>
          <button class="close-btn" type="button" @click="closeForm">×</button>
        </div>
        <div class="project-form">
          <label>
            <span>建设单位</span>
            <select class="ui-field" v-model="form.construction_unit_id">
              <option v-for="unit in units" :key="unit.id" :value="unit.id">{{ unit.name }}</option>
            </select>
          </label>
          <label>
            <span>项目名称</span>
            <input class="ui-field" v-model="form.project_name" type="text" maxlength="200" />
          </label>
          <label>
            <span>项目类型</span>
            <select class="ui-field" v-model="form.project_type_id">
              <option :value="null">请选择项目类型</option>
              <option v-for="type in projectTypes" :key="type.id" :value="type.id">{{ type.name }}</option>
            </select>
          </label>
          <label>
            <span>厂家</span>
            <input class="ui-field" v-model="form.vendor" type="text" maxlength="200" />
          </label>
          <label>
            <span>项目进度</span>
            <select class="ui-field" v-model="form.project_progress_id">
              <option :value="null">请选择项目进度</option>
              <option v-for="progress in progressTypes" :key="progress.id" :value="progress.id">{{ progress.name }}</option>
            </select>
          </label>
          <label>
            <span>项目开始时间</span>
            <input class="ui-field" v-model="form.start_date" type="month" />
          </label>
          <label>
            <span>项目结束时间</span>
            <input class="ui-field" v-model="form.end_date" type="month" />
          </label>
          <label>
            <span>预算（万元）</span>
            <input class="ui-field" v-model.number="form.budget_amount" type="number" min="0" step="0.01" />
          </label>
          <label>
            <span>合同（万元）</span>
            <input class="ui-field" v-model.number="form.contract_amount" type="number" min="0" step="0.01" />
          </label>
          <label class="wide">
            <span>系统介绍</span>
            <textarea class="ui-field" v-model="form.system_intro" rows="5" maxlength="5000"></textarea>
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
          <div v-if="editingProject" class="wide edit-attachments">
            <div class="edit-attachments-title">已有附件</div>
            <div v-if="editingProject.attachments.length === 0" class="empty-attachments">暂无附件</div>
            <div v-else class="edit-attachment-list">
              <div v-for="attachment in editingProject.attachments" :key="attachment.id" class="edit-attachment-item">
                <span class="attachment-name" :title="attachment.file_name">{{ attachment.file_name }}</span>
                <div class="attachment-actions">
                  <button v-if="canInlinePreview(attachment.file_type)" type="button" @click="openPreview(editingProject, attachment)">预览</button>
                  <button type="button" @click="downloadAttachment(editingProject, attachment)">下载</button>
                  <button v-if="canAttachment" class="danger" type="button" @click="removeAttachment(editingProject, attachment)">删除</button>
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
          <button class="primary-btn ui-button ui-button-primary" type="button" :disabled="saving" @click="saveProject">{{ saving ? '保存中...' : '保存' }}</button>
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
.project-toolbar-actions { display: flex; gap: 8px; flex-shrink: 0; }
.filter-btn.danger { color: var(--danger-600); }
.filter-btn:disabled { opacity: .45; cursor: not-allowed; }
.col-select-width { width: 52px; }
.select-cell { text-align: center; }
.select-cell input { cursor: pointer; accent-color: var(--primary-600); }
.project-table tr.is-selected td { background: var(--primary-50); }
.project-name-link { border: 0; padding: 0; background: none; font: inherit; color: var(--primary-600); text-align: left; cursor: pointer; overflow-wrap: anywhere; }
.project-name-link:hover { text-decoration: underline; }
.project-name-link:focus-visible { outline: 2px solid var(--primary-400); outline-offset: 3px; }
.project-totals { display: flex; flex-wrap: wrap; gap: 12px 28px; padding: 14px 16px; border: 1px solid var(--gray-200); border-radius: var(--radius-md); background: var(--gray-50); color: var(--gray-700); font-size: 13px; }
.project-totals strong { font-variant-numeric: tabular-nums; }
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
.project-state { padding: 30px; text-align: center; color: var(--gray-500); background: var(--gray-50); border: 1px dashed var(--gray-200); border-radius: 10px; }
.project-table-wrap { max-height: calc(100vh - 250px); overflow: auto; border: 1px solid var(--gray-200); border-radius: var(--radius-md); background: #fff; }
.project-table { width: 100%; border-collapse: separate; border-spacing: 0; font-size: 13px; table-layout: fixed; }
.digital-projects .project-table { min-width: 1940px; }
.digital-project-outcomes .project-table { min-width: 980px; }
.project-table th, .project-table td { padding: 8px 12px; border-bottom: 1px solid var(--gray-100); vertical-align: top; text-align: left; color: var(--gray-700); line-height: 1.45; }
.digital-projects.ui-page.ui-rollout .project-table td { padding-top: 15px; padding-bottom: 15px; }
.project-table tbody tr:hover { background: var(--gray-50); }
.digital-projects .project-table tbody td { user-select: text; }
.digital-projects .project-table tbody .sort-handle { cursor: grab; user-select: none; }
.digital-projects .project-table tbody tr.dragging { opacity: .55; }
.digital-projects .project-table tbody tr.drag-over { outline: 2px solid var(--primary-300); outline-offset: -2px; background: var(--primary-50); }
.project-table th { position: sticky; top: 0; z-index: 1; background: #f3f6fb; color: var(--gray-600); font-weight: 650; white-space: nowrap; }
.project-table tbody tr:last-child td { border-bottom: none; }
.digital-projects .col-index-width { width: 48px; }
.digital-projects .col-unit-width { width: 80px; }
.digital-projects .col-name-width { width: 100px; }
.digital-projects .col-type-width { width: 110px; }
.digital-projects .col-intro-width { width: 640px; }
.digital-projects .col-attachment-width { width: 100px; }
.digital-projects .col-vendor-width { width: 150px; }
.digital-projects .col-progress-width { width: 120px; }
.digital-projects .col-date-width { width: 120px; }
.digital-projects .col-money-width { width: 115px; }
.digital-projects .col-action-width { width: 220px; }
.col-index { width: 58px; text-align: center; color: var(--gray-500); }
.col-actions { width: 220px; white-space: nowrap; }
.project-name { width: 180px; font-weight: 700; color: var(--gray-800); }
.unit-cell { word-break: break-word; color: var(--gray-700); }
.intro-cell { color: var(--gray-700); }
.outcome-cell { color: var(--gray-700); }
.intro-scroll { max-height: 115.2px; overflow-y: auto; padding-right: 6px; line-height: 1.74; outline: none; white-space: normal; word-break: break-word; }
.intro-scroll::-webkit-scrollbar { width: 6px; }
.intro-scroll::-webkit-scrollbar-thumb { background: var(--gray-300); border-radius: 999px; }
.outcome-cell { display: -webkit-box; -webkit-line-clamp: 4; -webkit-box-orient: vertical; overflow: hidden; }
.vendor-cell { width: 126px; word-break: break-word; }
.amount-cell { text-align: right; white-space: nowrap; font-variant-numeric: tabular-nums; }
.attachment-cell { width: 100px; white-space: nowrap; }
.attachment-count { border: none; background: none; color: var(--primary-600); cursor: pointer; font: inherit; padding: 0; white-space: nowrap; }
.attachment-count:hover { color: var(--primary-700); text-decoration: underline; }
.attachment-count:focus-visible { outline: 2px solid var(--primary-400); outline-offset: 3px; }
.attachment-modal { width: min(640px, calc(100vw - 32px)); }
.attachment-modal .modal-head { flex-shrink: 0; }
.attachment-modal .close-btn { flex-shrink: 0; }
.attachment-modal-body { min-height: 0; overflow-y: auto; padding: 16px 20px; }
.attachment-project-name { margin: 0 0 12px; color: var(--gray-600); overflow-wrap: anywhere; }
.attachment-file-name { min-width: 0; overflow-wrap: anywhere; color: var(--gray-700); }
.attachment-list { display: flex; flex-direction: column; gap: 7px; }
.attachment-chip { display: grid; grid-template-columns: minmax(0, 1fr) auto auto; align-items: center; gap: 8px; min-width: 0; padding: 4px 0; }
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






