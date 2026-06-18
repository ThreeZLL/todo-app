// Todo API 请求封装

import type {
  Attachment,
  AttachmentReorderItem,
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

/** 更新待办事项，返回更新后的完整对象 */
export async function updateTodo(id: number, payload: TodoUpdate): Promise<Todo> {
  const { data } = await http.put<Todo>(`/todos/${id}`, payload)
  return data
}

/** 删除待办事项 */
export async function deleteTodo(id: number): Promise<void> {
  await http.delete(`/todos/${id}`)
}

/** 批量更新排序 */
export async function reorderTodos(items: ReorderItem[]): Promise<void> {
  await http.post('/todos/reorder', items)
}

/** 添加进度日志（支持多个附件） */
export async function addProgressLog(
  todoId: number,
  content: string,
  files?: File[],
): Promise<ProgressLog> {
  const form = new FormData()
  form.append('content', content)
  if (files) files.forEach((f) => form.append('files', f))
  const { data } = await http.post<ProgressLog>(`/todos/${todoId}/progress`, form, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
  return data
}

/** 编辑进度日志（支持追加多个新附件） */
export async function updateProgressLog(
  todoId: number,
  logId: number,
  content: string,
  newFiles?: File[],
): Promise<ProgressLog> {
  const form = new FormData()
  form.append('content', content)
  if (newFiles) newFiles.forEach((f) => form.append('files', f))
  const { data } = await http.put<ProgressLog>(`/todos/${todoId}/progress/${logId}`, form, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
  return data
}

/** 删除单个附件 */
export async function deleteAttachment(
  todoId: number,
  logId: number,
  attachmentId: number,
): Promise<void> {
  await http.delete(`/todos/${todoId}/progress/${logId}/attachments/${attachmentId}`)
}

/** 附件拖拽排序 */
export async function reorderAttachments(
  todoId: number,
  logId: number,
  items: AttachmentReorderItem[],
): Promise<void> {
  await http.post(`/todos/${todoId}/progress/${logId}/attachments/reorder`, items)
}

/** 获取附件预览/下载 URL */
export function getAttachmentUrl(
  todoId: number,
  logId: number,
  attachmentId: number,
  inline = false,
): string {
  const base = (http.defaults.baseURL ?? '').replace(/\/$/, '')
  return `${base}/todos/${todoId}/progress/${logId}/attachments/${attachmentId}${inline ? '?inline=true' : ''}`
}

/** 获取周报数据 */
export async function fetchWeeklyReport(): Promise<WeeklyReport> {
  const { data } = await http.get<WeeklyReport>('/weekly-report')
  return data
}

/** AI 生成周报总结 */
export async function generateWeeklySummary(reportText: string, customPrompt?: string): Promise<string> {
  const payload: { report_text: string; custom_prompt?: string } = { report_text: reportText }
  if (customPrompt) payload.custom_prompt = customPrompt
  const { data } = await http.post<{ summary: string }>('/weekly-summary', payload)
  return data.summary
}
