// Todo API 请求封装

import type {
  AIWeeklySummaryResponse,
  AIWeeklySummarySave,
  Attachment,
  AttachmentReorderItem,
  PaginatedAISummaries,
  ProgressLog,
  ReorderItem,
  Todo,
  TodoCreate,
  TodoUpdate,
  UserBrief,
  WeeklyReport,
  WorkType,
  WorkTypeCreate,
  WorkTypeUpdate,
} from '@/types/todo'
import http from './http'

const AI_SUMMARY_TIMEOUT_MS = 90_000

/** 获取工作类型列表 */
export async function fetchWorkTypes(includeInactive = false): Promise<WorkType[]> {
  const { data } = await http.get<WorkType[]>('/work-types', { params: { include_inactive: includeInactive } })
  return data
}

/** 创建工作类型 */
export async function createWorkType(payload: WorkTypeCreate): Promise<WorkType> {
  const { data } = await http.post<WorkType>('/work-types', payload)
  return data
}

/** 更新工作类型 */
export async function updateWorkType(id: number, payload: WorkTypeUpdate): Promise<WorkType> {
  const { data } = await http.put<WorkType>(`/work-types/${id}`, payload)
  return data
}

/** 删除工作类型 */
export async function deleteWorkType(id: number): Promise<void> {
  await http.delete(`/work-types/${id}`)
}
/** 获取所有待办事项 */
export async function fetchTodos(includeDeleted = true): Promise<Todo[]> {
  const { data } = await http.get<Todo[]>('/todos', { params: { include_deleted: includeDeleted } })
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

/** 设置任务负责人 */
export async function setAssignees(todoId: number, userIds: number[]): Promise<Todo> {
  const { data } = await http.put<Todo>(`/todos/${todoId}/assignees`, { user_ids: userIds })
  return data
}

/** 获取本部门成员列表 */
export async function fetchDepartmentMembers(todoId: number): Promise<UserBrief[]> {
  const { data } = await http.get<UserBrief[]>(`/todos/${todoId}/department-members`)
  return data
}

/** 将未填写进度日志的进行中任务退回待实施 */
export async function returnTodoToPending(todoId: number): Promise<Todo> {
  const { data } = await http.put<Todo>(`/todos/${todoId}/return-to-pending`)
  return data
}

/** 删除待办事项 */
export async function deleteTodo(id: number): Promise<void> {
  await http.delete(`/todos/${id}`)
}

/** 从回收站恢复任务 */
export async function restoreTodo(id: number): Promise<Todo> {
  const { data } = await http.put<Todo>(`/todos/${id}/restore`)
  return data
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
  parentId?: number,
): Promise<ProgressLog> {
  const form = new FormData()
  form.append('content', content)
  if (parentId !== undefined) form.append('parent_id', String(parentId))
  if (files) files.forEach((f) => form.append('files', f))
  // 不要手动设置 Content-Type，让浏览器自动加 boundary，否则后端无法解析 multipart 表单
  const { data } = await http.post<ProgressLog>(`/todos/${todoId}/progress`, form)
  return data
}

/** 完成一条进度日志 */
export async function completeProgressLog(todoId: number, logId: number): Promise<ProgressLog> {
  const { data } = await http.post<ProgressLog>(`/todos/${todoId}/progress/${logId}/complete`)
  return data
}

/** 将已完成进度日志恢复为未完成 */
export async function reopenProgressLog(todoId: number, logId: number): Promise<ProgressLog> {
  const { data } = await http.post<ProgressLog>(`/todos/${todoId}/progress/${logId}/reopen`)
  return data
}

/** 标记或取消标记一条进度日志的视觉提醒。 */
export async function setProgressLogReminder(todoId: number, logId: number, isReminded: boolean): Promise<ProgressLog> {
  const { data } = await http.patch<ProgressLog>(`/todos/${todoId}/progress/${logId}/reminder`, { is_reminded: isReminded })
  return data
}

/** 删除一条子进度日志 */
export async function deleteChildProgressLog(todoId: number, logId: number): Promise<void> {
  await http.delete(`/todos/${todoId}/progress/${logId}`)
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
  // 不要手动设置 Content-Type，让浏览器自动加 boundary，否则后端无法解析 multipart 表单
  const { data } = await http.put<ProgressLog>(`/todos/${todoId}/progress/${logId}`, form)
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
  const { data } = await http.post<{ summary: string }>('/weekly-summary', payload, {
    timeout: AI_SUMMARY_TIMEOUT_MS,
  })
  return data.summary
}

/** 保存 AI 周报总结 */
export async function saveAISummary(payload: AIWeeklySummarySave): Promise<AIWeeklySummaryResponse> {
  const { data } = await http.post<AIWeeklySummaryResponse>('/ai-summaries', payload)
  return data
}

/** 查询 AI 周报总结列表 */
export async function fetchAISummaries(page: number = 1, size: number = 20): Promise<PaginatedAISummaries> {
  const { data } = await http.get<PaginatedAISummaries>('/ai-summaries', { params: { page, size } })
  return data
}

/** 查看 AI 周报总结详情 */
export async function getAISummaryDetail(id: number): Promise<AIWeeklySummaryResponse> {
  const { data } = await http.get<AIWeeklySummaryResponse>(`/ai-summaries/${id}`)
  return data
}

/** 删除 AI 周报总结 */
export async function deleteAISummary(id: number): Promise<void> {
  await http.delete(`/ai-summaries/${id}`)
}
