export interface PersonalPlanItem {
  id: number
  plan_date: string
  start_time: string | null
  end_time: string | null
  content: string
  todo_id: number | null
  todo_completed: boolean | null
  is_completed: boolean
  sort_order: number
  created_at: string
  updated_at: string
}

export interface PersonalPlanItemCreate {
  plan_date: string
  start_time?: string | null
  end_time?: string | null
  content: string
  todo_id?: number | null
}

export interface PersonalPlanItemUpdate {
  plan_date?: string
  start_time?: string | null
  end_time?: string | null
  content?: string
  is_completed?: boolean
}

export interface PersonalPlanReorderItem {
  id: number
  plan_date: string
  sort_order: number
}
