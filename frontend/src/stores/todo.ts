import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import type { FilterType, ProgressLog, ReorderItem, Todo, UserBrief, WeeklyReport, WorkType } from '@/types/todo'
import * as todoApi from '@/api/todo'

export const useTodoStore = defineStore('todo', () => {
  const tasks = ref<Todo[]>([])
  const workTypes = ref<WorkType[]>([])
  const currentFilter = ref<FilterType>('all')
  const currentPage = ref(1)
  const currentWeek = ref(0)
  const weeklyData = ref<WeeklyReport | null>(null)
  const loading = ref(false)
  const error = ref<string | null>(null)
  const advancedFilters = ref({
    keyword: '',
    creatorId: null as number | null,
    assigneeId: null as number | null,
    orgId: null as number | null,
    workTypeId: 'all' as 'all' | 'unclassified' | number,
    startDate: '',
    endDate: '',
  })

  const PAGE_SIZE = 12
  const PAGE_SIZE_ONGOING = 18
  const WEEK_DAYS = ['', '港口发展', '西坝港', '靖江港', '沈丘港', '吕四港', '富湾港', '供应链', '持续跟进', '偶尔关注', '网络安全', '创新', '自主开发']
  const SCHEDULE_CATEGORY_IDS = [1, 2, 3, 4, 5, 6, 7, 9, 10, 11, 12] as const
  const WEEK_FILTER_CATEGORY_IDS = [1, 2, 3, 4, 5, 6, 7, 10, 11, 12, 9] as const

  const pendingCount = computed(() => tasks.value.filter((t) => !t.hidden && t.status === 'pending' && !t.completed).length)
  const activeCount = computed(() => tasks.value.filter((t) => !t.hidden && t.status === 'active' && !t.completed).length)
  const completedCount = computed(() => tasks.value.filter((t) => !t.hidden && t.completed).length)
  const deletedCount = computed(() => tasks.value.filter((t) => t.hidden).length)

  const creatorOptions = computed(() => {
    const map = new Map<number, UserBrief>()
    tasks.value.forEach((task) => { if (task.creator) map.set(task.creator.id, task.creator) })
    return Array.from(map.values())
  })

  const assigneeOptions = computed(() => {
    const map = new Map<number, UserBrief>()
    tasks.value.forEach((task) => task.assignees.forEach((user) => map.set(user.id, user)))
    return Array.from(map.values())
  })

  const orgOptions = computed(() => {
    const map = new Map<number, string>()
    tasks.value.forEach((task) => {
      if (task.org_id !== null) map.set(task.org_id, task.org_name || '部门 ' + task.org_id)
    })
    return Array.from(map.entries()).map(([id, name]) => ({ id, name }))
  })

  function applyAdvancedFilters(list: Todo[]): Todo[] {
    const filters = advancedFilters.value
    const kw = filters.keyword.trim().toLowerCase()
    if (kw) {
      list = list.filter((task) => [
        task.task_no, task.text, task.creator?.real_name, task.creator?.username, task.org_name,
        ...task.assignees.flatMap((user) => [user.real_name, user.username]),
      ].filter(Boolean).some((value) => String(value).toLowerCase().includes(kw)))
    }
    if (filters.creatorId !== null) list = list.filter((task) => task.created_by === filters.creatorId)
    if (filters.assigneeId !== null) list = list.filter((task) => task.assignees.some((user) => user.id === filters.assigneeId))
    if (filters.orgId !== null) list = list.filter((task) => task.org_id === filters.orgId)
    if (filters.workTypeId === 'unclassified') list = list.filter((task) => task.work_type_id === null)
    if (typeof filters.workTypeId === 'number') list = list.filter((task) => task.work_type_id === filters.workTypeId)
    if (filters.startDate) {
      const start = new Date(filters.startDate + 'T00:00:00').getTime()
      list = list.filter((task) => {
        const time = new Date(task.started_at || task.completed_at || task.deleted_at || '').getTime()
        return !Number.isNaN(time) && time >= start
      })
    }
    if (filters.endDate) {
      const end = new Date(filters.endDate + 'T23:59:59').getTime()
      list = list.filter((task) => {
        const time = new Date(task.started_at || task.completed_at || task.deleted_at || '').getTime()
        return !Number.isNaN(time) && time <= end
      })
    }
    return list
  }

  const filteredTasks = computed<Todo[]>(() => {
    let list: Todo[] = []
    if (currentFilter.value === 'all') {
      list = tasks.value.filter((t) => !t.hidden && t.status === 'pending' && !t.completed)
    } else if (currentFilter.value === 'active') {
      list = tasks.value.filter((t) => !t.hidden && t.status === 'active' && !t.completed)
      const hasKeyword = advancedFilters.value.keyword.trim().length > 0
      if (hasKeyword) {
        list = [...list].sort((a, b) => new Date(b.started_at || '').getTime() - new Date(a.started_at || '').getTime())
      } else if (currentWeek.value === 0) {
        list = list.filter((t) => !t.week_day || t.week_day === 8)
        list = [...list].sort((a, b) => new Date(b.started_at || '').getTime() - new Date(a.started_at || '').getTime())
      } else {
        list = list.filter((t) => t.week_day === currentWeek.value)
        list = [...list].sort((a, b) => (a.priority || 1) - (b.priority || 1))
      }
    } else if (currentFilter.value === 'completed') {
      list = tasks.value.filter((t) => !t.hidden && t.completed)
      list = [...list].sort((a, b) => new Date(b.completed_at || '').getTime() - new Date(a.completed_at || '').getTime())
    } else if (currentFilter.value === 'deleted') {
      list = tasks.value.filter((t) => t.hidden)
      list = [...list].sort((a, b) => new Date(b.deleted_at || '').getTime() - new Date(a.deleted_at || '').getTime())
    }
    return applyAdvancedFilters(list)
  })

  const currentPageSize = computed(() => currentFilter.value === 'active' && currentWeek.value === 0 ? PAGE_SIZE_ONGOING : PAGE_SIZE)
  const totalPages = computed(() => Math.ceil(filteredTasks.value.length / currentPageSize.value) || 1)
  const paginatedTasks = computed<Todo[]>(() => {
    const page = Math.min(currentPage.value, totalPages.value)
    return filteredTasks.value.slice((page - 1) * currentPageSize.value, page * currentPageSize.value)
  })

  async function loadTasks(): Promise<void> {
    loading.value = true
    error.value = null
    try {
      const [todoList, typeList] = await Promise.all([todoApi.fetchTodos(true), todoApi.fetchWorkTypes(false)])
      tasks.value = todoList
      workTypes.value = typeList
    } catch (e) {
      error.value = (e as Error).message
      tasks.value = []
    } finally {
      loading.value = false
    }
  }

  async function addTask(text: string, workTypeId?: number | null): Promise<void> {
    tasks.value.push(await todoApi.createTodo({ text, work_type_id: workTypeId ?? null }))
  }

  async function patchTask(id: number, payload: Record<string, unknown>): Promise<void> {
    const task = tasks.value.find((t) => t.id === id)
    if (task) payload.expected_version = task.version
    const updated = await todoApi.updateTodo(id, payload as Parameters<typeof todoApi.updateTodo>[1])
    if (task) Object.assign(task, updated)
  }

  async function activateTask(id: number): Promise<void> { await patchTask(id, { status: 'active' }) }
  async function toggleTask(id: number, completed: boolean): Promise<void> { await patchTask(id, { completed }) }
  async function editTaskText(id: number, text: string): Promise<void> { await patchTask(id, { text }) }
  async function assignWeekDay(id: number, weekDay: number | null): Promise<void> { await patchTask(id, { week_day: weekDay }) }
  async function assignWorkType(id: number, workTypeId: number | null): Promise<void> { await patchTask(id, { work_type_id: workTypeId }) }

  async function removeTask(id: number): Promise<void> {
    await todoApi.deleteTodo(id)
    const task = tasks.value.find((t) => t.id === id)
    if (task) {
      task.hidden = true
      task.deleted_at = new Date().toISOString()
    }
  }

  async function restoreTask(id: number): Promise<void> {
    const restored = await todoApi.restoreTodo(id)
    const task = tasks.value.find((t) => t.id === id)
    if (task) Object.assign(task, restored)
  }

  async function savePriorityOrder(items: ReorderItem[]): Promise<void> {
    await todoApi.reorderTodos(items)
    items.forEach(({ id, priority }) => {
      const task = tasks.value.find((t) => t.id === id)
      if (task) task.priority = priority
    })
  }

  function reorderTasksLocally(orderedIds: number[], weekOffset: number): void {
    const reorderItems: ReorderItem[] = orderedIds.map((id, idx) => ({ id, priority: weekOffset + idx + 1 }))
    reorderItems.forEach(({ id, priority }) => {
      const task = tasks.value.find((t) => t.id === id)
      if (task) task.priority = priority
    })
    todoApi.reorderTodos(reorderItems).catch((e) => console.error('优先级保存失败：', e))
  }

  async function addProgressLog(todoId: number, content: string, files?: File[], parentId?: number): Promise<ProgressLog> {
    const log = await todoApi.addProgressLog(todoId, content, files, parentId)
    tasks.value = tasks.value.map((task) => {
      if (task.id !== todoId) return task
      if (parentId === undefined) return { ...task, progress_logs: [...task.progress_logs, log] }
      return { ...task, progress_logs: task.progress_logs.map((item) => item.id === parentId ? { ...item, children: [...item.children, log] } : item) }
    })
    return log
  }

  function replaceProgressLog(task: Todo, log: ProgressLog): Todo {
    if (log.parent_id === null) return { ...task, progress_logs: task.progress_logs.map((item) => item.id === log.id ? log : item) }
    return { ...task, progress_logs: task.progress_logs.map((item) => item.id === log.parent_id ? { ...item, children: item.children.map((child) => child.id === log.id ? log : child) } : item) }
  }

  async function completeProgressLog(todoId: number, logId: number): Promise<void> {
    const log = await todoApi.completeProgressLog(todoId, logId)
    tasks.value = tasks.value.map((task) => task.id === todoId ? replaceProgressLog(task, log) : task)
  }

  async function reopenProgressLog(todoId: number, logId: number): Promise<void> {
    const log = await todoApi.reopenProgressLog(todoId, logId)
    tasks.value = tasks.value.map((task) => {
      if (task.id !== todoId) return task
      const updated = replaceProgressLog(task, log)
      if (log.parent_id === null) return updated
      return {
        ...updated,
        progress_logs: updated.progress_logs.map((parent) => parent.id === log.parent_id
          ? { ...parent, is_completed: false, completed_at: null }
          : parent),
      }
    })
  }

  async function setProgressLogReminder(todoId: number, logId: number, isReminded: boolean): Promise<void> {
    const log = await todoApi.setProgressLogReminder(todoId, logId, isReminded)
    tasks.value = tasks.value.map((task) => task.id === todoId ? replaceProgressLog(task, log) : task)
  }

  async function deleteChildProgressLog(todoId: number, logId: number): Promise<void> {
    await todoApi.deleteChildProgressLog(todoId, logId)
    tasks.value = tasks.value.map((task) => task.id !== todoId ? task : {
      ...task,
      progress_logs: task.progress_logs.map((parent) => ({
        ...parent,
        children: parent.children.filter((child) => child.id !== logId),
      })),
    })
  }


  async function setAssignees(todoId: number, userIds: number[]): Promise<void> {
    const updated = await todoApi.setAssignees(todoId, userIds)
    const task = tasks.value.find((t) => t.id === todoId)
    if (task) Object.assign(task, { assignees: updated.assignees, version: updated.version, operation_logs: updated.operation_logs })
  }

  const departmentMembers = new Map<number, UserBrief[]>()
  async function loadDepartmentMembers(todoId: number): Promise<UserBrief[]> {
    if (!departmentMembers.has(todoId)) departmentMembers.set(todoId, await todoApi.fetchDepartmentMembers(todoId))
    return departmentMembers.get(todoId) ?? []
  }

  async function returnTaskToPending(todoId: number): Promise<void> {
    const updated = await todoApi.returnTodoToPending(todoId)
    const task = tasks.value.find((item) => item.id === todoId)
    if (task) Object.assign(task, updated)
  }

  async function updateProgressLog(todoId: number, logId: number, content: string, newFiles?: File[]): Promise<void> {
    const log = await todoApi.updateProgressLog(todoId, logId, content, newFiles)
    tasks.value = tasks.value.map((task) => task.id === todoId ? replaceProgressLog(task, log) : task)
  }

  async function deleteAttachment(todoId: number, logId: number, attachmentId: number): Promise<void> {
    await todoApi.deleteAttachment(todoId, logId, attachmentId)
    tasks.value = tasks.value.map((task) => {
      if (task.id !== todoId) return task
      return { ...task, progress_logs: task.progress_logs.map((item) => {
        if (item.id === logId) return { ...item, attachments: item.attachments.filter((attachment) => attachment.id !== attachmentId) }
        return { ...item, children: item.children.map((child) => child.id === logId ? { ...child, attachments: child.attachments.filter((attachment) => attachment.id !== attachmentId) } : child) }
      }) }
    })
  }

  async function loadWeeklyReport(): Promise<void> {
    loading.value = true
    error.value = null
    try { weeklyData.value = await todoApi.fetchWeeklyReport() }
    catch (e) { error.value = (e as Error).message }
    finally { loading.value = false }
  }

  async function generateSummary(reportText: string, customPrompt?: string): Promise<string> {
    return await todoApi.generateWeeklySummary(reportText, customPrompt)
  }

  function setFilter(filter: FilterType): void {
    currentFilter.value = filter
    currentPage.value = 1
    currentWeek.value = 0
  }

  function setWeek(week: number): void {
    currentWeek.value = week
    advancedFilters.value.keyword = ''
    currentPage.value = 1
  }

  function setPage(page: number): void { currentPage.value = page }

  function resetAdvancedFilters(): void {
    advancedFilters.value = { keyword: '', creatorId: null, assigneeId: null, orgId: null, workTypeId: 'all', startDate: '', endDate: '' }
    currentPage.value = 1
  }

  function getWeekDayLabel(weekDay: number | null): string {
    return weekDay ? (WEEK_DAYS[weekDay] ?? '持续跟进') : '持续跟进'
  }

  return {
    tasks, workTypes, currentFilter, currentPage, currentWeek, weeklyData, loading, error,
    advancedFilters, WEEK_DAYS, SCHEDULE_CATEGORY_IDS, WEEK_FILTER_CATEGORY_IDS, PAGE_SIZE, PAGE_SIZE_ONGOING, currentPageSize,
    pendingCount, activeCount, completedCount, deletedCount, creatorOptions, assigneeOptions, orgOptions, filteredTasks, totalPages, paginatedTasks,
    loadTasks, addTask, activateTask, toggleTask, editTaskText, assignWeekDay, assignWorkType, removeTask, restoreTask, savePriorityOrder, reorderTasksLocally,
    addProgressLog, completeProgressLog, reopenProgressLog, setProgressLogReminder, deleteChildProgressLog, updateProgressLog, deleteAttachment, setAssignees, loadDepartmentMembers, returnTaskToPending, loadWeeklyReport, generateSummary,
    setFilter, setWeek, setPage, resetAdvancedFilters, getWeekDayLabel,
  }
})
