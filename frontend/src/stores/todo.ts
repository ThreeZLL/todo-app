// Todo Pinia Store，管理所有待办事项状态和操作

import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import type { FilterType, ProgressLog, ReorderItem, Todo, WeeklyReport } from '@/types/todo'
import * as todoApi from '@/api/todo'

export const useTodoStore = defineStore('todo', () => {
  // ===== State =====
  const tasks = ref<Todo[]>([])
  const currentFilter = ref<FilterType>('all')
  const currentPage = ref(1)
  const currentWeek = ref(0)
  const weeklyData = ref<WeeklyReport | null>(null)
  const loading = ref(false)
  const error = ref<string | null>(null)
  const activeSearchKeyword = ref('')  // 进行中模糊搜索关键词
  const completedSearchKeyword = ref('')  // 已完成模糊搜索关键词

  const PAGE_SIZE = 12
  const PAGE_SIZE_ONGOING = 18  // 持续跟进页每页条数
  const WEEK_DAYS = ['', '周一', '周二', '周三', '周四', '周五', '周六', '周日', '持续跟进']

  // ===== Getters =====

  const pendingCount = computed(
    () => tasks.value.filter((t) => t.status === 'pending' && !t.completed).length,
  )

  const activeCount = computed(
    () => tasks.value.filter((t) => t.status === 'active' && !t.completed).length,
  )

  const completedCount = computed(() => tasks.value.filter((t) => t.completed).length)

  const filteredTasks = computed<Todo[]>(() => {
    let list: Todo[]
    if (currentFilter.value === 'all') {
      list = tasks.value.filter((t) => t.status === 'pending' && !t.completed)
    } else if (currentFilter.value === 'active') {
      list = tasks.value.filter((t) => t.status === 'active' && !t.completed)
      // 模糊搜索时跳过周几过滤，全局搜索所有进行中任务
      const kw = activeSearchKeyword.value.trim()
      if (kw) {
        list = list.filter((t) => t.text.toLowerCase().includes(kw.toLowerCase()))
        list = [...list].sort((a, b) => {
          const ta = a.started_at ? new Date(a.started_at).getTime() : 0
          const tb = b.started_at ? new Date(b.started_at).getTime() : 0
          return tb - ta
        })
      } else if (currentWeek.value === 0) {
        // 持续跟进：显示所有进行中任务，先按持续跟进→周一→…→周日分组，组内再按开始时间降序
        list = [...list].sort((a, b) => {
          const wa = (!a.week_day || a.week_day === 8) ? 0 : a.week_day
          const wb = (!b.week_day || b.week_day === 8) ? 0 : b.week_day
          if (wa !== wb) return wa - wb
          // 同一分组内按开始时间降序
          const ta = a.started_at ? new Date(a.started_at).getTime() : 0
          const tb = b.started_at ? new Date(b.started_at).getTime() : 0
          return tb - ta
        })
      } else {
        list = list.filter((t) => t.week_day === currentWeek.value)
        list = [...list].sort((a, b) => (a.priority || 1) - (b.priority || 1))
      }
    } else {
      list = tasks.value.filter((t) => t.completed)
      // 已完成页面支持模糊搜索
      const ckw = completedSearchKeyword.value.trim()
      if (ckw) {
        list = list.filter((t) => t.text.toLowerCase().includes(ckw.toLowerCase()))
      }
      list = [...list].sort((a, b) => {
        const ta = a.completed_at ? new Date(a.completed_at).getTime() : 0
        const tb = b.completed_at ? new Date(b.completed_at).getTime() : 0
        return tb - ta
      })
    }
    return list
  })

  // 持续跟进页使用大页面容量，其他页使用默认容量
  const currentPageSize = computed(() =>
    currentFilter.value === 'active' && currentWeek.value === 0 ? PAGE_SIZE_ONGOING : PAGE_SIZE
  )

  const totalPages = computed(() => Math.ceil(filteredTasks.value.length / currentPageSize.value) || 1)

  const paginatedTasks = computed<Todo[]>(() => {
    const page = Math.min(currentPage.value, totalPages.value)
    const start = (page - 1) * currentPageSize.value
    return filteredTasks.value.slice(start, start + currentPageSize.value)
  })

  // ===== Actions =====

  async function loadTasks(): Promise<void> {
    loading.value = true
    error.value = null
    try {
      tasks.value = await todoApi.fetchTodos()
    } catch (e) {
      error.value = (e as Error).message
      tasks.value = []
    } finally {
      loading.value = false
    }
  }

  async function addTask(text: string): Promise<void> {
    const todo = await todoApi.createTodo({ text })
    tasks.value.push(todo)
  }

  async function activateTask(id: number): Promise<void> {
    const updated = await todoApi.updateTodo(id, { status: 'active' })
    const t = tasks.value.find((t) => t.id === id)
    if (t) {
      t.status = updated.status
      t.started_at = updated.started_at
    }
  }

  async function toggleTask(id: number, completed: boolean): Promise<void> {
    const updated = await todoApi.updateTodo(id, { completed })
    const t = tasks.value.find((t) => t.id === id)
    if (t) {
      t.completed = updated.completed
      t.completed_at = updated.completed_at
    }
  }

  async function editTaskText(id: number, text: string): Promise<void> {
    const updated = await todoApi.updateTodo(id, { text })
    const t = tasks.value.find((t) => t.id === id)
    if (t) t.text = updated.text
  }

  async function assignWeekDay(id: number, weekDay: number | null): Promise<void> {
    const updated = await todoApi.updateTodo(id, { week_day: weekDay })
    const t = tasks.value.find((t) => t.id === id)
    if (t) t.week_day = updated.week_day
  }

  async function removeTask(id: number): Promise<void> {
    await todoApi.deleteTodo(id)
    tasks.value = tasks.value.filter((t) => t.id !== id)
  }

  async function savePriorityOrder(items: ReorderItem[]): Promise<void> {
    await todoApi.reorderTodos(items)
    items.forEach(({ id, priority }) => {
      const t = tasks.value.find((t) => t.id === id)
      if (t) t.priority = priority
    })
  }

  /** 拖拽结束后立即更新 tasks 数组中的 priority，让 Vue 响应式重排，同时异步保存到后端 */
  function reorderTasksLocally(orderedIds: number[], weekOffset: number): void {
    // 先同步更新内存中的 priority，让界面立即响应
    const reorderItems: ReorderItem[] = orderedIds.map((id, idx) => ({
      id,
      priority: weekOffset + idx + 1,
    }))
    reorderItems.forEach(({ id, priority }) => {
      const t = tasks.value.find((t) => t.id === id)
      if (t) t.priority = priority
    })
    // 异步保存（不需要 await，后台静默完成）
    todoApi.reorderTodos(reorderItems).catch((e) => {
      console.error('优先级保存失败：', e)
    })
  }

  async function addProgressLog(todoId: number, content: string, files?: File[]): Promise<ProgressLog> {
    const log = await todoApi.addProgressLog(todoId, content, files)
    // 替换整个 tasks 数组，确保 computed (filteredTasks/paginatedTasks) 重新计算
    tasks.value = tasks.value.map((t) =>
      t.id === todoId
        ? { ...t, progress_logs: [...t.progress_logs, log] }
        : t,
    )
    return log
  }

  async function updateProgressLog(
    todoId: number,
    logId: number,
    content: string,
    newFiles?: File[],
  ): Promise<void> {
    const log = await todoApi.updateProgressLog(todoId, logId, content, newFiles)
    // 替换整个 tasks 数组，确保 computed 重新计算
    tasks.value = tasks.value.map((t) => {
      if (t.id !== todoId) return t
      return {
        ...t,
        progress_logs: t.progress_logs.map((l) => (l.id === logId ? log : l)),
      }
    })
  }

  async function deleteAttachment(todoId: number, logId: number, attachmentId: number): Promise<void> {
    await todoApi.deleteAttachment(todoId, logId, attachmentId)
    // 替换整个 tasks 数组，确保 computed 重新计算
    tasks.value = tasks.value.map((t) => {
      if (t.id !== todoId) return t
      return {
        ...t,
        progress_logs: t.progress_logs.map((l) =>
          l.id === logId
            ? { ...l, attachments: l.attachments.filter((a) => a.id !== attachmentId) }
            : l,
        ),
      }
    })
  }

  async function loadWeeklyReport(): Promise<void> {
    loading.value = true
    error.value = null
    try {
      weeklyData.value = await todoApi.fetchWeeklyReport()
    } catch (e) {
      error.value = (e as Error).message
    } finally {
      loading.value = false
    }
  }

  async function generateSummary(reportText: string, customPrompt?: string): Promise<string> {
    return await todoApi.generateWeeklySummary(reportText, customPrompt)
  }

  function setFilter(filter: FilterType): void {
    currentFilter.value = filter
    currentPage.value = 1
    currentWeek.value = 0
    activeSearchKeyword.value = ''  // 切换 Tab 时清空搜索
    completedSearchKeyword.value = ''
  }

  function setWeek(week: number): void {
    currentWeek.value = week
    currentPage.value = 1
    activeSearchKeyword.value = ''  // 切换周几时清空搜索
  }

  function setPage(page: number): void {
    currentPage.value = page
  }

  function getWeekDayLabel(weekDay: number | null): string {
    return weekDay ? (WEEK_DAYS[weekDay] ?? '持续跟进') : '持续跟进'
  }

  return {
    // State
    tasks,
    currentFilter,
    currentPage,
    currentWeek,
    weeklyData,
    loading,
    error,
    activeSearchKeyword,
    completedSearchKeyword,
    WEEK_DAYS,
    PAGE_SIZE,
    PAGE_SIZE_ONGOING,
    currentPageSize,
    // Getters
    pendingCount,
    activeCount,
    completedCount,
    filteredTasks,
    totalPages,
    paginatedTasks,
    // Actions
    loadTasks,
    addTask,
    activateTask,
    toggleTask,
    editTaskText,
    assignWeekDay,
    removeTask,
    savePriorityOrder,
    reorderTasksLocally,
    addProgressLog,
    updateProgressLog,
    deleteAttachment,
    loadWeeklyReport,
    generateSummary,
    setFilter,
    setWeek,
    setPage,
    getWeekDayLabel,
  }
})
