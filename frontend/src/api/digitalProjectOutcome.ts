import http from './http'
import type {
  DigitalProjectOutcome,
  DigitalProjectOutcomeAttachment,
  DigitalProjectOutcomePayload,
  DigitalProjectOutcomeReorderItem,
} from '@/types/digitalProjectOutcome'

export async function fetchDigitalProjectOutcomes(params?: {
  construction_unit_id?: number | null
  keyword?: string
}): Promise<DigitalProjectOutcome[]> {
  const { data } = await http.get<DigitalProjectOutcome[]>('/digital-project-outcomes', { params })
  return data
}

export async function createDigitalProjectOutcome(payload: DigitalProjectOutcomePayload): Promise<DigitalProjectOutcome> {
  const { data } = await http.post<DigitalProjectOutcome>('/digital-project-outcomes', payload)
  return data
}

export async function updateDigitalProjectOutcome(id: number, payload: Partial<DigitalProjectOutcomePayload>): Promise<DigitalProjectOutcome> {
  const { data } = await http.put<DigitalProjectOutcome>(`/digital-project-outcomes/${id}`, payload)
  return data
}

export async function deleteDigitalProjectOutcome(id: number): Promise<void> {
  await http.delete(`/digital-project-outcomes/${id}`)
}

export async function reorderDigitalProjectOutcomes(items: DigitalProjectOutcomeReorderItem[]): Promise<void> {
  await http.post('/digital-project-outcomes/reorder', items)
}

export async function uploadDigitalProjectOutcomeAttachment(outcomeId: number, file: File): Promise<DigitalProjectOutcomeAttachment> {
  const form = new FormData()
  form.append('file', file)
  const { data } = await http.post<DigitalProjectOutcomeAttachment>(`/digital-project-outcomes/${outcomeId}/attachments`, form)
  return data
}

export async function deleteDigitalProjectOutcomeAttachment(outcomeId: number, attachmentId: number): Promise<void> {
  await http.delete(`/digital-project-outcomes/${outcomeId}/attachments/${attachmentId}`)
}

export function getDigitalProjectOutcomeAttachmentUrl(outcomeId: number, attachmentId: number, inline = false): string {
  const base = (http.defaults.baseURL ?? '').replace(/\/$/, '')
  return `${base}/digital-project-outcomes/${outcomeId}/attachments/${attachmentId}${inline ? '?inline=true' : ''}`
}
