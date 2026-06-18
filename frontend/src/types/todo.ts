// Todo 相关 TypeScript 类型定义

export interface Attachment {
  id: number
  log_id: number
  file_name: string
  file_type: string
  sort_order: number
  created_at: string
}

export interface ProgressLog {
  id: number
  todo_id: number
  content: string
  created_at: string
  updated_at: string | null
  attachments: Attachment[]
}

export interface Todo {
  id: number
  text: string
  completed: boolean
  week_day: number | null
  completed_at: string | null
  hidden: boolean
  status: 'pending' | 'active'
  started_at: string | null
  priority: number
  progress_logs: ProgressLog[]
}

export interface TodoCreate {
  text: string
}

export interface TodoUpdate {
  text?: string
  completed?: boolean
  week_day?: number | null
  hidden?: boolean
  status?: 'pending' | 'active'
  priority?: number
}

export interface ReorderItem {
  id: number
  priority: number
}

export interface AttachmentReorderItem {
  id: number
  sort_order: number
}

export interface WeeklyTodoItem {
  id: number
  text: string
  week_day: number | null
  week_day_label: string
  started_at: string | null
  completed_at: string | null
  progress_logs: ProgressLog[]
}

export interface WeeklyReport {
  week_start: string
  week_end: string
  active: WeeklyTodoItem[]
  completed: WeeklyTodoItem[]
}

export interface APIResponse {
  success: boolean
  message: string
  data?: unknown
  error?: string
}

export type FilterType = 'all' | 'active' | 'completed' | 'weekly'
