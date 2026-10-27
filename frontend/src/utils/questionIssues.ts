export interface QuestionIssue { id: string; bankId: string; bankName: string; questionId: number; title: string; kind: string; note: string; createdAt: string; resolved: boolean }
import { questionStorage as localStorage } from '@/utils/questionStorage'
export function readIssues(raw: string | null): QuestionIssue[] {
  if (!raw) return []
  const value = JSON.parse(raw)
  if (value?.version !== 1 || !Array.isArray(value.items) || value.items.length > 10000) throw new Error('题目问题记录格式无效。')
  const ids = new Set<string>()
  for (const item of value.items) {
    if (!item || typeof item.id !== 'string' || !item.id || ids.has(item.id) || typeof item.bankId !== 'string' || typeof item.bankName !== 'string'
      || !Number.isSafeInteger(item.questionId) || item.questionId < 1 || typeof item.title !== 'string' || !['答案疑问', '解析疑问', '题干或选项问题'].includes(item.kind)
      || typeof item.note !== 'string' || !item.note.trim() || item.note.length > 2000 || !Number.isFinite(Date.parse(item.createdAt)) || typeof item.resolved !== 'boolean') throw new Error('题目问题内容无效。')
    ids.add(item.id)
  }
  return value.items as QuestionIssue[]
}
export const issuesKey = (userId: number) => `question-issues:v1:user:${userId}`
export function addIssue(userId: number, issue: Omit<QuestionIssue, 'id' | 'createdAt' | 'resolved'>): void {
  const items = readIssues(localStorage.getItem(issuesKey(userId)))
  const raw = JSON.stringify({ version: 1, items: [{ ...issue, id: crypto.randomUUID(), createdAt: new Date().toISOString(), resolved: false }, ...items] })
  readIssues(raw)
  localStorage.setItem(issuesKey(userId), raw)
}
export function resolveIssue(userId: number, id: string, resolved: boolean): void {
  const items = readIssues(localStorage.getItem(issuesKey(userId)))
  const item = items.find(item => item.id === id)
  if (!item) throw new Error('记录不存在。')
  item.resolved = resolved
  localStorage.setItem(issuesKey(userId), JSON.stringify({ version: 1, items }))
}
