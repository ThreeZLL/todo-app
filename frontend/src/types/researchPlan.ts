// 联合研发旧值仅用于读取待分类记录，不作为新建选项。
export type ResearchNature = '联合研发' | '联合研发（信息化）' | '联合研发（智能化）' | '信息化' | '智能化'
export const researchNatures = ['联合研发（信息化）', '联合研发（智能化）', '信息化', '智能化'] as const
export type ExpenseCategory = '资本性支出' | '人员薪酬及材料'
export interface ResearchExpense {
  year: number
  category: ExpenseCategory
  amount: string
  notes: string
}
export interface ResearchPlanInput {
  unit_id: number
  project_name: string
  content: string
  start_month: string
  end_month: string
  nature: ResearchNature
  remarks: string
  supplemental_notes: string
  project_status: '正常推进' | '暂缓' | '取消'
  expenses: ResearchExpense[]
}
export interface ResearchPlan extends ResearchPlanInput {
  id: number
  unit_name: string
  version: number
  total_amount: string
  created_at: string
  updated_at: string
}
export interface ResearchUnit { id: number; name: string; is_active: boolean }
export interface SalaryEstimate { unit_id: number; unit_name: string; is_active: boolean; amount: string | null; version: number }
export type SalaryEstimateInput = Pick<SalaryEstimate, 'unit_id' | 'amount' | 'version'>
export interface ResearchPlanPage { items: ResearchPlan[]; total: number; total_amount: string; capital_amount: string }
export interface ResearchPlanFilters {
  keyword: string
  unit_id: number | null
  nature: ResearchNature | null
  start_year: number | null
  end_year: number | null
}
