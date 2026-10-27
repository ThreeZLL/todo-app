import type { AnswerKey, PracticeProgress, PracticeQuestion, SavedQuestionBank, WrongQuestion } from '@/types/questionBank'

/** Refresh only matching source content; changed or deleted sources retain their snapshot notes. */
export function resolveQuestionExplanation(question: PracticeQuestion, source?: PracticeQuestion): string {
  if (!source?.explanation.trim()) return question.explanation
  const matches = source.title === question.title && source.answer === question.answer
    && source.diagram === question.diagram && source.options.length === question.options.length
    && source.options.every((option, index) => option.key === question.options[index]?.key && option.text === question.options[index]?.text)
  return matches ? source.explanation : question.explanation
}

/** Shuffle ties before stable error-rate sorting; leave the stored list untouched. */
export function orderWrongPractice(items: WrongQuestion[], random: () => number = Math.random): WrongQuestion[] {
  const ordered = [...items]
  for (let i = ordered.length - 1; i > 0; i--) {
    const j = Math.floor(random() * (i + 1))
    const item = ordered[i]!
    ordered[i] = ordered[j]!
    ordered[j] = item
  }
  const rate = (item: WrongQuestion): number => {
    const total = item.correctCount + item.wrongCount
    return total ? item.wrongCount / total : 2
  }
  return ordered.sort((a, b) => rate(b) - rate(a))
}

/** Parse the numbered single-choice format used by the supplied question bank; reject incomplete imports. */
export function parseQuestionBank(source: string): PracticeQuestion[] {
  if (!source.trim()) throw new Error('请粘贴题目内容。')
  if (source.length > 200000) throw new Error('题库内容不能超过 20 万字。')
  const blocks = source.replace(/\r\n?/g, '\n').split(/(?=^\s*\d+[、.．])/m)
  const questions: PracticeQuestion[] = []
  for (const block of blocks) {
    if (!block.trim()) continue
    if (!/^\s*\d+[、.．]/.test(block)) {
      if (!questions.length && /^单选题[^\n]*$/.test(block.trim())) continue
      throw new Error('题目需以数字编号开头，例如“1、题目”。')
    }
    const match = block.match(/^\s*(\d+)[、.．]\s*([\s\S]*?)^\s*A[.．、]\s*([\s\S]*?)^\s*B[.．、]\s*([\s\S]*?)^\s*C[.．、]\s*([\s\S]*?)^\s*D[.．、]\s*([\s\S]*?)^\s*正确答案\s*[:：]\s*([A-D])\s*(?:\n\s*答案解析\s*[:：]\s*([\s\S]*?))?\s*(?![\s\S])/m)
    if (!match || match[0].trim() !== block.trim()) throw new Error(`第 ${questions.length + 1} 题格式不完整：需包含题干、A–D 四个选项及一个正确答案。`)
    const id = Number(match[1])
    if (!Number.isSafeInteger(id) || id < 1 || questions.some(q => q.id === id)) throw new Error(`题号 ${match[1]} 无效或重复。`)
    const title = match[2]!.trim()
    const options = ['A', 'B', 'C', 'D'].map((key, i) => ({ key, text: match[i + 3]!.trim() }))
    if (!title || options.some(o => !o.text)) throw new Error(`第 ${id} 题的题干或选项为空。`)
    questions.push({ id, title, options, answer: match[7]!, explanation: match[8]?.trim() ?? '' })
  }
  if (!questions.length) throw new Error('没有找到可导入的单选题。')
  return questions
}

export function restoreQuestionBanks(raw: string | null): SavedQuestionBank[] {
  if (!raw) return []
  const saved: unknown = JSON.parse(raw)
  if (!Array.isArray(saved)) throw new Error('题库存储格式无效。')
  const ids = new Set<string>()
  return saved.map((item: unknown) => {
    if (!item || typeof item !== 'object' || !('id' in item) || typeof item.id !== 'string' || !/^custom-[a-zA-Z0-9-]+$/.test(item.id)
      || !('name' in item) || typeof item.name !== 'string' || !item.name.trim() || item.name.length > 80
      || !('source' in item) || typeof item.source !== 'string' || ids.has(item.id)) throw new Error('题库存储内容无效。')
    parseQuestionBank(item.source)
    ids.add(item.id)
    return { id: item.id, name: item.name, source: item.source }
  })
}

export function isAnswerKey(value: unknown): value is AnswerKey {
  return typeof value === 'string' && ['A', 'B', 'C', 'D'].includes(value)
}

/** Validate saved progress against the current bank before restoring it. */
export function restoreProgress(raw: string | null, questions: PracticeQuestion[]): PracticeProgress {
  const result: PracticeProgress = { version: 1, questionId: questions[0]?.id ?? 1, answers: {}, resolvedIds: [] }
  if (!raw) return result
  const saved: unknown = JSON.parse(raw)
  if (!saved || typeof saved !== 'object' || !('version' in saved) || saved.version !== 1) return result
  if ('questionId' in saved && questions.some(q => q.id === saved.questionId)) {
    result.questionId = saved.questionId as number
  }
  if ('answers' in saved && saved.answers && typeof saved.answers === 'object') {
    for (const question of questions) {
      const answer = Reflect.get(saved.answers, String(question.id))
      if (isAnswerKey(answer)) result.answers[question.id] = answer
    }
  }
  if ('resolvedIds' in saved && Array.isArray(saved.resolvedIds)) {
    const ids = saved.resolvedIds
    result.resolvedIds = questions.filter(q => ids.includes(q.id)).map(q => q.id)
  }
  return result
}
