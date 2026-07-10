import http from './http'
import type {
  ConstructionUnit,
  DictionaryItemPayload,
  DigitalProject,
  DigitalProjectAttachment,
  DigitalProjectPayload,
  DigitalProjectStatisticsResponse,
  DigitalProjectStatisticsSummaryPayload,
  DigitalProjectStatisticsSummaryResponse,
  ProjectProgressType,
  ProjectType,
  DigitalProjectReorderItem,
} from '@/types/digitalProject'

export async function fetchConstructionUnits(includeInactive = false): Promise<ConstructionUnit[]> {
  const { data } = await http.get<ConstructionUnit[]>('/construction-units', { params: { include_inactive: includeInactive } })
  return data
}

export async function createConstructionUnit(payload: DictionaryItemPayload): Promise<ConstructionUnit> {
  const { data } = await http.post<ConstructionUnit>('/construction-units', payload)
  return data
}

export async function updateConstructionUnit(id: number, payload: Partial<DictionaryItemPayload>): Promise<ConstructionUnit> {
  const { data } = await http.put<ConstructionUnit>(`/construction-units/${id}`, payload)
  return data
}

export async function deleteConstructionUnit(id: number): Promise<void> {
  await http.delete(`/construction-units/${id}`)
}

export async function fetchProjectProgressTypes(includeInactive = false): Promise<ProjectProgressType[]> {
  const { data } = await http.get<ProjectProgressType[]>('/project-progress-types', { params: { include_inactive: includeInactive } })
  return data
}

export async function createProjectProgressType(payload: DictionaryItemPayload): Promise<ProjectProgressType> {
  const { data } = await http.post<ProjectProgressType>('/project-progress-types', payload)
  return data
}

export async function updateProjectProgressType(id: number, payload: Partial<DictionaryItemPayload>): Promise<ProjectProgressType> {
  const { data } = await http.put<ProjectProgressType>(`/project-progress-types/${id}`, payload)
  return data
}

export async function deleteProjectProgressType(id: number): Promise<void> {
  await http.delete(`/project-progress-types/${id}`)
}

export async function fetchProjectTypes(includeInactive = false): Promise<ProjectType[]> {
  const { data } = await http.get<ProjectType[]>('/project-types', { params: { include_inactive: includeInactive } })
  return data
}

export async function createProjectType(payload: DictionaryItemPayload): Promise<ProjectType> {
  const { data } = await http.post<ProjectType>('/project-types', payload)
  return data
}

export async function updateProjectType(id: number, payload: Partial<DictionaryItemPayload>): Promise<ProjectType> {
  const { data } = await http.put<ProjectType>(`/project-types/${id}`, payload)
  return data
}

export async function deleteProjectType(id: number): Promise<void> {
  await http.delete(`/project-types/${id}`)
}

export async function fetchDigitalProjectStatistics(params: {
  start_year: number
  end_year: number
}): Promise<DigitalProjectStatisticsResponse> {
  const { data } = await http.get<DigitalProjectStatisticsResponse>('/digital-projects/statistics', { params })
  return data
}

export async function generateDigitalProjectStatisticsSummary(
  payload: DigitalProjectStatisticsSummaryPayload,
): Promise<DigitalProjectStatisticsSummaryResponse> {
  const { data } = await http.post<DigitalProjectStatisticsSummaryResponse>('/digital-projects/statistics/summary', payload)
  return data
}
export async function fetchDigitalProjects(params?: {
  construction_unit_id?: number | null
  progress?: number | null
  keyword?: string
}): Promise<DigitalProject[]> {
  const { data } = await http.get<DigitalProject[]>('/digital-projects', { params })
  return data
}

export async function createDigitalProject(payload: DigitalProjectPayload): Promise<DigitalProject> {
  const { data } = await http.post<DigitalProject>('/digital-projects', payload)
  return data
}

export async function updateDigitalProject(id: number, payload: Partial<DigitalProjectPayload>): Promise<DigitalProject> {
  const { data } = await http.put<DigitalProject>(`/digital-projects/${id}`, payload)
  return data
}

export async function deleteDigitalProject(id: number): Promise<void> {
  await http.delete(`/digital-projects/${id}`)
}

export async function reorderDigitalProjects(items: DigitalProjectReorderItem[]): Promise<void> {
  await http.post('/digital-projects/reorder', items)
}

export async function uploadDigitalProjectAttachment(projectId: number, file: File): Promise<DigitalProjectAttachment> {
  const form = new FormData()
  form.append('file', file)
  const { data } = await http.post<DigitalProjectAttachment>(`/digital-projects/${projectId}/attachments`, form)
  return data
}

export async function deleteDigitalProjectAttachment(projectId: number, attachmentId: number): Promise<void> {
  await http.delete(`/digital-projects/${projectId}/attachments/${attachmentId}`)
}

export function getDigitalProjectAttachmentUrl(projectId: number, attachmentId: number, inline = false): string {
  const base = (http.defaults.baseURL ?? '').replace(/\/$/, '')
  return `${base}/digital-projects/${projectId}/attachments/${attachmentId}${inline ? '?inline=true' : ''}`
}
