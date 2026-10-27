<script setup lang="ts">
import WorkspaceToolbar from '@/components/ui/WorkspaceToolbar.vue'
import WorkspaceState from '@/components/ui/WorkspaceState.vue'
import { computed, onMounted, ref, watch } from 'vue'
import { usePersonalPlanStore } from '@/stores/personalPlan'
import { useTodoStore } from '@/stores/todo'
import type { PersonalPlanItem } from '@/types/personalPlan'
import { showToast } from '@/composables/useToast'

type ViewMode = 'week' | 'month'
const planStore = usePersonalPlanStore()
const todoStore = useTodoStore()
const mode = ref<ViewMode>('week')
const cursor = ref(new Date())
const draftDate = ref('')
const draftContent = ref('')
const draftStartTime = ref('00:00')
const draftEndTime = ref('00:00')
const copySourceItem = ref<PersonalPlanItem | null>(null)
const selectedTodoIds = ref<number[]>([])
const todoKeyword = ref('')
const draggedId = ref<number | null>(null)
const dragOverId = ref<number | null>(null)
const dragOverPosition = ref<'before' | 'after'>('before')
const deleteConfirmItem = ref<PersonalPlanItem | null>(null)
const deleting = ref(false)
const saving = ref(false)
const editingItem = ref<PersonalPlanItem | null>(null)
const editContent = ref('')
const editStartTime = ref('00:00')
const editEndTime = ref('00:00')
const editSaving = ref(false)
const togglingPlanIds = ref<number[]>([])
const expandedMonthDate = ref<string | null>(null)
const MINIMIZED_PLAN_IDS_STORAGE_KEY = 'personalPlan.minimizedItemIds'

function loadMinimizedPlanIds(): number[] {
  try {
    const raw = window.localStorage.getItem(MINIMIZED_PLAN_IDS_STORAGE_KEY)
    if (!raw) return []
    const parsed: unknown = JSON.parse(raw)
    if (!Array.isArray(parsed)) return []
    return parsed.filter((id): id is number => typeof id === 'number' && Number.isInteger(id) && id > 0)
  } catch {
    return []
  }
}

const minimizedPlanIds = ref<number[]>(loadMinimizedPlanIds())

function isPlanMinimized(itemId: number): boolean {
  return minimizedPlanIds.value.includes(itemId)
}

function togglePlanMinimized(itemId: number): void {
  minimizedPlanIds.value = isPlanMinimized(itemId)
    ? minimizedPlanIds.value.filter((id) => id !== itemId)
    : [...minimizedPlanIds.value, itemId]
  try {
    window.localStorage.setItem(MINIMIZED_PLAN_IDS_STORAGE_KEY, JSON.stringify(minimizedPlanIds.value))
  } catch {
    // 浏览器禁用本地存储时，仅保留当前页面内的最小化状态。
  }
}

function errorMessage(error: unknown): string {
  if (typeof error === 'object' && error !== null && 'response' in error) {
    const response = (error as { response?: { data?: { detail?: unknown } } }).response
    if (typeof response?.data?.detail === 'string') return response.data.detail
  }
  return error instanceof Error ? error.message : '保存计划失败，请稍后重试'
}

function dateKey(value: Date): string {
  const offset = value.getTimezoneOffset() * 60000
  return new Date(value.getTime() - offset).toISOString().slice(0, 10)
}
function startOfWeek(value: Date): Date {
  const result = new Date(value)
  const day = result.getDay() || 7
  result.setDate(result.getDate() - day + 1)
  result.setHours(12, 0, 0, 0)
  return result
}
function endOfWeek(value: Date): Date { const result = startOfWeek(value); result.setDate(result.getDate() + 6); return result }
function startOfMonth(value: Date): Date { return new Date(value.getFullYear(), value.getMonth(), 1, 12) }
function formatMonth(value: Date): string { return `${value.getFullYear()} 年 ${value.getMonth() + 1} 月` }
function formatDay(value: Date): string { return `${value.getMonth() + 1}月${value.getDate()}日` }
const range = computed(() => {
  if (mode.value === 'week') return { start: startOfWeek(cursor.value), end: endOfWeek(cursor.value) }
  const start = startOfWeek(startOfMonth(cursor.value))
  const end = new Date(start)
  end.setDate(end.getDate() + 41)
  return { start, end }
})
const rangeTitle = computed(() => mode.value === 'week'
  ? `${formatDay(range.value.start)} 至 ${formatDay(range.value.end)}` : formatMonth(cursor.value))
