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

  const PAGE_SIZE = 6
  const WEEK_DAYS = ['', '周一', '周二', '周三', '周四', '周五', '周六', '周日']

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
      if (currentWeek.value === 0) {
        list = list.filter((t) => !t.week_day)
        list = [...list].sort((a, b) => {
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
      list = [...list].sort((a, b) => {
        const ta = a.completed_at ? new Date(a.completed_at).getTime() : 0
        const tb = b.completed_at ? new Date(b.completed_at).getTime() : 0
        return tb - ta
      })
    }
    return list
  })

  const totalPages = computed(() => Math.ceil(filteredTasks.value.length / PAGE_SIZE) || 1)

  const paginatedTasks = computed<Todo[]>(() => {
    const page = Math.min(currentPage.value, totalPages.value)
    const start = (page - 1) * PAGE_SIZE
    return filteredTasks.value.slice(start, start + PAGE_SIZE)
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
    await todoApi.updateTodo(id, { status: 'active' })
    const t = tasks.value.find((t) => t.id === id)
    if (t) {
      t.status = 'active'
      t.started_at = new Date().toISOString().replace('T', ' ').slice(0, 19)
    }
  }

  async function toggleTask(id: number, completed: boolean): Promise<void> {
    await todoApi.updateTodo(id, { completed })
    const t = tasks.value.find((t) => t.id === id)
    if (t) {
      t.completed = completed
      t.completed_at = completed ? new Date().toISOString().replace('T', ' ').slice(0, 19) : null
    }
  }

  async function editTaskText(id: number, text: string): Promise<void> {
    await todoApi.updateTodo(id, { text })
    const t = tasks.value.find((t) => t.id === id)
    if (t) t.text = text
  }

  async function assignWeekDay(id: number, weekDay: number | null): Promise<void> {
    await todoApi.updateTodo(id, { week_day: weekDay })
    const t = tasks.value.find((t) => t.id === id)
    if (t) t.week_day = weekDay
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

  async function addProgressLog(todoId: number, content: string): Promise<ProgressLog> {
    const log = await todoApi.addProgressLog(todoId, content)
    const t = tasks.value.find((t) => t.id === todoId)
    if (t) t.progress_logs.push(log)
    return log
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

  async function generateSummary(reportText: string): Promise<string> {
    return await todoApi.generateWeeklySummary(reportText)
  }

  function setFilter(filter: FilterType): void {
    currentFilter.value = filter
    currentPage.value = 1
    currentWeek.value = 0
  }

  function setWeek(week: number): void {
    currentWeek.value = week
    currentPage.value = 1
  }

  function setPage(page: number): void {
    currentPage.value = page
  }

  function getWeekDayLabel(weekDay: number | null): string {
    return weekDay ? WEEK_DAYS[weekDay] : '未分配'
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
    WEEK_DAYS,
    PAGE_SIZE,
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
    addProgressLog,
    loadWeeklyReport,
    generateSummary,
    setFilter,
    setWeek,
    setPage,
    getWeekDayLabel,
  }
})
