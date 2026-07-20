<script setup lang="ts">
import { getAccessToken } from '@/api/session'
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useTodoStore } from '@/stores/todo'
import { usePermissionStore } from '@/stores/permission'
import { getAttachmentUrl, reorderAttachments } from '@/api/todo'
import type { Todo, UserBrief } from '@/types/todo'
import AttachmentPreview from '@/components/AttachmentPreview.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import { showToast } from '@/composables/useToast'

const store = useTodoStore()
const permissionStore = usePermissionStore()
const canManageAssignees = computed(() =>
  permissionStore.isAdmin ||
  permissionStore.hasPermission('todo:view_dept') ||
  permissionStore.hasPermission('todo:manage_assignees'),
)
const canReturnTasks = computed(() =>
  permissionStore.isAdmin || permissionStore.hasPermission('todo:view_dept'),
)
const canAdjustWorkType = computed(() =>
  permissionStore.isAdmin || permissionStore.hasPermission('todo:view_dept'),
)

/** 安全提取错误消息，避免 [object Object] */
function errMsg(e: unknown): string {
  if (e instanceof Error) return e.message
  if (typeof e === 'string') return e
  return JSON.stringify(e)
}

async function updateWorkType(task: Todo, rawValue: string): Promise<void> {
  const nextValue = rawValue === '' ? null : Number(rawValue)
  if (nextValue === task.work_type_id) return
  try {
    await store.assignWorkType(task.id, nextValue)
  } catch (e) {
    showToast('更新工作类型失败：' + errMsg(e))
  }
}
// ===== 拖拽（事件委托到 <ul>，用 closest 找目标 <li>，避免子元素干扰）=====
// 仅通过拖拽手柄触发拖拽，避免在卡片文字区域选择文字时误触发移动
const dragSrcId = ref<number | null>(null)
const dragSnapshot = ref<number[]>([])

/** 鼠标按下拖拽手柄时，临时给父 <li> 设置 draggable，使拖拽只能从手柄发起 */
function onHandleMouseDown(e: MouseEvent) {
  const li = (e.currentTarget as HTMLElement).closest('li.task-item') as HTMLElement | null
  if (!li) return
  li.setAttribute('draggable', 'true')
}

/** 鼠标在手柄上释放（未发生拖拽）后，移除 draggable 属性 */
function onHandleMouseUp(e: MouseEvent) {
  const li = (e.currentTarget as HTMLElement).closest('li.task-item') as HTMLElement | null
  li?.removeAttribute('draggable')
}

function getLi(e: DragEvent): HTMLElement | null {
  return (e.target as HTMLElement).closest('li.task-item') as HTMLElement | null
}

function onDragStart(e: DragEvent, taskId: number) {
  dragSrcId.value = taskId
  dragSnapshot.value = store.filteredTasks.map((t) => t.id)
  e.dataTransfer!.effectAllowed = 'move'
  // 延一帧加样式，避免影响拖拽截图
  requestAnimationFrame(() => {
    const li = getLi(e)
    li?.classList.add('dragging')
  })
}

function clearTaskDragState(scope: ParentNode = document) {
  scope.querySelectorAll('li.task-item').forEach((el) => {
    el.classList.remove('dragging', 'drag-over')
    // 拖拽结束后移除 draggable，恢复文字可选中状态
    el.removeAttribute('draggable')
  })
  dragSrcId.value = null
  dragSnapshot.value = []
}

function clearAllTransientDragState() {
  clearTaskDragState()
  document.querySelectorAll('.attachment-badge.att-dragging, .attachment-badge.att-drag-over').forEach((el) => {
    el.classList.remove('att-dragging', 'att-drag-over')
  })
  document.querySelectorAll('.file-drop-active').forEach((el) => {
    el.classList.remove('file-drop-active')
  })
  attDragId.value = null
  attDragLogId.value = null
  attDragTodoId.value = null
}

function onUlDragOver(e: DragEvent) {
  if (dragSrcId.value === null) return
  e.preventDefault()
  e.dataTransfer!.dropEffect = 'move'
  const li = getLi(e)
  if (!li || !li.dataset.id) return
  const overId = parseInt(li.dataset.id)
  // 清除其他项的 drag-over，只保留当前
  document.querySelectorAll('li.task-item.drag-over').forEach((el) => {
    if (el !== li) el.classList.remove('drag-over')
  })
  if (overId !== dragSrcId.value) {
    li.classList.add('drag-over')
  }
}

function onUlDragLeave(e: DragEvent) {
  if (dragSrcId.value === null) return
  // 只在真正离开 ul 时清除（relatedTarget 不在 ul 内部）
  const ul = e.currentTarget as HTMLElement
  if (!ul.contains(e.relatedTarget as Node)) {
    ul.querySelectorAll('li.task-item.drag-over').forEach((el) => el.classList.remove('drag-over'))
  }
}

function onUlDrop(e: DragEvent) {
  if (dragSrcId.value === null) return
  e.preventDefault()
  const ul = e.currentTarget as HTMLElement
  ul.querySelectorAll('li.task-item').forEach((el) => el.classList.remove('drag-over', 'dragging'))

  const li = getLi(e)
  if (!li || !li.dataset.id) {
    clearTaskDragState(ul)
    return
  }
  const targetId = parseInt(li.dataset.id)
  if (targetId === dragSrcId.value) {
    clearTaskDragState(ul)
    return
  }

  const srcIdx = dragSnapshot.value.indexOf(dragSrcId.value)
  const dstIdx = dragSnapshot.value.indexOf(targetId)
  if (srcIdx === -1 || dstIdx === -1) {
    clearTaskDragState(ul)
    return
  }

  const newOrder = [...dragSnapshot.value]
  newOrder.splice(srcIdx, 1)
  newOrder.splice(dstIdx, 0, dragSrcId.value)

  store.reorderTasksLocally(newOrder, store.currentWeek * 1000)
  clearTaskDragState(ul)
}

function onUlDragEnd(e: DragEvent) {
  clearTaskDragState(e.currentTarget as HTMLElement)
}

onMounted(() => {
  window.addEventListener('dragend', clearAllTransientDragState)
  window.addEventListener('drop', clearAllTransientDragState)
  window.addEventListener('blur', clearAllTransientDragState)
  document.addEventListener('visibilitychange', clearAllTransientDragState)
})

