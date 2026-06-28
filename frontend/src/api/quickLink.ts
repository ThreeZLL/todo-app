import http from './http'
import type { QuickLink, QuickLinkPayload } from '@/types/quickLink'

export async function fetchQuickLinks(includeInactive = false): Promise<QuickLink[]> {
  const { data } = await http.get<QuickLink[]>('/quick-links', { params: { include_inactive: includeInactive } })
  return data
}

export async function createQuickLink(payload: QuickLinkPayload): Promise<QuickLink> {
  const { data } = await http.post<QuickLink>('/quick-links', payload)
  return data
}

export async function updateQuickLink(id: number, payload: Partial<QuickLinkPayload>): Promise<QuickLink> {
  const { data } = await http.put<QuickLink>(`/quick-links/${id}`, payload)
  return data
}

export async function deleteQuickLink(id: number): Promise<void> {
  await http.delete(`/quick-links/${id}`)
}