const weekDays = computed(() => Array.from({ length: 7 }, (_, index) => { const date = new Date(range.value.start); date.setDate(date.getDate() + index); return date }))
const monthDays = computed(() => {
  const start = startOfMonth(cursor.value); const first = startOfWeek(start); const result: Date[] = []
  for (let index = 0; index < 42; index += 1) { const date = new Date(first); date.setDate(first.getDate() + index); result.push(date) }
  return result
})
const taskOptions = computed(() => todoStore.tasks.filter((task) => !task.hidden && !task.completed))
const filteredTaskOptions = computed(() => {
  const keyword = todoKeyword.value.trim().toLowerCase()
  if (!keyword) return taskOptions.value
  return taskOptions.value.filter((task) => task.text.toLowerCase().includes(keyword) || (task.task_no ?? '').toLowerCase().includes(keyword))
})
function itemsFor(date: Date): PersonalPlanItem[] { const key = dateKey(date); return planStore.items.filter((item) => item.plan_date === key).sort((a, b) => a.sort_order - b.sort_order || a.id - b.id) }
function isMonthDateExpanded(date: Date): boolean { return expandedMonthDate.value === dateKey(date) }
function visibleMonthItems(date: Date): PersonalPlanItem[] {
  const items = itemsFor(date)
  return isMonthDateExpanded(date) ? items : items.slice(0, 3)
}
function toggleMonthDate(date: Date): void {
  const key = dateKey(date)
  expandedMonthDate.value = expandedMonthDate.value === key ? null : key
}
function isToday(date: Date): boolean { return dateKey(date) === dateKey(new Date()) }
function isCurrentMonth(date: Date): boolean { return date.getMonth() === cursor.value.getMonth() }
function formatWeekDay(index: number): string { return ['周一', '周二', '周三', '周四', '周五', '周六', '周日'][index] ?? '' }
/** 时间段以分钟为单位展示；数据库中的秒数固定忽略。 */
function normalizeTime(value: string | null): string { return value ? value.slice(0, 5) : '' }
function unsetDefaultTimeRange(startTime: string, endTime: string): { startTime: string; endTime: string } {
  return startTime === '00:00' && endTime === '00:00' ? { startTime: '', endTime: '' } : { startTime, endTime }
}
function formatTimeRange(item: Pick<PersonalPlanItem, 'start_time' | 'end_time'>): string {
  return item.start_time && item.end_time ? `${normalizeTime(item.start_time)}–${normalizeTime(item.end_time)}` : ''
}
function timeRangeError(startTime: string, endTime: string): string | null {
  if (Boolean(startTime) !== Boolean(endTime)) return '开始时间和结束时间需同时填写'
  if (startTime && endTime && endTime <= startTime) return '结束时间必须晚于开始时间'
  return null
}
async function load(): Promise<void> { await planStore.load(dateKey(range.value.start), dateKey(range.value.end)) }
function previous(): void { cursor.value = new Date(cursor.value.getFullYear(), cursor.value.getMonth() + (mode.value === 'week' ? 0 : -1), cursor.value.getDate() - (mode.value === 'week' ? 7 : 0), 12) }
function next(): void { cursor.value = new Date(cursor.value.getFullYear(), cursor.value.getMonth() + (mode.value === 'week' ? 0 : 1), cursor.value.getDate() + (mode.value === 'week' ? 7 : 0), 12) }
function goToday(): void { cursor.value = new Date() }
function closeDraft(): void {
  if (saving.value) return
  draftDate.value = ''
  copySourceItem.value = null
}
function openAdd(date: Date): void {
  copySourceItem.value = null
  draftDate.value = dateKey(date)
  draftContent.value = ''
  draftStartTime.value = '00:00'
  draftEndTime.value = '00:00'
  selectedTodoIds.value = []
  todoKeyword.value = ''
}
function openCopy(item: PersonalPlanItem): void {
  const nextDate = new Date(`${item.plan_date}T12:00:00`)
  nextDate.setDate(nextDate.getDate() + 1)
  copySourceItem.value = item
  draftDate.value = dateKey(nextDate)
  draftContent.value = item.content
  draftStartTime.value = normalizeTime(item.start_time) || '00:00'
  draftEndTime.value = normalizeTime(item.end_time) || '00:00'
  selectedTodoIds.value = []
  todoKeyword.value = ''
}
function toggleTodoSelection(todoId: number): void {
  selectedTodoIds.value = selectedTodoIds.value.includes(todoId)
    ? selectedTodoIds.value.filter((id) => id !== todoId)
    : [...selectedTodoIds.value, todoId]
}
function removeTodoSelection(todoId: number): void { selectedTodoIds.value = selectedTodoIds.value.filter((id) => id !== todoId) }
function selectedTodoLabel(todoId: number): string { return taskOptions.value.find((task) => task.id === todoId)?.text ?? `待办 #${todoId}` }
async function add(): Promise<void> {
  const content = draftContent.value.trim()
  const selected = taskOptions.value.filter((task) => selectedTodoIds.value.includes(task.id))
  if (!draftDate.value || (!content && selected.length === 0)) return
  const { startTime, endTime } = unsetDefaultTimeRange(draftStartTime.value, draftEndTime.value)
  const timeError = timeRangeError(startTime, endTime)
  if (timeError) { showToast(timeError); return }
  saving.value = true
  try {
    const timeRange = { start_time: startTime || null, end_time: endTime || null }
    const copySource = copySourceItem.value
    if (copySource) {
      const copiedItem = await planStore.create({
        plan_date: draftDate.value,
        content,
        todo_id: copySource.todo_id,
        ...timeRange,
      })
      if (draftDate.value === copySource.plan_date) {
        const ordered = planStore.items
          .filter((item) => item.plan_date === copySource.plan_date && item.id !== copiedItem.id)
          .sort((a, b) => a.sort_order - b.sort_order || a.id - b.id)
        const sourceIndex = ordered.findIndex((item) => item.id === copySource.id)
        ordered.splice(sourceIndex + 1, 0, copiedItem)
        await planStore.reorder(ordered.map((item, index) => ({
          id: item.id,
          plan_date: item.plan_date,
          sort_order: index + 1,
        })))
      }
    } else {
      const payloads = selected.length > 0
        ? selected.map((task) => ({ plan_date: draftDate.value, content: content || task.text, todo_id: task.id, ...timeRange }))
        : [{ plan_date: draftDate.value, content, todo_id: null, ...timeRange }]
      await Promise.all(payloads.map((payload) => planStore.create(payload)))
    }
    const successMessage = copySource
      ? draftDate.value === copySource.plan_date ? '计划已复制到原计划下一条' : `计划已复制到 ${draftDate.value}`
      : '计划已保存'
    draftDate.value = ''
    copySourceItem.value = null
    showToast(successMessage)
  } catch (error) {
    showToast(`保存计划失败：${errorMessage(error)}`)
  }
  finally { saving.value = false }
}
function requestDelete(item: PersonalPlanItem): void { deleteConfirmItem.value = item }
function cancelDelete(): void { if (!deleting.value) deleteConfirmItem.value = null }
async function confirmDelete(): Promise<void> {
  if (!deleteConfirmItem.value) return
  deleting.value = true
  try {
    await planStore.remove(deleteConfirmItem.value.id)
    minimizedPlanIds.value = minimizedPlanIds.value.filter((id) => id !== deleteConfirmItem.value?.id)
    try {
      window.localStorage.setItem(MINIMIZED_PLAN_IDS_STORAGE_KEY, JSON.stringify(minimizedPlanIds.value))
    } catch {
      // 删除结果不受本地最小化状态保存失败影响。
    }
    deleteConfirmItem.value = null
    showToast('计划已删除')
  } catch (error) {
    showToast(`删除计划失败：${errorMessage(error)}`)
  } finally {
    deleting.value = false
  }
}
function openEdit(item: PersonalPlanItem): void {
  editingItem.value = item
  editContent.value = item.content
  editStartTime.value = normalizeTime(item.start_time) || '00:00'
  editEndTime.value = normalizeTime(item.end_time) || '00:00'
}
async function saveEdit(): Promise<void> {
  if (!editingItem.value || !editContent.value.trim()) return
  const { startTime, endTime } = unsetDefaultTimeRange(editStartTime.value, editEndTime.value)
  const timeError = timeRangeError(startTime, endTime)
  if (timeError) { showToast(timeError); return }
  editSaving.value = true
  try {
    await planStore.update(editingItem.value.id, {
      content: editContent.value.trim(),
      start_time: startTime || null,
      end_time: endTime || null,
    })
    editingItem.value = null
    showToast('计划内容已更新')
  }
  catch (error) { showToast(`修改计划失败：${errorMessage(error)}`) }
  finally { editSaving.value = false }
}
function isPlanToggling(itemId: number): boolean {
  return togglingPlanIds.value.includes(itemId)
}
/**
 * 切换单条计划的完成状态：完成时文字显示删除线，再次点击恢复。
 * 完成状态以计划自身为准，不影响其关联的待办事项。
 */
