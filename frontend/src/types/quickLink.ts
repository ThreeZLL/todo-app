export interface QuickLink {
  id: number
  name: string
  description: string | null
  url: string
  icon: string | null
  theme: string | null
  sort_order: number
  is_active: boolean
  created_by: number
}

export interface QuickLinkPayload {
  name: string
  description?: string | null
  url: string
  icon?: string | null
  theme?: string | null
  sort_order?: number
  is_active?: boolean
}