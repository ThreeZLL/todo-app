export interface Memo {
  id: number
  content: string
  is_pinned: boolean
  is_completed: boolean
  created_at: string
  updated_at: string
}

export interface MemoCreate {
  content: string
  is_pinned?: boolean
  is_completed?: boolean
}

export interface MemoUpdate {
  content?: string
  is_pinned?: boolean
  is_completed?: boolean
}