async function togglePlanCompleted(item: PersonalPlanItem): Promise<void> {
  if (isPlanToggling(item.id)) return
  const nextCompleted = !item.is_completed
  togglingPlanIds.value = [...togglingPlanIds.value, item.id]
  try {
    await planStore.update(item.id, { is_completed: nextCompleted })
  } catch (error) {
    showToast(`更新计划状态失败：${errorMessage(error)}`)
  } finally {
    togglingPlanIds.value = togglingPlanIds.value.filter((id) => id !== item.id)
  }
}
function startDrag(item: PersonalPlanItem): void { draggedId.value = item.id }
function endDrag(): void { draggedId.value = null; dragOverId.value = null; dragOverPosition.value = 'before' }
function markDropTarget(itemId: number, event: DragEvent): void {
  event.preventDefault()
  if (draggedId.value === null || draggedId.value === itemId) return
  const target = event.currentTarget
  if (!(target instanceof HTMLElement)) return
  const bounds = target.getBoundingClientRect()
  dragOverId.value = itemId
  dragOverPosition.value = event.clientY >= bounds.top + bounds.height / 2 ? 'after' : 'before'
}
async function reorderAt(date: Date, targetItemId: number | null = null, position: 'before' | 'after' = 'after'): Promise<void> {
  if (draggedId.value === null) return
  const dateItems = itemsFor(date).filter((item) => item.id !== draggedId.value)
  const moved = planStore.items.find((item) => item.id === draggedId.value)
  if (!moved) return
  const targetIndex = targetItemId === null ? dateItems.length : dateItems.findIndex((item) => item.id === targetItemId)
  const insertIndex = targetItemId === null ? dateItems.length : targetIndex + (position === 'after' ? 1 : 0)
  const ordered = [...dateItems]
  ordered.splice(insertIndex < 0 ? ordered.length : insertIndex, 0, moved)
  const values = ordered.map((item, index) => ({ id: item.id, plan_date: dateKey(date), sort_order: index + 1 }))
  try { await planStore.reorder(values) }
  finally { endDrag() }
}
watch([mode, cursor], load, { deep: true })
onMounted(async () => { if (!todoStore.tasks.length) await todoStore.loadTasks(); await load() })
</script>

