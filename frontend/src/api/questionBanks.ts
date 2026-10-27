import http from './http'
import type { QuestionBank } from '@/types/questionBank'
import type { QuestionDocument, QuestionDocumentWrite, QuestionMigration } from '@/types/questionDatabase'

export const questionBanksApi = {
  async read(): Promise<QuestionDocument> { return (await http.get<QuestionDocument>('/question-banks/document')).data },
  async catalog(): Promise<QuestionBank[]> { return (await http.get<QuestionBank[]>('/question-banks/catalog')).data },
  async save(payload: QuestionDocumentWrite): Promise<QuestionDocument> { return (await http.put<QuestionDocument>('/question-banks/document', payload)).data },
  async migrate(payload: QuestionMigration): Promise<QuestionDocument> { return (await http.post<QuestionDocument>('/question-banks/migrations', payload)).data },
}
