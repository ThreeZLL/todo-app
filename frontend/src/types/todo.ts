export interface WorkType {
  id: number
  name: string
  sort_order: number
  is_active: boolean
}

export interface WorkTypeCreate {
  name: string
  sort_order?: number
  is_active?: boolean
}

export interface WorkTypeUpdate {
  name?: string
  sort_order?: number
  is_active?: boolean
}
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
  parent_id: number | null
  content: string
  is_completed: boolean
  completed_at: string | null
  is_reminded: boolean
  created_at: string
  updated_at: string | null
  attachments: Attachment[]
  children: ProgressLog[]
}


export interface UserBrief {
  id: number
  username: string
  real_name: string | null
}

export interface OperationLog {
  id: number
  todo_id: number
  action: string
  action_label: string
  before_text: string | null
  after_text: string | null
  created_at: string
  operator: UserBrief | null
}

export interface Todo {
  id: number
  task_no: string | null
  text: string
  completed: boolean
  week_day: number | null
  completed_at: string | null
  hidden: boolean
  deleted_at: string | null
  deleted_by: number | null
  status: 'pending' | 'active'
  started_at: string | null
  priority: number
  progress_logs: ProgressLog[]
  operation_logs: OperationLog[]
  version: number
  org_id: number | null
  org_name: string | null
  created_by: number | null
  creator: UserBrief | null
  assignees: UserBrief[]
  work_type_id: number | null
  work_type: WorkType | null
}

export interface TodoCreate { text: string; work_type_id?: number | null }

export interface TodoUpdate {
  text?: string
  completed?: boolean
  week_day?: number | null
  hidden?: boolean
  status?: 'pending' | 'active'
  priority?: number
  work_type_id?: number | null
  expected_version?: number
}

export interface ReorderItem { id: number; priority: number }
export interface AttachmentReorderItem { id: number; sort_order: number }

export interface WeeklyTodoItem {
  id: number
  text: string
  week_day: number | null
  week_day_label: string
  work_type_name: string | null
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

export interface AIWeeklySummaryBrief {
  id: number
  week_start: string
  week_end: string
  title: string
  created_at: string
  updated_at: string
}

export interface AIWeeklySummaryResponse {
  id: number
  user_id: number
  week_start: string
  week_end: string
  title: string
  summary: string
  created_at: string
  updated_at: string
}

export interface AIWeeklySummarySave {
  week_start: string
  week_end: string
  title: string
  summary: string
}

export interface PaginatedAISummaries {
  items: AIWeeklySummaryBrief[]
  total: number
  page: number
  size: number
  pages: number
}

export interface APIResponse {
  success: boolean
  message: string
  data?: unknown
  error?: string
}

export type FilterType = 'all' | 'active' | 'completed' | 'deleted' | 'weekly' | 'pdf' | 'pdf-to-word' | 'word-compare' | 'excel-compare' | 'quick-links'