<template>
  <section class="personal-plan-view ui-page">
    <WorkspaceToolbar title="个人计划">
      <template #context><span class="range-title ui-meta">{{ rangeTitle }}</span></template>
      <div class="plan-toolbar">
        <button class="ui-button" type="button" @click="previous">上一{{ mode === 'week' ? '周' : '月' }}</button>
        <button class="ui-button" type="button" @click="goToday">本{{ mode === 'week' ? '周' : '月' }}</button>
        <button class="ui-button" type="button" @click="next">下一{{ mode === 'week' ? '周' : '月' }}</button>
        <div class="view-tabs"><button class="ui-button" type="button" :class="{ active: mode === 'week' }" :aria-pressed="mode === 'week'" @click="mode = 'week'">周视图</button><button class="ui-button" type="button" :class="{ active: mode === 'month' }" :aria-pressed="mode === 'month'" @click="mode = 'month'">月视图</button></div>
      </div>
    </WorkspaceToolbar>
    <WorkspaceState v-if="planStore.error" kind="error" :message="planStore.error" retry @retry="load" />
    <WorkspaceState v-else-if="planStore.loading" kind="loading" message="加载计划中…" />
    <template v-else>
      <div v-if="mode === 'week'" class="week-board" tabindex="0" aria-label="周计划，默认展示周一至周五，向右滚动查看周六和周日">
        <article v-for="(date, index) in weekDays" :key="dateKey(date)" class="week-column" :class="{ today: isToday(date), weekend: index >= 5 }" @dragover.prevent @drop="reorderAt(date)">
          <header class="day-header"><div><strong>{{ formatWeekDay(index) }}</strong><span>{{ formatDay(date) }}</span><span v-if="isToday(date)" class="today-badge">当天</span></div><span v-if="itemsFor(date).length" class="day-count">{{ itemsFor(date).length }} 项</span></header>
          <div class="plan-items">
            <div v-for="item in itemsFor(date)" :key="item.id" class="plan-item" :class="{ completed: item.is_completed, minimized: isPlanMinimized(item.id), 'drop-before': dragOverId === item.id && dragOverPosition === 'before', 'drop-after': dragOverId === item.id && dragOverPosition === 'after' }" draggable="true" @dragstart="startDrag(item)" @dragend="endDrag" @dragover.stop="markDropTarget(item.id, $event)" @drop.stop="reorderAt(date, item.id, dragOverPosition)">
              <div class="item-meta"><span v-if="item.todo_id !== null" class="linked" title="关联待办">待办</span><span v-else class="linked new-plan" title="新建计划">新建</span><span v-if="formatTimeRange(item)" class="item-time">{{ formatTimeRange(item) }}</span><div class="item-menu"><button type="button" class="more-button minimize-plan-button" :aria-label="isPlanMinimized(item.id) ? '展开计划' : '最小化计划'" :aria-expanded="!isPlanMinimized(item.id)" :title="isPlanMinimized(item.id) ? '展开计划' : '最小化计划'" @pointerdown.stop @click.stop="togglePlanMinimized(item.id)"><svg :class="{ expanded: isPlanMinimized(item.id) }" xmlns="http://www.w3.org/2000/svg" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"/></svg></button><button type="button" class="check" :class="{ checked: item.is_completed }" :aria-pressed="item.is_completed" :aria-label="item.is_completed ? '恢复为未完成' : '标记为已完成'" :title="item.is_completed ? '恢复为未完成' : '标记为已完成'" :disabled="isPlanToggling(item.id)" @pointerdown.stop @click.stop="togglePlanCompleted(item)"><svg v-if="item.is_completed" xmlns="http://www.w3.org/2000/svg" width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="20 6 9 17 4 12"/></svg></button><button type="button" class="more-button copy-plan-button" aria-label="复制计划" title="复制计划到其他日期" @click.stop="openCopy(item)"><svg xmlns="http://www.w3.org/2000/svg" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg></button><button type="button" class="more-button delete-plan-button" aria-label="删除计划" title="删除计划" @click.stop="requestDelete(item)"><svg xmlns="http://www.w3.org/2000/svg" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg></button></div></div>
              <button type="button" class="item-title" @click="openEdit(item)">{{ item.content }}</button>
            </div>
            <p v-if="!itemsFor(date).length" class="empty-day">暂无安排</p>
          </div>
          <button type="button" class="add-link" @click="openAdd(date)"><span aria-hidden="true">＋</span> 添加计划</button>
        </article>
      </div>
      <div v-else class="calendar-scroll" tabindex="0" aria-label="月计划，可横向滚动"><div class="month-calendar">
        <div v-for="name in ['一', '二', '三', '四', '五', '六', '日']" :key="name" class="month-weekday">周{{ name }}</div>
        <article v-for="date in monthDays" :key="dateKey(date)" class="month-cell" :class="{ muted: !isCurrentMonth(date), today: isToday(date), expanded: isMonthDateExpanded(date) }" @dragover.prevent @drop="reorderAt(date)">
          <header><span>{{ isCurrentMonth(date) ? date.getDate() : formatDay(date) }}</span><button type="button" title="添加计划" @click="openAdd(date)">＋</button></header>
          <div v-for="item in visibleMonthItems(date)" :key="item.id" class="month-item" :class="{ completed: item.is_completed }" draggable="true" @dragstart="startDrag(item)"><span class="month-item-text" :title="item.content"><span v-if="formatTimeRange(item)">{{ formatTimeRange(item) }} </span>{{ item.content }}</span><button type="button" class="month-check" :class="{ checked: item.is_completed }" :aria-pressed="item.is_completed" :aria-label="item.is_completed ? '恢复为未完成' : '标记为已完成'" :title="item.is_completed ? '恢复为未完成' : '标记为已完成'" :disabled="isPlanToggling(item.id)" @pointerdown.stop @click.stop="togglePlanCompleted(item)"><svg v-if="item.is_completed" xmlns="http://www.w3.org/2000/svg" width="8" height="8" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="20 6 9 17 4 12"/></svg></button><button type="button" aria-label="复制计划" title="复制计划到其他日期" @click.stop="openCopy(item)"><svg xmlns="http://www.w3.org/2000/svg" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg></button></div>
          <button v-if="itemsFor(date).length" type="button" class="month-more" :aria-expanded="isMonthDateExpanded(date)" @click.stop="toggleMonthDate(date)">{{ isMonthDateExpanded(date) ? '收起计划' : itemsFor(date).length > 3 ? `+${itemsFor(date).length - 3} 项 · 展开全部` : '查看完整内容' }}</button>
        </article>
      </div></div>
    </template>
    <div v-if="draftDate" class="plan-modal-backdrop" @mousedown.self="closeDraft">
      <form class="plan-modal ui-modal" @submit.prevent="add"><h3>{{ copySourceItem ? '复制计划' : `添加 ${draftDate} 计划` }}</h3><label v-if="copySourceItem">复制到日期<input class="ui-control" v-model="draftDate" type="date" required /></label><label>计划内容<textarea class="ui-control" v-model="draftContent" maxlength="11000" rows="3" placeholder="输入当天安排（可选）" autofocus /></label><div class="time-fields"><label>开始时间<input class="ui-control" v-model="draftStartTime" type="time" /></label><label>结束时间<input class="ui-control" v-model="draftEndTime" type="time" /></label></div><label v-if="!copySourceItem">关联已有待办（可多选）<input class="ui-control" v-model="todoKeyword" placeholder="输入任务名称或编号，直接选择匹配待办" /><div v-if="todoKeyword" class="todo-suggestions"><button v-for="task in filteredTaskOptions" :key="task.id" type="button" :class="{ selected: selectedTodoIds.includes(task.id) }" @click="toggleTodoSelection(task.id)"><span>{{ task.task_no ? `${task.task_no} · ` : '' }}{{ task.text }}</span><span>{{ selectedTodoIds.includes(task.id) ? '已选择' : '选择' }}</span></button><small v-if="filteredTaskOptions.length === 0">未找到匹配的待办</small></div><div v-if="selectedTodoIds.length" class="selected-todos"><span v-for="todoId in selectedTodoIds" :key="todoId">{{ selectedTodoLabel(todoId) }}<button type="button" title="移除" @click="removeTodoSelection(todoId)">×</button></span></div></label><p v-else-if="copySourceItem.todo_id !== null" class="copy-todo-hint">将保留原计划关联的待办</p><div class="modal-actions"><button class="ui-button" type="button" :disabled="saving" @click="closeDraft">取消</button><button class="ui-button ui-button-primary" type="submit" :disabled="saving || (!draftContent.trim() && selectedTodoIds.length === 0)">{{ saving ? '保存中…' : (copySourceItem ? '复制计划' : '保存') }}</button></div></form>
    </div>
    <div v-if="editingItem" class="plan-modal-backdrop" @mousedown.self="editingItem = null"><form class="plan-modal ui-modal" @submit.prevent="saveEdit"><h3>修改计划内容</h3><label>具体内容<textarea class="ui-control" v-model="editContent" maxlength="11000" rows="3" placeholder="输入计划内容" autofocus /></label><div class="time-fields"><label>开始时间<input class="ui-control" v-model="editStartTime" type="time" /></label><label>结束时间<input class="ui-control" v-model="editEndTime" type="time" /></label></div><div class="modal-actions"><button class="ui-button" type="button" @click="editingItem = null">取消</button><button class="ui-button ui-button-primary" type="submit" :disabled="editSaving || !editContent.trim()">{{ editSaving ? '保存中…' : '保存修改' }}</button></div></form></div>
    <div v-if="deleteConfirmItem" class="history-modal-backdrop" @mousedown.self="cancelDelete">
      <div class="delete-confirm-modal">
        <div class="delete-confirm-icon">
          <svg xmlns="http://www.w3.org/2000/svg" width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>
        </div>
        <p class="delete-confirm-text">确定要删除这条计划吗？</p>
        <p class="delete-confirm-hint">删除后不可恢复</p>
        <div class="delete-confirm-actions">
          <button type="button" class="delete-cancel-btn" :disabled="deleting" @click="cancelDelete">取消</button>
          <button type="button" class="delete-confirm-btn" :disabled="deleting" @click="confirmDelete">{{ deleting ? '删除中…' : '确认删除' }}</button>
        </div>
      </div>
    </div>
  </section>
