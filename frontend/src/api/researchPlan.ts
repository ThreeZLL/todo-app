import http from './http'
import type { SalaryEstimate, SalaryEstimateInput } from '@/types/researchPlan'

export async function fetchSalaryEstimates(): Promise<SalaryEstimate[]> {
  return (await http.get<SalaryEstimate[]>('/research-plans/salary-estimates')).data
}
export async function saveSalaryEstimates(items: SalaryEstimateInput[]): Promise<SalaryEstimate[]> {
  return (await http.put<SalaryEstimate[]>('/research-plans/salary-estimates', { items })).data
}
import type { ResearchPlan, ResearchPlanInput, ResearchPlanPage, ResearchUnit, ResearchPlanFilters } from '@/types/researchPlan'

export async function fetchResearchPlans(filters: ResearchPlanFilters, page: number): Promise<ResearchPlanPage> {
  return (await http.get<ResearchPlanPage>('/research-plans', { params: { ...filters, offset: (page - 1) * 20, limit: 20 } })).data
}
export async function fetchResearchUnits(): Promise<ResearchUnit[]> {
  return (await http.get<ResearchUnit[]>('/research-plans/units')).data
}
export async function fetchResearchPlan(id: number): Promise<ResearchPlan> {
  return (await http.get<ResearchPlan>(`/research-plans/${id}`)).data
}
export async function saveResearchPlan(payload: ResearchPlanInput, id?: number, version?: number): Promise<ResearchPlan> {
  return id === undefined
    ? (await http.post<ResearchPlan>('/research-plans', payload)).data
    : (await http.put<ResearchPlan>(`/research-plans/${id}`, { ...payload, version })).data
}
