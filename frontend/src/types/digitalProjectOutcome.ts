import type { ConstructionUnit } from '@/types/digitalProject'

export interface DigitalProjectOutcomeAttachment {
  id: number
  outcome_id: number
  file_name: string
  file_type: string
  file_size: number
  sort_order: number
  created_at: string
}

export interface DigitalProjectOutcome {
  id: number
  construction_unit_id: number
  construction_unit: ConstructionUnit | null
  project_name: string
  construction_outcome: string | null
  sort_order: number
  created_by: number | null
  created_at: string
  updated_at: string | null
  attachments: DigitalProjectOutcomeAttachment[]
}

export interface DigitalProjectOutcomePayload {
  construction_unit_id: number
  project_name: string
  construction_outcome?: string | null
  sort_order?: number
}

export interface DigitalProjectOutcomeReorderItem {
  id: number
  sort_order: number
}