</template>

<style scoped>
.personal-plan-view{padding:0}.plan-toolbar,.view-tabs{display:flex;gap:7px;align-items:center;flex-wrap:wrap}.plan-toolbar button{padding:6px 10px;border:1px solid var(--gray-200);background:#fff;color:var(--gray-600);border-radius:var(--radius-sm);cursor:pointer}.view-tabs{padding-left:8px;border-left:1px solid var(--gray-200)}.view-tabs button.active{background:var(--primary-600);border-color:var(--primary-600);color:#fff}.week-column{min-height:400px;border:1px solid var(--gray-200);background:#fff;border-radius:var(--radius-md);padding:10px}.week-column.today,.month-cell.today{border-color:var(--primary-400);box-shadow:inset 0 0 0 1px var(--primary-100)}.week-column header,.month-cell header{display:flex;justify-content:space-between;align-items:center;color:var(--gray-600);font-size:12px}.week-column header strong{color:var(--gray-800);font-size:14px}.plan-items{min-height:40px;margin:12px 0}.plan-item{display:flex;align-items:flex-start;gap:6px;padding:7px;background:var(--primary-50);border-radius:6px;margin:6px 0;font-size:13px;color:var(--gray-700);cursor:grab}.plan-item.completed .item-content{text-decoration:line-through;color:var(--gray-400)}.check,.delete,.item-action{border:0;background:transparent;cursor:pointer;color:var(--primary-600);padding:0}.check{width:16px;height:16px;border:1px solid var(--primary-400);border-radius:50%;font-size:11px;flex:0 0 auto}.linked{font-size:10px;color:var(--primary-700);background:#dbeafe;padding:2px 4px;border-radius:3px}.item-content{flex:1;overflow-wrap:anywhere}.item-action{font-size:11px}.delete{color:var(--gray-400);font-size:16px;line-height:14px}.add-link{border:0;background:transparent;color:var(--primary-600);cursor:pointer;font-size:12px;padding:4px 0}.month-calendar{display:grid;grid-template-columns:repeat(7,minmax(100px,1fr));border:1px solid var(--gray-200);border-radius:var(--radius-md);overflow:auto;background:#fff}.month-weekday{padding:8px;text-align:center;background:var(--gray-50);font-size:12px;color:var(--gray-500)}.month-cell{min-height:118px;border-top:1px solid var(--gray-100);border-right:1px solid var(--gray-100);padding:7px}.month-cell.muted{background:var(--gray-50);color:var(--gray-400)}.month-cell header button{border:0;background:none;color:var(--primary-600);cursor:pointer}.month-item{display:flex;align-items:center;gap:3px;font-size:12px;background:var(--primary-50);border-radius:3px;padding:3px 5px;margin-top:4px;white-space:nowrap;cursor:grab}.month-item-text{min-width:0;overflow:hidden;text-overflow:ellipsis}.month-item>button{display:inline-flex;flex:0 0 auto;padding:1px;border:0;background:transparent;color:var(--primary-600);cursor:pointer}.month-cell small{color:var(--gray-500)}.plan-loading,.plan-error{padding:35px;text-align:center;color:var(--gray-500)}.plan-error{color:var(--danger-600)}.plan-modal-backdrop{position:fixed;inset:0;background:rgba(0,0,0,.4);display:flex;align-items:center;justify-content:center;z-index:1000}.plan-modal{width:480px;max-width:90vw;background:#fff;border-radius:var(--radius-md);padding:20px;box-shadow:var(--shadow-lg)}.plan-modal h3{margin:0 0 16px;color:var(--gray-800)}.plan-modal label{display:block;font-size:13px;color:var(--gray-600);margin:12px 0}.plan-modal input{display:block;width:100%;box-sizing:border-box;margin-top:6px;padding:8px;border:1px solid var(--gray-300);border-radius:var(--radius-sm);font:inherit}.plan-modal small{display:block;margin-top:5px;color:var(--gray-500)}.todo-suggestions{max-height:180px;overflow:auto;border:1px solid var(--gray-200);border-radius:var(--radius-sm);margin-top:6px}.todo-suggestions button{display:flex;width:100%;justify-content:space-between;gap:12px;border:0;border-bottom:1px solid var(--gray-100);padding:8px;background:#fff;text-align:left;cursor:pointer;font:inherit;font-size:12px}.todo-suggestions button.selected{background:var(--primary-50);color:var(--primary-700)}.selected-todos{display:flex;flex-wrap:wrap;gap:5px;margin-top:7px}.selected-todos span{display:flex;align-items:center;gap:4px;max-width:100%;padding:3px 6px;background:var(--primary-50);color:var(--primary-700);border-radius:4px;font-size:11px}.selected-todos button{border:0;background:none;color:inherit;cursor:pointer;font-size:14px;padding:0}.modal-actions{display:flex;justify-content:flex-end;gap:8px;margin-top:20px}.modal-actions button{padding:7px 14px;border:1px solid var(--gray-300);background:#fff;border-radius:var(--radius-sm);cursor:pointer}.modal-actions button[type=submit]{background:var(--primary-600);border-color:var(--primary-600);color:#fff}@media(max-width:900px){.week-board{padding-bottom:8px}.month-calendar{min-width:700px;overflow-x:auto}}

.calendar-scroll { max-width: 100%; overflow-x: auto; border-radius: var(--ui-panel-radius); }
.month-calendar { min-width: 980px; }
.month-cell.muted .month-item { color: var(--gray-700); }
.month-cell.expanded .month-item { align-items: flex-start; }
.month-cell.expanded .month-item-text {
  overflow: visible;
  overflow-wrap: anywhere;
  text-overflow: clip;
  white-space: pre-wrap;
}
.month-more {
  display: block;
  margin-top: 4px;
  padding: 3px 2px;
  border: 0;
  background: transparent;
  color: var(--primary-600);
  cursor: pointer;
  font: inherit;
  font-size: 11px;
  text-align: left;
}
.month-more:hover, .month-more:focus-visible { color: var(--primary-700); text-decoration: underline; }
.personal-plan-view .view-tabs button.active { background: var(--primary-50); color: var(--primary-700); border-color: var(--primary-300); }
.week-column.today .day-header strong { color: var(--primary-700); }
.day-header > div { flex-wrap: wrap; }
.day-count { white-space: nowrap; }
.plan-item.completed { background: var(--gray-50); }
.selected-todos span, .todo-suggestions button span { overflow-wrap: anywhere; min-width: 0; }
@media (max-width: 640px) { .plan-toolbar { gap: 6px; } .view-tabs { padding-left: 0; border-left: none; } }
</style>

<style scoped>







.week-board {
  /* Keep one sizing rule: five non-shrinking columns fill the visible board. */
  display: flex;
  width: 100%;
  overflow-x: auto;
  gap: 8px;
  align-items: stretch;
  padding-bottom: 4px;
  scroll-snap-type: x proximity;
}

.week-column {
  flex: 0 0 max(160px, calc(20% - 6.4px));
  min-width: 0;
  scroll-snap-align: start;
  display: flex;
  flex-direction: column;
  /* Fill the available desktop height even when a day has few plans. */
  height: max(420px, calc(100dvh - 180px));
  min-height: 420px;
  padding: 12px;
  border-radius: 10px;
}

.week-column.weekend { background: var(--gray-50); }
.week-column.today { border-color: var(--primary-300); box-shadow: inset 0 0 0 1px var(--primary-100); }

.week-column .day-header {
  flex: 0 0 auto;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--gray-100);
}

