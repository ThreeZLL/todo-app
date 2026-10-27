import http from './http'
import type { FormData, MaterialKind, Reception, ReceptionSummary, ReceptionConfiguration } from '@/types/reception'
import type { ReviewKind, WineEntry, WineWrite, WineEdit } from '@/types/reception'

export async function configuration(): Promise<ReceptionConfiguration> { return (await http.get('/receptions/configuration')).data }
export async function list(params: Record<string, string | number>): Promise<{items: ReceptionSummary[]; total: number}> { return (await http.get('/receptions', { params })).data }
export async function create(info: FormData): Promise<Reception> { return (await http.post('/receptions', info)).data }
export async function get(id: number): Promise<Reception> { return (await http.get(`/receptions/${id}`)).data }
export async function save(id: number, version: number, info: FormData): Promise<Reception> { return (await http.put(`/receptions/${id}`, { version, info })).data }
export async function upload(id: number, version: number, kind: MaterialKind, file: File): Promise<Reception> {
  const form = new window.FormData(); form.append('version', String(version)); form.append('kind', kind); form.append('file', file)
  return (await http.post(`/receptions/${id}/files`, form, { timeout: 90000 })).data
}
export async function savePage(id: number, pageId: number, payload: {version: number; kind: MaterialKind; group: string; data: FormData; reviewed: boolean; active: boolean}): Promise<Reception> {
  return (await http.put(`/receptions/${id}/pages/${pageId}`, payload)).data
}
export async function image(id: number, pageId: number): Promise<Blob> { return (await http.get(`/receptions/${id}/pages/${pageId}/image`, { responseType: 'blob' })).data }
export async function deleteFile(id: number, fileId: number, version: number): Promise<void> {
  await http.delete(`/receptions/${id}/files/${fileId}`, { params: { version } })
}
export async function recognize(id: number, pageId: number, version: number): Promise<Reception> { return (await http.post(`/receptions/${id}/pages/${pageId}/recognitions`, { version }, { timeout: 150000 })).data }
export async function audit(id: number, version: number): Promise<Reception> { return (await http.post(`/receptions/${id}/audits`, { version }, { timeout: 90000 })).data }
export async function confirmMaterials(id: number, version: number): Promise<Reception> { return (await http.post(`/receptions/${id}/confirmation`, { version })).data }
export async function reviewMaterial(id: number, kind: ReviewKind, version: number, skipReason = ''): Promise<Reception> {
  return (await http.post(`/receptions/${id}/materials/${kind}/reviews`, { version, skip_reason: skipReason }, { timeout: 90000 })).data
}
/** 保存后的全部有效申请页，在同一个后端事务中确认并生成审核意见。 */
export async function confirmApplication(id: number, version: number): Promise<Reception> {
  return (await http.post(`/receptions/${id}/materials/application/reviews`, { version, confirm_all: true }, { timeout: 90000 })).data
}
export async function saveApplicationPages(id: number, version: number, pages: { id: number; data: FormData }[]): Promise<Reception> {
  return (await http.put(`/receptions/${id}/application-pages`, { version, pages: pages.map(p => ({ id: p.id, data: p.data })) })).data
}
export async function saveMaterialNote(id: number, kind: ReviewKind, version: number, reviewId: number, note: string): Promise<Reception> {
  return (await http.put(`/receptions/${id}/materials/${kind}/note`, { version, review_id: reviewId, note })).data
}
export async function decide(id: number, version: number, key: string, outcome: string, note: string): Promise<Reception> { return (await http.post(`/receptions/${id}/decisions`, { version, finding_key: key, outcome, note })).data }
export async function complete(id: number, version: number): Promise<Reception> { return (await http.post(`/receptions/${id}/completion`, { version })).data }
export async function fetchWines(): Promise<WineEntry[]> { return (await http.get('/reception-wines')).data }
export async function createWine(payload: WineWrite): Promise<WineEntry> { return (await http.post('/reception-wines', payload)).data }
export async function updateWine(entry: WineEntry): Promise<WineEntry> {
  const payload: WineEdit = { name: entry.name, specification: entry.specification, kind: entry.kind, bottle_ml: entry.bottle_ml, bottle_price: entry.bottle_price, enabled: entry.enabled, notes: entry.notes, version: entry.version }
  return (await http.put(`/reception-wines/${entry.id}`, payload)).data
}


export async function startAIReview(id: number, version: number, force = false): Promise<import('@/types/reception').AIReviewJob> {
  return (await http.post(`/receptions/${id}/ai-reviews`, { version, force })).data
}
export async function latestAIJob(id: number): Promise<import('@/types/reception').AIReviewJob | null> {
  return (await http.get(`/receptions/${id}/ai-review-jobs`)).data
}
export async function aiJob(id: number, jobId: number): Promise<import('@/types/reception').AIReviewJob> {
  return (await http.get(`/receptions/${id}/ai-review-jobs/${jobId}`)).data
}
export async function decideAI(id: number, reviewId: number, version: number, key: string, outcome: string, note: string): Promise<Reception> {
  return (await http.post(`/receptions/${id}/ai-reviews/${reviewId}/decisions`, { version, finding_key: key, outcome, note })).data
}