onUnmounted(() => {
  window.removeEventListener('dragend', clearAllTransientDragState)
  window.removeEventListener('drop', clearAllTransientDragState)
  window.removeEventListener('blur', clearAllTransientDragState)
  document.removeEventListener('visibilitychange', clearAllTransientDragState)
})
// ===== 编辑任务文本 =====
const editingId = ref<number | null>(null)
const editingText = ref('')
const savingEdit = ref(false)

function startEdit(task: Todo) {
  editingId.value = task.id
  editingText.value = task.text
  savingEdit.value = false
}

async function confirmEdit(task: Todo) {
  if (savingEdit.value) return
  if (editingId.value !== task.id) return
  const text = editingText.value.trim()
  if (text && text !== task.text) {
    savingEdit.value = true
    await store.editTaskText(task.id, text)
  }
  editingId.value = null
  savingEdit.value = false
}

function cancelEdit() {
  editingId.value = null
}

// ===== textarea 自动撑高 =====
function resizeTextarea(el: HTMLTextAreaElement) {
  // 保存页面滚动位置，防止 height:1px 短暂塌缩导致页面跳动
  const scrollY = window.scrollY
  el.style.height = '1px'
  el.style.height = el.scrollHeight + 'px'
  window.scrollTo(0, scrollY)
}

function onTextareaInput(e: Event) {
  resizeTextarea(e.target as HTMLTextAreaElement)
}

// ===== 进度日志 =====
const addingProgressId = ref<number | null>(null)
const progressInput = ref('')
const progressFiles = ref<File[]>([])        // 新增日志时选择的多个附件

// 编辑进度日志
const editingLogId = ref<number | null>(null)
const editingLogText = ref('')
const editingLogFiles = ref<File[]>([])       // 编辑时新增附件
const expandedProgressTaskIds = ref<number[]>([])

