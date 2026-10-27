export interface QuestionDocument {
  account_id: number
  revision: number
  records: Record<string, string>
}
export interface QuestionDocumentWrite extends QuestionDocument {
  operation_id: string
}
export interface QuestionMigration extends QuestionDocumentWrite {
  local_backups: string | null
}
