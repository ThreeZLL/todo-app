import type { PersonalPlanItem, PersonalPlanItemCreate, PersonalPlanItemUpdate, PersonalPlanReorderItem } from '@/types/personalPlan'
import http from './http'

export async function fetchPersonalPlanItems(startDate: string, endDate: string): Promise<PersonalPlanItem[]> {
  const { data } = await http.get<PersonalPlanItem[]>('/personal-plan-items', { params: { start_date: startDate, end_date: endDate } })
  return data
}

export async function createPersonalPlanItem(payload: PersonalPlanItemCreate): Promise<PersonalPlanItem> {
  const { data } = await http.post<PersonalPlanItem>('/personal-plan-items', payload)
  return data
}

export async function updatePersonalPlanItem(id: number, payload: PersonalPlanItemUpdate): Promise<PersonalPlanItem> {
  const { data } = await http.patch<PersonalPlanItem>(`/personal-plan-items/${id}`, payload)
  return data
}

export async function deletePersonalPlanItem(id: number): Promise<void> {
  await http.delete(`/personal-plan-items/${id}`)
}

export async function reorderPersonalPlanItems(items: PersonalPlanReorderItem[]): Promise<void> {
  await http.put('/personal-plan-items/reorder', { items })
}
