import type { PracticeQuestion } from '@/types/questionBank'
import { isAnswerKey, parseQuestionBank } from '@/utils/questionBank'

/** Validate persisted and edited content without accepting source-identity overrides. */
export function validateQuestions(value: unknown): PracticeQuestion[] {
  if (!Array.isArray(value) || !value.length || value.length > 10000) throw new Error('题目数量无效。')
  const ids = new Set<number>()
  return value.map((q: unknown) => {
    if (!q || typeof q !== 'object') throw new Error('题目格式无效。')
    const item = q as Record<string, unknown>
    const id = item.id
    if (typeof id !== 'number' || !Number.isSafeInteger(id) || id < 1 || ids.has(id)) throw new Error('题号无效或重复。')
    ids.add(id)
    if (typeof item.title !== 'string' || !item.title.trim() || item.title.length > 20000
      || typeof item.explanation !== 'string' || item.explanation.length > 100000
      || !isAnswerKey(item.answer) || !Array.isArray(item.options) || item.options.length !== 4) {
      throw new Error(`第 ${id} 题需包含题干、A–D 四个选项和一个正确答案。`)
    }
    const options = item.options.map((o: unknown, index: number) => {
      if (!o || typeof o !== 'object' || !('key' in o) || o.key !== 'ABCD'[index]
        || !('text' in o) || typeof o.text !== 'string' || !o.text.trim() || o.text.length > 20000) throw new Error(`第 ${id} 题选项不完整。`)
      return { key: o.key as string, text: o.text.trim() }
    })
    if (item.diagram !== undefined && !['student-course', 'student-application', 'master-data-process'].includes(String(item.diagram))) throw new Error('图示类型无效。')
    return { id, title: item.title.trim(), answer: item.answer, explanation: item.explanation.trim(), options,
      ...(item.diagram ? { diagram: String(item.diagram) } : {}) }
  })
}

export function appendQuestions(current: PracticeQuestion[], source: string, nextId: number): PracticeQuestion[] {
  const added = parseQuestionBank(source)
  return validateQuestions([...current, ...added.map((q, index) => ({ ...q, id: nextId + index }))])
}
