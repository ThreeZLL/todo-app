export type JsonValue = null | string | number | boolean | JsonValue[] | { [key: string]: JsonValue }
export type FormData = { [key: string]: JsonValue }
export interface FormSchema {
  readOnly?: boolean; menuTable?: boolean; alcoholTable?: boolean; menuSummary?: boolean
  title?: string; description?: string; type?: string; format?: string; default?: JsonValue
  enum?: string[]; properties?: Record<string, FormSchema>; items?: FormSchema
  anyOf?: FormSchema[]; $ref?: string; $defs?: Record<string, FormSchema>
  maxLength?: number; minimum?: number; maximum?: number; maxItems?: number
}
export type MaterialKind = 'application' | 'invoice' | 'menu' | 'alcohol' | 'supplement' | 'bundle'
export type ReviewKind = Exclude<MaterialKind, 'bundle'>
export interface MaterialReview {
  id: number; kind: ReviewKind; stale: boolean; skipped: boolean; opinion: string; note: string
  findings: Finding[]; created_at: string
}
export interface ReceptionPage {
  id: number; file_id: number; filename: string; page_number: number; kind: MaterialKind; group: string
  data: FormData; original: FormData | null; reviewed: boolean; active: boolean; recognition_error: string | null
}
export interface Finding {
  key: string; rule: string; title: string; status: 'pass' | 'issue' | 'review' | 'na' | 'incomplete'
  message: string; source: string; suggestion: string; pages: number[]; related_claims: number[]; attention: boolean; limitation: boolean; requires_correction?: boolean; ai_type?: string | null
}
export interface AuditDecision { outcome: string; note: string; actor_id: number; at: string }
export interface AIReviewJob {
  id: number; claim_id: number; status: 'queued' | 'running' | 'validating' | 'completed' | 'incomplete' | 'failed' | 'stale'
  error_code: string | null; audit_id: number | null; created_at: string; started_at: string | null; finished_at: string | null
}
export interface ReceptionAudit {
  ai_metadata?: {model?: string; prompt_version?: string; catalog_version?: string}
  scope: string; ai_status: string | null; stale: boolean; can_decide: boolean; limitations: string[]
  opinion: string
  id: number; version: number; rule_version: string; policy: FormData; findings: Finding[]
  decisions: Record<string, AuditDecision>; created_at: string
}
export interface ReceptionSummary { id: number; version: number; status: string; info: FormData; updated_at: string }
export interface Reception extends ReceptionSummary {
  material_reviews: Partial<Record<ReviewKind, MaterialReview>>; overall_issues: string[]
  materials_confirmed: boolean; confirmed_at: string | null; confirmation_issues: string[]
  info_origins: Record<string, {mode: 'auto' | 'manual'; value?: JsonValue; pages?: number[]; note?: string; conflict?: boolean}>
  pages: ReceptionPage[]; audits: ReceptionAudit[]; events: { id: number; actor_id: number; action: string; detail: FormData; created_at: string }[]; stale: boolean
}
export type WineKind = 'white' | 'red' | 'other'
export interface WineEntry {
  id: number; name: string; specification: string; kind: WineKind
  bottle_ml: number | string | null; bottle_price: number | string | null
  enabled: boolean; notes: string; version: number; updated_at: string
}
export interface WineWrite {
  name: string; specification: string; kind: WineKind
  bottle_ml: number | string | null; bottle_price: number | string | null
  enabled: boolean; notes: string
}
export interface WineEdit extends WineWrite { version: number }
export interface ReceptionConfiguration {
  info: FormSchema; documents: Record<MaterialKind, FormSchema>
  rules: Record<string, { title: string; group: string; source: string }>; policy: FormData; rule_version: string
}
