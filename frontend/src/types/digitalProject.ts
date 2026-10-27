export interface DictionaryItemPayload {
  name: string
  sort_order: number
  is_active: boolean
}

export interface ConstructionUnit {
  id: number
  name: string
  sort_order: number
  is_active: boolean
}

export interface ProjectProgressType {
  id: number
  name: string
  sort_order: number
  is_active: boolean
}

export interface ProjectType {
  id: number
  name: string
  sort_order: number
  is_active: boolean
}

export interface DigitalProjectAttachment {
  id: number
  project_id: number
  file_name: string
  file_type: string
  file_size: number
  sort_order: number
  created_at: string
}

export interface DigitalProject {
  id: number
  construction_unit_id: number
  construction_unit: ConstructionUnit | null
  project_name: string
  project_type_id: number | null
  project_type: ProjectType | null
  system_intro: string | null
  vendor: string | null
  project_progress_id: number | null
  project_progress_type: ProjectProgressType | null
  project_progress: string | null
  start_date: string | null
  end_date: string | null
  budget_amount: string | number | null
  contract_amount: string | number | null
  sort_order: number
  created_by: number | null
  created_at: string
  updated_at: string | null
  attachments: DigitalProjectAttachment[]
}

export interface DigitalProjectPayload {
  construction_unit_id: number
  project_name: string
  project_type_id?: number | null
  system_intro?: string | null
  vendor?: string | null
  project_progress_id?: number | null
  project_progress?: string | null
  start_date?: string | null
  end_date?: string | null
  budget_amount?: number | null
  contract_amount?: number | null
  sort_order?: number
}

export interface DigitalProjectReorderItem {
  id: number
  sort_order: number
}

export interface DigitalProjectFilters {
  construction_unit_id?: number | null
  project_type_id?: number | null
  progress?: number | null
  keyword?: string
  start_year?: number | null
  end_year?: number | null
}
export interface DigitalProjectStatisticsYear {
  year: number
  started_count: number
  completed_count: number
  budget_amount: string | number
  contract_amount: string | number
  saving_amount: string | number
  saving_rate: string | number | null
}

export interface DigitalProjectStatisticsTotal {
  start_year: number
  end_year: number
  started_count: number
  completed_count: number
  budget_amount: string | number
  contract_amount: string | number
  saving_amount: string | number
  saving_rate: string | number | null
}

export interface DigitalProjectStatisticsCompany {
  construction_unit_id: number
  construction_unit_name: string
  started_count: number
  completed_count: number
  budget_amount: string | number
  contract_amount: string | number
  saving_amount: string | number
  saving_rate: string | number | null
}

export interface DigitalProjectStatisticsResponse {
  total: DigitalProjectStatisticsTotal
  years: DigitalProjectStatisticsYear[]
  companies: DigitalProjectStatisticsCompany[]
}

export interface DigitalProjectStatisticsSummaryPayload {
  statistics: DigitalProjectStatisticsResponse
  custom_prompt?: string | null
}

export interface DigitalProjectStatisticsSummaryResponse {
  summary: string
}
