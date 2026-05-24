// Todo API 请求封装

import type {
  ProgressLog,
  ReorderItem,
  Todo,
  TodoCreate,
  TodoUpdate,
  WeeklyReport,
} from '@/types/todo'
import http from './http'

/** 获取所有待办事项 */
export async function fetchTodos(): Promise<Todo[]> {
  const { data } = await http.get<Todo[]>('/todos')
  return data
}

/** 创建待办事项 */
export async function createTodo(payload: TodoCreate): Promise<Todo> {
  const { data } = await http.post<Todo>('/todos', payload)
  return data
}

/** 更新待办事项 */
export async function updateTodo(id: number, payload: TodoUpdate): Promise<void> {
  await http.put(`/todos/${id}`, payload)
}

/** 删除待办事项 */
export async function deleteTodo(id: number): Promise<void> {
  await http.delete(`/todos/${id}`)
}

/** 批量更新排序 */
export async function reorderTodos(items: ReorderItem[]): Promise<void> {
  await http.post('/todos/reorder', items)
}

/** 添加进度日志 */
export async function addProgressLog(todoId: number, content: string): Promise<ProgressLog> {
  const { data } = await http.post<ProgressLog>(`/todos/${todoId}/progress`, { content })
  return data
}

/** 获取周报数据 */
export async function fetchWeeklyReport(): Promise<WeeklyReport> {
  const { data } = await http.get<WeeklyReport>('/weekly-report')
  return data
}

/** AI 生成周报总结 */
export async function generateWeeklySummary(reportText: string): Promise<string> {
  const { data } = await http.post<{ summary: string }>('/weekly-summary', {
    report_text: reportText,
  })
  return data.summary
}