.day-header > div { display: flex; align-items: baseline; gap: 7px; }
.week-column .day-header strong { font-size: 14px; }
.today-badge {
  padding: 2px 6px;
  border-radius: 999px;
  background: var(--primary-50);
  color: var(--primary-700);
  font-size: 11px;
  font-weight: 600;
  line-height: 1.4;
  white-space: nowrap;
}
.day-count { color: var(--gray-400); font-size: 11px; }

.plan-items {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 8px;
  min-height: 108px;
  margin: 10px 0;
  overflow-y: auto;
  padding-right: 2px;
}

.plan-item {
  flex-shrink: 0;
  position: relative;
  display: block;
  box-sizing: border-box;
  min-height: 90px;
  margin: 0;
  padding: 9px 10px 10px;
  border: 1px solid var(--gray-200);
  border-radius: 8px;
  background: #fff;
}

.plan-item:hover { border-color: var(--primary-100); }
.plan-item.minimized { min-height: 0; padding-block: 6px; }
.plan-item.minimized .item-title {
  display: block;
  margin-top: 2px;
  overflow: hidden;
  line-height: 1.35;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.plan-item.drop-before { border-top-color: var(--primary-600); box-shadow: 0 -3px 0 var(--primary-600); }
.plan-item.drop-after { border-bottom-color: var(--primary-600); box-shadow: 0 3px 0 var(--primary-600); }
.item-meta { display: flex; align-items: center; flex-wrap: wrap; gap: 4px; min-height: 18px; }
.item-meta .linked { flex-shrink: 0; white-space: nowrap; }
.item-time {
  margin-left: 0;
  color: var(--primary-700);
  font-size: 12px;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
.item-menu { position: relative; display: flex; gap: 2px; margin-left: auto; align-items: center; }

.more-button {
  width: 26px;
  height: 22px;
  border: 0;
  border-radius: 4px;
  background: transparent;
  color: var(--gray-400);
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.more-button:hover, .more-button:focus-visible { background: #fff; color: var(--gray-600); }
.more-button.minimize-plan-button svg { transition: transform var(--transition-fast); }
.more-button.minimize-plan-button svg.expanded { transform: rotate(180deg); }
.more-button.copy-plan-button { color: var(--primary-600); }
.more-button.copy-plan-button:hover, .more-button.copy-plan-button:focus-visible { background: var(--primary-50); color: var(--primary-700); }
.more-button.delete-plan-button { color: var(--danger-500); }
.more-button.delete-plan-button:hover, .more-button.delete-plan-button:focus-visible { background: var(--danger-50); color: var(--danger-600); }
.item-menu-panel {
  position: absolute;
  top: 26px;
  right: 0;
  z-index: 5;
  min-width: 96px;
  overflow: hidden;
  border: 1px solid var(--gray-200);
  border-radius: 6px;
  background: #fff;
  box-shadow: var(--shadow-md);
}

.item-menu-panel button {
  display: block;
  width: 100%;
  padding: 7px 9px;
  border: 0;
  background: #fff;
  color: var(--gray-600);
  cursor: pointer;
  font: inherit;
  font-size: 12px;
  text-align: left;
}

.item-menu-panel button:hover { background: var(--gray-50); }
.item-menu-panel .dangerous { color: var(--danger-600); }

.item-title {
  display: -webkit-box;
  width: 100%;
  margin-top: 5px;
  padding: 0;
  overflow: hidden;
  border: 0;
  background: transparent;
  color: var(--gray-700);
  cursor: pointer;
  font: inherit;
  line-height: 1.55;
  text-align: left;
  text-overflow: ellipsis;
  word-break: break-word;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 3;
}

.plan-item.completed .item-title { color: var(--gray-400); text-decoration: line-through; }
.empty-day { margin: 22px 0 0; color: var(--gray-400); font-size: 12px; text-align: center; }

.add-link {
  width: 100%;
  margin-top: auto;
  padding: 7px 6px;
  border: 1px dashed var(--primary-200);
  border-radius: 6px;
  background: transparent;
  text-align: left;
}

.add-link:hover, .add-link:focus-visible { background: var(--primary-50); }
.check:focus-visible, .item-title:focus-visible, .add-link:focus-visible { outline: 2px solid var(--primary-400); outline-offset: 2px; }
.plan-modal textarea { display: block; box-sizing: border-box; width: 100%; min-height: 120px; margin-top: 6px; padding: 8px; resize: vertical; border: 1px solid var(--gray-300); border-radius: var(--radius-sm); font: inherit; line-height: 1.5; }
.plan-modal textarea:focus { outline: 2px solid var(--primary-300); outline-offset: 1px; border-color: var(--primary-400); }
.time-fields { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
.time-fields label { margin: 0; }
.copy-todo-hint { margin: 10px 0 0; color: var(--gray-500); font-size: 12px; }

/* 计划完成开关：复制按钮前的方形勾选按钮，完成后文字显示删除线。 */
.item-meta .check {
  position: relative;
  display: inline-flex;
  flex: 0 0 auto;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 22px;
  padding: 0;
  border: 0;
  background: transparent;
  color: #fff;
  cursor: pointer;
}
.item-meta .check::before {
  content: "";
  position: absolute;
  top: 50%;
  left: 50%;
  width: 16px;
  height: 16px;
  border: 1px solid var(--gray-400);
  border-radius: 3px;
  background: transparent;
  transform: translate(-50%, -50%);
  transition: background-color var(--transition-fast), border-color var(--transition-fast);
}
.item-meta .check:hover::before,
.item-meta .check:focus-visible::before { border-color: var(--primary-500); background: var(--primary-50); }
.item-meta .check.checked::before { border-color: var(--primary-600); background: var(--primary-600); }
.item-meta .check.checked:hover::before,
.item-meta .check.checked:focus-visible::before { border-color: var(--primary-700); background: var(--primary-700); }
.item-meta .check:disabled { cursor: progress; opacity: .65; }
.item-meta .check:focus-visible { outline: none; }
.item-meta .check:focus-visible::before { outline: 2px solid var(--primary-400); outline-offset: 1px; }
.item-meta .check svg { position: relative; z-index: 1; display: block; }

.month-item.completed { background: var(--gray-50); }
.month-item.completed .month-item-text { color: var(--gray-400); text-decoration: line-through; }
.month-item .month-check {
  display: inline-flex;
  flex: 0 0 auto;
  align-items: center;
  justify-content: center;
  width: 14px;
  height: 14px;
  padding: 0;
  border: 1px solid var(--gray-400);
  border-radius: 3px;
  background: transparent;
  color: #fff;
  cursor: pointer;
}
.month-item .month-check.checked { border-color: var(--primary-600); background: var(--primary-600); }
.month-item .month-check:disabled { cursor: progress; opacity: .65; }
.month-item .month-check:focus-visible { outline: 2px solid var(--primary-400); outline-offset: 1px; }
.month-item .month-check svg { display: block; }

@media (max-width: 900px) {
  .week-column { height: auto; max-height: none; min-height: 260px; }
}
</style>
