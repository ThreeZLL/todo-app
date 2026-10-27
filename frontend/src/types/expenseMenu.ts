export interface MenuItem {
  name: string
  unit_price: string | null
  quantity: string | null
  unit: string
  amount: string | null
  needs_review: boolean
  notes: string
}
export interface MenuContent {
  restaurant: string
  dining_date: string
  currency: string
  total: string | null
  notes: string
  raw_text: string
  items: MenuItem[]
}
export type MenuStatus = 'uploaded' | 'recognized' | 'draft' | 'confirmed'
export interface MenuSummary {
  id: number
  filename: string
  status: MenuStatus
  version: number
  created_at: string
}
export interface ExpenseMenu extends MenuSummary {
  user_id: number
  content: MenuContent
  updated_at: string
}
export interface MenuRevision {
  id: number
  actor_id: number
  version: number
  action: MenuStatus
  model: string | null
  content: MenuContent
  created_at: string
}