function sortedProgressLogs(task: Todo) {
  return [...task.progress_logs].sort(
    (a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime(),
  )
}

function visibleProgressLogs(task: Todo) {
  const logs = sortedProgressLogs(task)
  return expandedProgressTaskIds.value.includes(task.id) ? logs : logs.slice(0, 3)
}

function toggleProgressLogs(taskId: number) {
  expandedProgressTaskIds.value = expandedProgressTaskIds.value.includes(taskId)
    ? expandedProgressTaskIds.value.filter((id) => id !== taskId)
    : [...expandedProgressTaskIds.value, taskId]
}

const expandedOperationTaskIds = ref<number[]>([])
function visibleOperationLogs(task: Todo) {
  const logs = [...(task.operation_logs || [])].sort(
    (a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime(),
  )
  return expandedOperationTaskIds.value.includes(task.id) ? logs : logs.slice(0, 3)
}
function toggleOperationLogs(taskId: number) {
  expandedOperationTaskIds.value = expandedOperationTaskIds.value.includes(taskId)
    ? expandedOperationTaskIds.value.filter((id) => id !== taskId)
    : [...expandedOperationTaskIds.value, taskId]
}

// 预览弹框
const previewVisible = ref(false)
const previewUrl = ref('')
const previewName = ref('')
const previewType = ref('')

// ===== 附件拖拽排序（编辑态）=====
const attDragId = ref<number | null>(null)
const attDragLogId = ref<number | null>(null)
const attDragTodoId = ref<number | null>(null)

function onAttDragStart(e: DragEvent, todoId: number, logId: number, attId: number) {
  attDragId.value = attId
  attDragLogId.value = logId
  attDragTodoId.value = todoId
  e.dataTransfer!.effectAllowed = 'move'
  requestAnimationFrame(() => {
    (e.target as HTMLElement).classList.add('att-dragging')
  })
}

function onAttDragOver(e: DragEvent, attId: number) {
  e.preventDefault()
  e.dataTransfer!.dropEffect = 'move'
  if (attId === attDragId.value) return
  const el = (e.currentTarget as HTMLElement)
  document.querySelectorAll('.attachment-badge.att-drag-over').forEach((node) => {
    if (node !== el) node.classList.remove('att-drag-over')
  })
  el.classList.add('att-drag-over')
}

function onAttDragLeave(e: DragEvent) {
  (e.currentTarget as HTMLElement).classList.remove('att-drag-over')
}

async function onAttDrop(e: DragEvent, log: { id: number; attachments: { id: number }[] }) {
  e.preventDefault()
  e.stopPropagation()
  const srcId = attDragId.value
  if (srcId === null) return
  const el = e.currentTarget as HTMLElement
  el.classList.remove('att-drag-over')
  // 找到拖放目标的 attId
  const targetId = parseInt(el.dataset.attId || '0')
  if (!targetId || targetId === srcId) return
  // 重新排列 attachments 数组
  const attachments = log.attachments
  const srcIdx = attachments.findIndex((a) => a.id === srcId)
  const dstIdx = attachments.findIndex((a) => a.id === targetId)
  if (srcIdx === -1 || dstIdx === -1) return
  const newOrder = [...attachments]
  const [moved] = newOrder.splice(srcIdx, 1)
  if (moved) newOrder.splice(dstIdx, 0, moved)
  // 立即更新本地排序
  log.attachments.splice(0, log.attachments.length, ...newOrder)
  // 发送到后端
  const items = newOrder.map((a, i) => ({ id: a.id, sort_order: i + 1 }))
  try {
    await reorderAttachments(attDragTodoId.value!, attDragLogId.value!, items)
  } catch {
    showToast('附件排序保存失败')
  }
}

function onAttDragEnd() {
  clearAllTransientDragState()
}

/** 文件扩展名到图标 class 的映射 */
function fileIconClass(ext: string | null): string {
  if (!ext) return 'icon-file'
  const e = ext.toLowerCase()
  if (e === 'pdf') return 'icon-pdf'
  if (['doc', 'docx'].includes(e)) return 'icon-word'
  if (['xls', 'xlsx', 'csv'].includes(e)) return 'icon-excel'
  if (['ppt', 'pptx'].includes(e)) return 'icon-ppt'
  if (['png', 'jpg', 'jpeg', 'gif', 'webp'].includes(e)) return 'icon-image'
  return 'icon-file'
}

/** 判断是否支持在线预览（含 Word / Excel） */
function canInlinePreview(ext: string | null): boolean {
  if (!ext) return false
  return ['pdf', 'png', 'jpg', 'jpeg', 'gif', 'webp', 'txt', 'doc', 'docx', 'xlsx', 'xls', 'csv'].includes(ext.toLowerCase())
}

/** 打开预览弹框 */
function openPreview(todoId: number, logId: number, attachmentId: number, name: string, ext: string) {
  previewUrl.value = getAttachmentUrl(todoId, logId, attachmentId, true)
  previewName.value = name || '附件'
  previewType.value = ext?.toLowerCase() || ''
  previewVisible.value = true
}

/** 关闭预览弹框 */
function closePreview() {
  previewVisible.value = false
  previewUrl.value = ''
}

/** 下载附件（带认证头，避免 <a target=_blank> 不带 token 导致 401） */
async function downloadAttachment(todoId: number, logId: number, attachmentId: number, fileName: string) {
  const url = getAttachmentUrl(todoId, logId, attachmentId, false)
  const token = getAccessToken()
  try {
    const resp = await fetch(url, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    })
    if (!resp.ok) throw new Error(`下载失败 ${resp.status}`)
    const blob = await resp.blob()
    const blobUrl = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = blobUrl
    a.download = fileName || '附件'
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    // 释放 blob URL
    setTimeout(() => URL.revokeObjectURL(blobUrl), 1000)
  } catch (e) {
    showToast('下载失败：' + errMsg(e))
  }
}

/** 编辑日志弹框出现时，等 Vue 渲染后自动撑高 */
watch(editingLogId, (newId) => {
  if (newId !== null) {
    setTimeout(() => {
      const el = document.querySelector<HTMLTextAreaElement>('.progress-log-item .progress-textarea')
      if (el) resizeTextarea(el)
    }, 0)
  }
})

function startEditLog(logId: number, content: string) {
  editingLogId.value = logId
  editingLogText.value = content
  editingLogFiles.value = []
}

async function saveEditLog(todoId: number, logId: number) {
  const content = editingLogText.value.trim()
  if (!content) { showToast('请输入当前阶段完成情况'); return }
  const files = editingLogFiles.value.length > 0 ? [...editingLogFiles.value] : undefined
  editingLogFiles.value = []
  try {
    await store.updateProgressLog(todoId, logId, content, files)
    editingLogId.value = null
  } catch (e) {
    alert('保存失败：' + errMsg(e))
  }
}

function cancelEditLog() {
  editingLogId.value = null
  editingLogText.value = ''
  editingLogFiles.value = []
}

function startAddProgress(id: number) {
  addingProgressId.value = id
  progressInput.value = ''
  progressFiles.value = []
}

async function saveProgress(id: number) {
  const content = progressInput.value.trim()
  if (!content) { showToast('请输入当前阶段完成情况'); return }
  const files = progressFiles.value.length > 0 ? [...progressFiles.value] : undefined
  progressInput.value = ''
  progressFiles.value = []
  try {
    await store.addProgressLog(id, content, files)
    addingProgressId.value = null
  } catch (e) {
    alert('保存失败：' + errMsg(e))
  }
}

function cancelProgress() {
  addingProgressId.value = null
  progressInput.value = ''
  progressFiles.value = []
}

/** 触发隐藏的 file input（通过按钮查找同一行内的 input[type=file]） */
function triggerFileInput(e: MouseEvent) {
  const row = (e.currentTarget as HTMLElement).closest('.attachment-select-row')
  const input = row?.querySelector<HTMLInputElement>('input[type="file"]')
  input?.click()
}

/** 处理新增日志时选择多个文件 */
function onProgressFileChange(e: Event) {
  const input = e.target as HTMLInputElement
  appendProgressFiles(Array.from(input.files ?? []), 'progress')
  // 清空 input 以支持重复选择
  input.value = ''
}

/** 处理编辑日志时选择多个文件 */
function onEditLogFileChange(e: Event) {
  const input = e.target as HTMLInputElement
  appendProgressFiles(Array.from(input.files ?? []), 'edit')
  input.value = ''
}

// ===== 拖拽上传文件 =====
const ALLOWED_EXTS = [
  '.pdf', '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx',
  '.png', '.jpg', '.jpeg', '.gif', '.webp', '.txt', '.csv',
  '.md', '.markdown', '.html', '.htm',
  '.zip', '.rar', '.7z', '.tar', '.gz', '.tgz', '.bz2',
]

const MIME_EXT_MAP: Record<string, string> = {
  'application/pdf': '.pdf',
  'application/msword': '.doc',
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document': '.docx',
  'application/vnd.ms-excel': '.xls',
  'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': '.xlsx',
  'application/vnd.ms-powerpoint': '.ppt',
  'application/vnd.openxmlformats-officedocument.presentationml.presentation': '.pptx',
  'image/png': '.png',
  'image/jpeg': '.jpg',
  'image/gif': '.gif',
  'image/webp': '.webp',
  'text/plain': '.txt',
  'text/csv': '.csv',
  'text/markdown': '.md',
  'text/html': '.html',
  'application/zip': '.zip',
  'application/x-zip-compressed': '.zip',
  'application/vnd.rar': '.rar',
  'application/x-rar-compressed': '.rar',
  'application/x-7z-compressed': '.7z',
  'application/x-tar': '.tar',
  'application/gzip': '.gz',
  'application/x-gzip': '.gz',
  'application/x-bzip2': '.bz2',
}

function getFileExt(fileName: string): string {
  const dotIndex = fileName.lastIndexOf('.')
  if (dotIndex < 0) return ''
  return fileName.slice(dotIndex).toLowerCase()
}

function withMimeExt(file: File): File | null {
  const ext = MIME_EXT_MAP[file.type]
  if (!ext || !ALLOWED_EXTS.includes(ext)) return null

  const baseName = file.name.trim().replace(/\.[^/.]+$/, '') || 'wechat-upload'
  return new File([file], `${baseName}${ext}`, {
    type: file.type,
    lastModified: file.lastModified || Date.now(),
  })
}

function normalizeUploadFile(file: File): File | null {
  const ext = getFileExt(file.name)
  if (ALLOWED_EXTS.includes(ext)) return file
  return withMimeExt(file)
}

function appendProgressFiles(files: File[], target: 'progress' | 'edit') {
  const validFiles = files.map(normalizeUploadFile).filter((file): file is File => Boolean(file))
  if (validFiles.length < files.length) {
    showToast(`已忽略 ${files.length - validFiles.length} 个不支持的文件`)
  }
  if (validFiles.length === 0) return

  if (target === 'progress') {
    progressFiles.value.push(...validFiles)
  } else {
    editingLogFiles.value.push(...validFiles)
  }
}

function extractDroppedFiles(dataTransfer: DataTransfer | null): File[] {
  if (!dataTransfer) return []

  const files = Array.from(dataTransfer.files ?? [])
  for (const item of Array.from(dataTransfer.items ?? [])) {
    const itemFile = item.kind === 'file' ? item.getAsFile() : null
    if (!itemFile) continue

    const exists = files.some((file) =>
      file.name === itemFile.name &&
      file.size === itemFile.size &&
      file.lastModified === itemFile.lastModified,
    )
    if (!exists) files.push(itemFile)
  }
  return files
}

function getFileDropElement(e: DragEvent): HTMLElement {
  const el = e.currentTarget as HTMLElement
  return el.closest<HTMLElement>('.progress-input-wrap, .attachment-select-row') ?? el
}

/** 拖拽进入：添加高亮样式 */
function onFileDragEnter(e: DragEvent) {
  getFileDropElement(e).classList.add('file-drop-active')
}

/** 拖拽离开：移除高亮样式（仅当真正离开容器时） */
function onFileDragLeave(e: DragEvent) {
  const el = getFileDropElement(e)
  if (!el.contains(e.relatedTarget as Node)) {
    el.classList.remove('file-drop-active')
  }
}

/** 处理文件拖放上传 */
function onFileDrop(e: DragEvent, target: 'progress' | 'edit') {
  getFileDropElement(e).classList.remove('file-drop-active')
  appendProgressFiles(extractDroppedFiles(e.dataTransfer), target)
}

/** 删除单个附件 */
async function removeAttachment(todoId: number, logId: number, attachmentId: number) {
  try {
    await store.deleteAttachment(todoId, logId, attachmentId)
  } catch (e) {
    alert('删除附件失败：' + errMsg(e))
  }
}

const deleteConfirmTask = ref<Todo | null>(null)

function openDeleteConfirm(task: Todo) {
  deleteConfirmTask.value = task
}

function cancelDeleteTask() {
  deleteConfirmTask.value = null
}

async function confirmDeleteTask() {
  if (!deleteConfirmTask.value) return
  const taskId = deleteConfirmTask.value.id
  deleteConfirmTask.value = null
  try {
    await store.removeTask(taskId)
    showToast('任务已删除')
  } catch (e) {
    showToast('删除失败：' + errMsg(e))
  }
}

// ===== 负责人管理 =====
const assigningTaskId = ref<number | null>(null)
const departmentMembers = ref<UserBrief[]>([])
const selectedAssigneeIds = ref<number[]>([])
const loadingMembers = ref(false)
const savingAssignees = ref(false)

async function openAssigneeEditor(task: Todo) {
  if (assigningTaskId.value === task.id) {
    assigningTaskId.value = null
    return
  }
  assigningTaskId.value = task.id
  selectedAssigneeIds.value = task.assignees.map((user) => user.id)
  loadingMembers.value = true
  try {
    departmentMembers.value = await store.loadDepartmentMembers(task.id)
  } catch (e) {
    assigningTaskId.value = null
    showToast('加载部门成员失败：' + errMsg(e))
  } finally {
    loadingMembers.value = false
  }
}

function toggleAssignee(userId: number, checked: boolean) {
  selectedAssigneeIds.value = checked
    ? Array.from(new Set([...selectedAssigneeIds.value, userId]))
    : selectedAssigneeIds.value.filter((id) => id !== userId)
}

async function saveAssignees(taskId: number) {
  savingAssignees.value = true
  try {
    await store.setAssignees(taskId, selectedAssigneeIds.value)
    assigningTaskId.value = null
  } catch (e) {
    showToast('保存负责人失败：' + errMsg(e))
  } finally {
    savingAssignees.value = false
  }
}

const returnConfirmTask = ref<Todo | null>(null)

function openReturnConfirm(task: Todo) {
  returnConfirmTask.value = task
}

function cancelReturnTask() {
  returnConfirmTask.value = null
}

async function confirmReturnTask() {
  if (!returnConfirmTask.value) return
  const taskId = returnConfirmTask.value.id
  returnConfirmTask.value = null
  try {
    await store.returnTaskToPending(taskId)
    showToast('任务已退回待实施')
  } catch (e) {
    showToast('退回失败：' + errMsg(e))
  }
}

// ===== 执行时长 =====
function calcDuration(startStr: string | null, endStr: string | null): string | null {
  if (!startStr || !endStr) return null
  const diffMs = new Date(endStr).getTime() - new Date(startStr).getTime()
  if (isNaN(diffMs) || diffMs < 0) return null
  const totalMins = Math.floor(diffMs / 60000)
  const days = Math.floor(totalMins / 1440)
  const hours = Math.floor((totalMins % 1440) / 60)
  const mins = totalMins % 60
  if (days > 0) return `${days} 天${hours > 0 ? ' ' + hours + ' 小时' : ''}`
  if (hours > 0) return `${hours} 小时${mins > 0 ? ' ' + mins + ' 分钟' : ''}`
  return `${mins} 分钟`
}
</script>

<template>
  <div>
    <!-- 任务列表：拖拽事件委托到 ul，避免子元素干扰 -->
    <ul
      v-if="store.paginatedTasks.length > 0"
      id="taskList"
      class="task-list"
      @dragover="store.currentFilter === 'active' && store.currentWeek !== 0 ? onUlDragOver($event) : undefined"
      @dragleave="store.currentFilter === 'active' && store.currentWeek !== 0 ? onUlDragLeave($event) : undefined"
      @drop="store.currentFilter === 'active' && store.currentWeek !== 0 ? onUlDrop($event) : undefined"
      @dragend="store.currentFilter === 'active' && store.currentWeek !== 0 ? onUlDragEnd($event) : undefined"
    >
      <li
        v-for="(task, index) in store.paginatedTasks"
        :key="task.id"
        class="task-item"
        :class="{ completed: task.completed }"
        :data-id="task.id"
        @dragstart="store.currentFilter === 'active' && store.currentWeek !== 0 ? onDragStart($event, task.id) : $event.preventDefault()"
      >

        <!-- 复选框 -->
        <input
          v-if="store.currentFilter !== 'all'"
          type="checkbox"
          class="task-checkbox"
          :checked="task.completed"
          @change="store.toggleTask(task.id, !task.completed)"
        />

        <div class="task-body">
          <!-- 标题行 -->
          <div class="task-title-row">
            <span v-if="store.currentFilter === 'all'" class="task-number">
              {{ (store.currentPage - 1) * store.PAGE_SIZE + index + 1 }}.
            </span>

            <!-- 编辑状态 -->
            <input
              v-if="editingId === task.id"
              v-model="editingText"
              class="task-edit-input"
              type="text"
              @keydown.enter="confirmEdit(task)"
              @keydown.escape="cancelEdit"
              @blur="confirmEdit(task)"
              v-focus
            />
            <span v-else class="task-text">{{ task.text }}</span>
            <span v-if="task.creator" class="task-creator" :title="task.creator.username">
              创建人：{{ task.creator.real_name || task.creator.username }}
            </span>
            <select
              v-if="canAdjustWorkType"
              class="task-work-type-select"
              :value="task.work_type_id ?? ''"
              @change="updateWorkType(task, ($event.target as HTMLSelectElement).value)"
            >
              <option value="">未分类</option>
              <option v-for="type in store.workTypes" :key="type.id" :value="type.id">{{ type.name }}</option>
            </select>
            <span v-else class="task-work-type-tag">{{ task.work_type?.name || '未分类' }}</span>

            <button
              class="edit-btn inline"
              type="button"
              @click="editingId === task.id ? confirmEdit(task) : startEdit(task)"
            >
              <svg v-if="editingId !== task.id" xmlns="http://www.w3.org/2000/svg" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>
              <svg v-else xmlns="http://www.w3.org/2000/svg" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>
            </button>

            <!-- 周几选择（进行中） -->
            <select
              v-if="store.currentFilter === 'active'"
              class="week-select"
              :value="(!task.week_day || task.week_day === 8) ? '' : task.week_day"
              @change="store.assignWeekDay(task.id, ($event.target as HTMLSelectElement).value === '' ? 8 : parseInt(($event.target as HTMLSelectElement).value))"
            >
              <option value="">持续跟进</option>
              <option v-for="d in 7" :key="d" :value="d">{{ store.WEEK_DAYS[d] }}</option>
              <option :value="9">偶尔关注</option>
            </select>
          </div>

          <!-- 负责人显示与编辑区域 -->
          <div v-if="task.assignees.length > 0 || canManageAssignees" class="task-assignees">
            <span class="assignees-label">负责人：</span>
            <span
              v-for="user in task.assignees"
              :key="user.id"
              class="assignee-tag"
              :title="user.username"
            >{{ user.real_name || user.username }}</span>
            <span v-if="task.assignees.length === 0" class="assignee-empty">未指定</span>
            <button
              v-if="canManageAssignees"
              class="assignee-edit-btn"
              type="button"
              @click="openAssigneeEditor(task)"
            >{{ assigningTaskId === task.id ? '收起' : '调整负责人' }}</button>
          </div>

          <div v-if="task.operation_logs?.length" class="operation-log-panel">
            <button class="operation-log-title" type="button" @click="toggleOperationLogs(task.id)">
              操作记录
              <span>{{ expandedOperationTaskIds.includes(task.id) ? '收起' : '展开' }}</span>
            </button>
            <div v-for="log in visibleOperationLogs(task)" :key="log.id" class="operation-log-item">
              <span class="operation-log-time">{{ log.created_at }}</span>
              <span class="operation-log-action">{{ log.action_label }}</span>
              <span class="operation-log-user">{{ log.operator?.real_name || log.operator?.username || '系统' }}</span>
              <span v-if="log.before_text || log.after_text" class="operation-log-change">
                {{ log.before_text || '-' }} → {{ log.after_text || '-' }}
              </span>
            </div>
          </div>

          <div v-if="assigningTaskId === task.id" class="assignee-editor">
            <span v-if="loadingMembers" class="assignee-loading">正在加载部门成员…</span>
            <template v-else>
              <label v-for="member in departmentMembers" :key="member.id" class="assignee-option">
                <input
                  type="checkbox"
                  :checked="selectedAssigneeIds.includes(member.id)"
                  @change="toggleAssignee(member.id, ($event.target as HTMLInputElement).checked)"
                />
                <span>{{ member.real_name || member.username }}</span>
              </label>
              <span v-if="departmentMembers.length === 0" class="assignee-empty">本部门暂无可选成员</span>
              <div class="assignee-editor-actions">
                <button type="button" class="assignee-save-btn" :disabled="savingAssignees" @click="saveAssignees(task.id)">保存</button>
                <button type="button" class="assignee-cancel-btn" @click="assigningTaskId = null">取消</button>
              </div>
            </template>
          </div>

          <!-- 进行中：开始时间 -->
          <span v-if="store.currentFilter === 'active' && task.started_at" class="task-started-at">
            开始执行于 {{ task.started_at }}
          </span>

          <!-- 进行中：进度日志 -->
          <template v-if="store.currentFilter === 'active'">
            <div v-if="task.progress_logs.length > 0" class="progress-log-list">
              <div
                v-for="(log, li) in visibleProgressLogs(task)"
                :key="log.id"
                class="progress-log-item"
              >
                <span class="progress-log-num">{{ task.progress_logs.length - li }}.</span>
                <template v-if="editingLogId === log.id">
                  <div class="progress-input-wrap" style="flex:1"
                    @dragover.prevent
                    @dragenter.prevent="onFileDragEnter"
                    @dragleave="onFileDragLeave"
                    @drop.prevent="onFileDrop($event, 'edit')"
                  >
                    <textarea
                      v-model="editingLogText"
                      class="progress-textarea"
                      @dragover.prevent.stop
                      @dragenter.prevent.stop="onFileDragEnter"
                      @dragleave.stop="onFileDragLeave"
                      @drop.prevent.stop="onFileDrop($event, 'edit')"
                      @input="onTextareaInput"
                      @keydown.ctrl.enter="saveEditLog(task.id, log.id)"
                      @keydown.escape="cancelEditLog"
                      v-focus
                    ></textarea>
                    <!-- 编辑态：已有附件列表 -->
                    <div v-if="log.attachments.length > 0" class="attachment-list-edit">
                      <div v-for="att in log.attachments" :key="att.id"
                        class="attachment-badge attachment-badge--edit"
                        draggable="true"
                        :data-att-id="att.id"
                        @dragstart="onAttDragStart($event, task.id, log.id, att.id)"
                        @dragover="onAttDragOver($event, att.id)"
                        @dragleave="onAttDragLeave"
                        @drop="onAttDrop($event, log)"
                        @dragend="onAttDragEnd"
                      >
                        <span class="att-drag-handle" title="拖拽排序">⋮⋮</span>
                        <span :class="['attachment-icon', fileIconClass(att.file_type)]"></span>
                        <span class="attachment-filename">{{ att.file_name }}</span>
                        <div class="attachment-actions">
                          <button
                            v-if="canInlinePreview(att.file_type)"
                            class="attachment-action-btn"
                            type="button"
                            @click="openPreview(task.id, log.id, att.id, att.file_name, att.file_type)"
                          >预览</button>
                          <button class="attachment-action-btn" type="button" @click="downloadAttachment(task.id, log.id, att.id, att.file_name)">下载</button>
                          <button class="attachment-action-btn attachment-del-btn" type="button" @click="removeAttachment(task.id, log.id, att.id)">删除</button>
                        </div>
                      </div>
                    </div>
                    <!-- 编辑时上传附件 -->
                    <div class="attachment-select-row"
                      @dragover.prevent.stop
                      @dragenter.prevent.stop="onFileDragEnter"
                      @dragleave.stop="onFileDragLeave"
                      @drop.prevent.stop="onFileDrop($event, 'edit')"
                    >
                      <input type="file" multiple class="attachment-file-input"
                        accept=".pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.png,.jpg,.jpeg,.gif,.webp,.txt,.csv,.md,.markdown,.html,.htm,.zip,.rar,.7z,.tar,.gz,.tgz,.bz2"
                        @change="onEditLogFileChange" />
                      <button class="attachment-pick-btn" type="button" @click="triggerFileInput($event)">
                        <svg xmlns="http://www.w3.org/2000/svg" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21.44 11.05l-9.19 9.19a6 6 0 01-8.49-8.49l9.19-9.19a4 4 0 015.66 5.66l-9.2 9.19a2 2 0 01-2.83-2.83l8.49-8.48"/></svg>
                        上传附件
                      </button>
                    </div>
                    <div v-if="editingLogFiles.length > 0" class="pending-files-list">
                      <div v-for="(f, fi) in editingLogFiles" :key="fi" class="pending-file-item">
                        <span class="pending-file-name">{{ f.name }}</span>
                        <button class="attachment-clear-btn" type="button" @click="editingLogFiles.splice(fi, 1)">&#xD7;</button>
                      </div>
                    </div>
                    <div class="progress-action-row">
                      <button class="progress-save-btn" type="button" @click="saveEditLog(task.id, log.id)">保存</button>
                      <button class="progress-cancel-btn" type="button" @click="cancelEditLog">取消</button>
                    </div>
                  </div>
                </template>
                <template v-else>
                  <div class="progress-log-main">
                    <div class="progress-log-top">
                      <span class="progress-log-content">{{ log.content }}</span>
                      <span class="progress-log-time" :class="{ 'is-updated': log.updated_at }">
                        {{ log.updated_at ? log.updated_at : log.created_at }}
                      </span>
                      <button class="progress-edit-btn" type="button" @click="startEditLog(log.id, log.content)">
                        <svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>
                      </button>
                    </div>
                    <!-- 附件展示（进行中） -->
                    <div v-if="log.attachments.length > 0" class="attachment-list">
                      <div v-for="att in log.attachments" :key="att.id" class="attachment-badge">
                        <span :class="['attachment-icon', fileIconClass(att.file_type)]"></span>
                        <span class="attachment-filename">{{ att.file_name }}</span>
                        <div class="attachment-actions">
                          <button v-if="canInlinePreview(att.file_type)" class="attachment-action-btn" type="button" @click="openPreview(task.id, log.id, att.id, att.file_name, att.file_type)">预览</button>
                          <button class="attachment-action-btn" type="button" @click="downloadAttachment(task.id, log.id, att.id, att.file_name)">下载</button>
                          <button class="attachment-action-btn attachment-del-btn" type="button" @click="removeAttachment(task.id, log.id, att.id)">删除</button>
                        </div>
                      </div>
                    </div>
                  </div>
                </template>
              </div>
              <button
                v-if="task.progress_logs.length > 3"
                class="progress-log-toggle"
                type="button"
                :title="expandedProgressTaskIds.includes(task.id) ? '收起进度日志' : '查看全部进度日志'"
                :aria-label="expandedProgressTaskIds.includes(task.id) ? '收起进度日志' : '查看全部进度日志'"
                :aria-expanded="expandedProgressTaskIds.includes(task.id)"
                @click="toggleProgressLogs(task.id)"
              >
                <span :class="{ expanded: expandedProgressTaskIds.includes(task.id) }">▼</span>
              </button>
            </div>
            <div class="progress-add-row">
              <template v-if="addingProgressId === task.id">
                <div class="progress-input-wrap"
                  @dragover.prevent
                  @dragenter.prevent="onFileDragEnter"
                  @dragleave="onFileDragLeave"
                  @drop.prevent="onFileDrop($event, 'progress')"
                >
                  <textarea
                    v-model="progressInput"
                    class="progress-textarea"
                    @dragover.prevent.stop
                    @dragenter.prevent.stop="onFileDragEnter"
                    @dragleave.stop="onFileDragLeave"
                    @drop.prevent.stop="onFileDrop($event, 'progress')"
                    @input="onTextareaInput"
                    placeholder="请输入当前阶段完成情况（Ctrl+Enter 保存）..."
                    @keydown.ctrl.enter="saveProgress(task.id)"
                    @keydown.escape="cancelProgress"
                    v-focus
                  ></textarea>
                  <!-- 附件选择行 -->
                  <div class="attachment-select-row"
                    @dragover.prevent.stop
                    @dragenter.prevent.stop="onFileDragEnter"
                    @dragleave.stop="onFileDragLeave"
                    @drop.prevent.stop="onFileDrop($event, 'progress')"
                  >
                    <input type="file" multiple class="attachment-file-input"
                      accept=".pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.png,.jpg,.jpeg,.gif,.webp,.txt,.csv,.md,.markdown,.html,.htm,.zip,.rar,.7z,.tar,.gz,.tgz,.bz2"
                      @change="onProgressFileChange" />
                    <button class="attachment-pick-btn" type="button" @click="triggerFileInput($event)">
                      <svg xmlns="http://www.w3.org/2000/svg" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21.44 11.05l-9.19 9.19a6 6 0 01-8.49-8.49l9.19-9.19a4 4 0 015.66 5.66l-9.2 9.19a2 2 0 01-2.83-2.83l8.49-8.48"/></svg>
                      上传附件
                    </button>
                  </div>
                  <div v-if="progressFiles.length > 0" class="pending-files-list">
                    <div v-for="(f, fi) in progressFiles" :key="fi" class="pending-file-item">
                      <span class="pending-file-name">{{ f.name }}</span>
                      <button class="attachment-clear-btn" type="button" @click="progressFiles.splice(fi, 1)">&#xD7;</button>
                    </div>
                  </div>
                  <div class="progress-action-row">
                    <button class="progress-save-btn" type="button" @click="saveProgress(task.id)">保存</button>
                    <button class="progress-cancel-btn" type="button" @click="cancelProgress">取消</button>
                  </div>
                </div>
              </template>
              <button v-else class="progress-plus-btn" type="button" @click="startAddProgress(task.id)">
                <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
              </button>
            </div>
          </template>

          <!-- 已完成：时间、时长、进度日志 -->
          <template v-if="store.currentFilter === 'completed'">
            <span v-if="task.week_day" class="week-tag">{{ store.WEEK_DAYS[task.week_day] }}</span>
            <div v-if="task.started_at || task.completed_at" class="task-time-row">
              <span v-if="task.started_at" class="task-started-at">开始：{{ task.started_at }}</span>
              <span v-if="task.completed_at" class="task-completed-at">完成：{{ task.completed_at }}</span>
            </div>
            <span v-if="calcDuration(task.started_at, task.completed_at)" class="task-duration">
              执行时长：{{ calcDuration(task.started_at, task.completed_at) }}
            </span>
            <div v-if="task.progress_logs.length > 0" class="progress-log-list">
              <div
                v-for="(log, li) in [...task.progress_logs].sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime())"
                :key="log.id"
                class="progress-log-item"
              >
                <span class="progress-log-num">{{ task.progress_logs.length - li }}.</span>
                <template v-if="editingLogId === log.id">
                  <div class="progress-input-wrap" style="flex:1"
                    @dragover.prevent
                    @dragenter.prevent="onFileDragEnter"
                    @dragleave="onFileDragLeave"
                    @drop.prevent="onFileDrop($event, 'edit')"
                  >
                    <textarea
                      v-model="editingLogText"
                      class="progress-textarea"
                      @dragover.prevent.stop
                      @dragenter.prevent.stop="onFileDragEnter"
                      @dragleave.stop="onFileDragLeave"
                      @drop.prevent.stop="onFileDrop($event, 'edit')"
                      @input="onTextareaInput"
                      @keydown.ctrl.enter="saveEditLog(task.id, log.id)"
                      @keydown.escape="cancelEditLog"
                      v-focus
                    ></textarea>
                    <!-- 编辑态：已有附件列表（已完成） -->
                    <div v-if="log.attachments.length > 0" class="attachment-list-edit">
                      <div v-for="att in log.attachments" :key="att.id" class="attachment-badge attachment-badge--edit">
                        <span :class="['attachment-icon', fileIconClass(att.file_type)]"></span>
                        <span class="attachment-filename">{{ att.file_name }}</span>
                        <div class="attachment-actions">
                          <button v-if="canInlinePreview(att.file_type)" class="attachment-action-btn" type="button" @click="openPreview(task.id, log.id, att.id, att.file_name, att.file_type)">预览</button>
                          <button class="attachment-action-btn" type="button" @click="downloadAttachment(task.id, log.id, att.id, att.file_name)">下载</button>
                          <button class="attachment-action-btn attachment-del-btn" type="button" @click="removeAttachment(task.id, log.id, att.id)">删除</button>
                        </div>
                      </div>
                    </div>
                    <div class="attachment-select-row"
                      @dragover.prevent.stop
                      @dragenter.prevent.stop="onFileDragEnter"
                      @dragleave.stop="onFileDragLeave"
                      @drop.prevent.stop="onFileDrop($event, 'edit')"
                    >
                      <input type="file" multiple class="attachment-file-input"
                        accept=".pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.png,.jpg,.jpeg,.gif,.webp,.txt,.csv,.md,.markdown,.html,.htm,.zip,.rar,.7z,.tar,.gz,.tgz,.bz2"
                        @change="onEditLogFileChange" />
                      <button class="attachment-pick-btn" type="button" @click="triggerFileInput($event)">
                        <svg xmlns="http://www.w3.org/2000/svg" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21.44 11.05l-9.19 9.19a6 6 0 01-8.49-8.49l9.19-9.19a4 4 0 015.66 5.66l-9.2 9.19a2 2 0 01-2.83-2.83l8.49-8.48"/></svg>
                        上传附件
                      </button>
                    </div>
                    <div v-if="editingLogFiles.length > 0" class="pending-files-list">
                      <div v-for="(f, fi) in editingLogFiles" :key="fi" class="pending-file-item">
                        <span class="pending-file-name">{{ f.name }}</span>
                        <button class="attachment-clear-btn" type="button" @click="editingLogFiles.splice(fi, 1)">&#xD7;</button>
                      </div>
                    </div>
                    <div class="progress-action-row">
                      <button class="progress-save-btn" type="button" @click="saveEditLog(task.id, log.id)">保存</button>
                      <button class="progress-cancel-btn" type="button" @click="cancelEditLog">取消</button>
                    </div>
                  </div>
                </template>
                <template v-else>
                  <div class="progress-log-main">
                    <div class="progress-log-top">
                      <span class="progress-log-content">{{ log.content }}</span>
                      <span class="progress-log-time" :class="{ 'is-updated': log.updated_at }">
                        {{ log.updated_at ? log.updated_at : log.created_at }}
                      </span>
                      <button class="progress-edit-btn" type="button" @click="startEditLog(log.id, log.content)">
                        <svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>
                      </button>
                    </div>
                    <!-- 附件展示（已完成） -->
                    <div v-if="log.attachments.length > 0" class="attachment-list">
                      <div v-for="att in log.attachments" :key="att.id" class="attachment-badge">
                        <span :class="['attachment-icon', fileIconClass(att.file_type)]"></span>
                        <span class="attachment-filename">{{ att.file_name }}</span>
                        <button v-if="canInlinePreview(att.file_type)" class="attachment-action-btn" type="button" @click="openPreview(task.id, log.id, att.id, att.file_name, att.file_type)">预览</button>
                        <button class="attachment-action-btn" type="button" @click="downloadAttachment(task.id, log.id, att.id, att.file_name)">下载</button>
                      </div>
                    </div>
                  </div>
                </template>
              </div>
            </div>
          </template>
        </div>

        <!-- 待办：开始执行 + 删除 -->
        <template v-if="store.currentFilter === 'all'">
          <button class="start-btn" type="button" @click="store.activateTask(task.id)">开始执行</button>
          <button class="delete-btn" type="button" @click="openDeleteConfirm(task)">
            <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"></polyline><path d="M19 6v14a2 2 0 01-2 2H7a2 2 0 01-2-2V6m3 0V4a2 2 0 012-2h4a2 2 0 012 2v2"></path></svg>
          </button>
        </template>

        <button
          v-if="store.currentFilter === 'active' && task.progress_logs.length === 0 && canReturnTasks"
          class="return-btn"
          type="button"
          @click="openReturnConfirm(task)"
        >退回待实施</button>

        <!-- 拖拽手柄：绝对定位到卡片右上角，仅在手柄上 mousedown 才激活拖拽 -->
        <span
          v-if="store.currentFilter === 'active' && store.currentWeek !== 0"
          class="drag-handle"
          @mousedown="onHandleMouseDown"
          @mouseup="onHandleMouseUp"
        >
          <svg xmlns="http://www.w3.org/2000/svg" width="72" height="72" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
            <!-- 手掌 -->
            <path d="M18 11V8a2 2 0 0 0-4 0v3" />
            <path d="M14 11V7a2 2 0 0 0-4 0v4" />
            <path d="M10 11V9a2 2 0 0 0-4 0v5" />
            <!-- 四根手指并拢 + 手掌底部 -->
            <path d="M6 14v1a6 6 0 0 0 6 6h0a6 6 0 0 0 6-6v-4a2 2 0 0 0-4 0" />
          </svg>
        </span>
      </li>
    </ul>

    <!-- 空状态 -->
    <div v-else class="empty-state visible">
      <svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 01-2 2H5a2 2 0 01-2-2V5a2 2 0 012-2h11"/></svg>
      <p>还没有任务，添加一个开始吧！</p>
    </div>

    <!-- 分页 -->
    <div v-if="store.totalPages > 1" class="pagination">
      <button class="page-btn" :disabled="store.currentPage === 1" @click="store.setPage(1)">«</button>
      <button class="page-btn" :disabled="store.currentPage === 1" @click="store.setPage(store.currentPage - 1)">‹</button>
      <button
        v-for="p in store.totalPages"
        :key="p"
        class="page-btn"
        :class="{ active: p === store.currentPage }"
        @click="store.setPage(p)"
      >{{ p }}</button>
      <button class="page-btn" :disabled="store.currentPage === store.totalPages" @click="store.setPage(store.currentPage + 1)">›</button>
      <button class="page-btn" :disabled="store.currentPage === store.totalPages" @click="store.setPage(store.totalPages)">»</button>
    </div>

    <!-- 退回待实施确认弹窗：与 AI 周报总结使用相同样式 -->
    <div v-if="returnConfirmTask" class="history-modal-backdrop" @mousedown.self="cancelReturnTask">
      <div class="delete-confirm-modal">
        <div class="delete-confirm-icon">
          <svg xmlns="http://www.w3.org/2000/svg" width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>
        </div>
        <p class="delete-confirm-text">确定要将这条任务退回待实施吗？</p>
        <p class="delete-confirm-hint">退回后可重新开始执行</p>
        <div class="delete-confirm-actions">
          <button class="delete-cancel-btn" type="button" @click="cancelReturnTask">取消</button>
          <button class="delete-confirm-btn" type="button" @click="confirmReturnTask">确认退回</button>
        </div>
      </div>
    </div>

    <!-- 删除确认弹窗：与 AI 周报总结使用相同样式 -->
    <div v-if="deleteConfirmTask" class="history-modal-backdrop" @mousedown.self="cancelDeleteTask">
      <div class="delete-confirm-modal">
        <div class="delete-confirm-icon">
          <svg xmlns="http://www.w3.org/2000/svg" width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>
        </div>
        <p class="delete-confirm-text">确定要删除这条任务吗？</p>
        <p class="delete-confirm-hint">删除后会进入回收站，可由管理员或部门负责人恢复</p>
        <div class="delete-confirm-actions">
          <button class="delete-cancel-btn" type="button" @click="cancelDeleteTask">取消</button>
          <button class="delete-confirm-btn" type="button" @click="confirmDeleteTask">确认删除</button>
        </div>
      </div>
    </div>

    <!-- 附件预览弹框 -->
    <AttachmentPreview
      :visible="previewVisible"
      :url="previewUrl"
      :file-name="previewName"
      :file-type="previewType"
      @close="closePreview"
    />
  </div>
</template>
