import { validateQuestions } from '@/utils/questionEditing'
import { restoreProgress } from '@/utils/questionBank'
import type { PracticeProgress, PracticeQuestion, QuestionBank } from '@/types/questionBank'

export interface LearningRound {
  id: string
  name: string
  startedAt: string
  total: number
  answered: number
  correct: number
}
export interface SessionProgress extends PracticeProgress {
  history?: LearningRound[]
  sessionQuestions: PracticeQuestion[]
  sessionName: string
  sessionId: string
  attemptRound: number
  startedAt: string
  updatedAt: string
  reviewIds: number[] | null
  resumeQuestionId: number | null
}
export function sessionKey(bankId: string, userId: number): string { return `question-bank:${bankId}:v1:user:${userId}` }

export function practiceActionLabel(answered: number): string {
  return answered === 0 ? '开始练习' : '继续练习'
}

/** Keep the original source identity while validating a frozen practice snapshot. */
export function readSession(raw: string | null): SessionProgress | null {
  if (!raw) return null
  const value = JSON.parse(raw)
  if (!value?.sessionQuestions) return null
  const questions = validateQuestions(value.sessionQuestions).map((q, i) => {
    const source = value.sessionQuestions[i]
    if (source.sourceBankId === undefined) return q
    if (typeof source.sourceBankId !== 'string' || !source.sourceBankId || typeof source.sourceBankName !== 'string' || !Number.isSafeInteger(source.sourceQuestionId) || source.sourceQuestionId < 1) throw new Error('练习来源记录无效。')
    return { ...q, sourceBankId: source.sourceBankId, sourceBankName: source.sourceBankName, sourceQuestionId: source.sourceQuestionId }
  })
  const ids = new Set(questions.map(q => q.id))
  if (value.version !== 1 || typeof value.sessionName !== 'string' || typeof value.sessionId !== 'string' || !value.sessionId || !Number.isSafeInteger(value.attemptRound) || value.attemptRound < 0
    || !Number.isFinite(Date.parse(value.startedAt)) || !Number.isFinite(Date.parse(value.updatedAt))
    || !ids.has(value.questionId) || (value.resumeQuestionId !== null && !ids.has(value.resumeQuestionId))
    || (value.reviewIds !== null && (!Array.isArray(value.reviewIds) || !value.reviewIds.length || !value.reviewIds.every((id: number) => ids.has(id))))) throw new Error('练习续做记录无效，请先导出数据。')
  const history: LearningRound[] = value.history ?? []
  if (!Array.isArray(history) || history.some(r => !r || typeof r.id !== 'string' || typeof r.name !== 'string' || (r.startedAt !== '' && !Number.isFinite(Date.parse(r.startedAt))) || ![r.total, r.answered, r.correct].every(Number.isSafeInteger) || r.total < 1 || r.correct < 0 || r.answered < r.correct || r.answered > r.total)) throw new Error('学习记录无效。')
  return { ...restoreProgress(raw, questions), history, sessionQuestions: questions, sessionName: value.sessionName, sessionId: value.sessionId, attemptRound: value.attemptRound,
    startedAt: value.startedAt, updatedAt: value.updatedAt, reviewIds: value.reviewIds, resumeQuestionId: value.resumeQuestionId }
}

export function summarizeRound(session: SessionProgress): LearningRound {
  const answered = session.sessionQuestions.filter(q => session.answers[q.id])
  return { id: session.sessionId, name: session.sessionName, startedAt: session.startedAt, total: session.sessionQuestions.length, answered: answered.length, correct: answered.filter(q => session.answers[q.id] === q.answer).length }
}

/** Archive the previous round in the same atomic write as its replacement. */
export function replacementSession(bank: QuestionBank, raw: string | null): SessionProgress {
  const previous = readSession(raw)
  const next = newSession(bank)
  if (previous) next.history = [...(previous.history ?? []), summarizeRound(previous)]
  else if (raw) {
    const progress = restoreProgress(raw, bank.questions)
    next.history = [{ ...summarizeRound({ ...next, ...progress }), id: crypto.randomUUID(), startedAt: '' }]
  }
  return next
}

export function newSession(bank: QuestionBank): SessionProgress {
  const now = new Date().toISOString()
  return { ...restoreProgress(null, bank.questions), sessionQuestions: JSON.parse(JSON.stringify(bank.questions)) as PracticeQuestion[], sessionName: bank.name, sessionId: crypto.randomUUID(), attemptRound: 0,
    startedAt: now, updatedAt: now, reviewIds: null, resumeQuestionId: null, history: [] }
}

/** Resolve displayed session numbers back to the original question before using old progress. */
export function sourceAnswers(raw: string | null, bank: QuestionBank): { questionId: number; answer: string; correct: boolean }[] {
  const saved = readSession(raw)
  const questions = saved?.sessionQuestions ?? bank.questions
  const progress = restoreProgress(raw, questions)
  return questions.flatMap(q => {
    const answer = progress.answers[q.id]
    return answer && (q.sourceBankId ?? bank.id) === bank.id ? [{ questionId: q.sourceQuestionId ?? q.id, answer, correct: answer === q.answer }] : []
  })
}

export type PracticeOrder = 'original' | 'random' | 'wrong-count'
export type PracticeFilter = 'all' | 'unanswered' | 'wrong' | 'important'
export function arrangePractice(banks: QuestionBank[], filter: PracticeFilter, order: PracticeOrder,
  attempts: Record<string, { correctCount: number; wrongCount: number }>, retained: { key: string; important?: boolean }[], random = Math.random): PracticeQuestion[] {
  const wrong = new Set(retained.map(item => item.key)), important = new Set(retained.filter(item => item.important).map(item => item.key))
  const seen = new Set<string>()
  const questions = banks.flatMap(bank => bank.questions.map(q => ({ ...q, sourceBankId: q.sourceBankId ?? bank.id, sourceBankName: q.sourceBankName ?? bank.name, sourceQuestionId: q.sourceQuestionId ?? q.id })))
    .filter(q => {
      const key = JSON.stringify([q.sourceBankId, q.sourceQuestionId])
      if (seen.has(key)) return false
      seen.add(key)
      const count = attempts[key]
      return filter === 'all' || (filter === 'unanswered' && !(count && count.correctCount + count.wrongCount > 0)) || (filter === 'wrong' && wrong.has(key)) || (filter === 'important' && important.has(key))
    })
  if (order === 'wrong-count') questions.sort((a, b) => (attempts[JSON.stringify([b.sourceBankId, b.sourceQuestionId])]?.wrongCount ?? 0) - (attempts[JSON.stringify([a.sourceBankId, a.sourceQuestionId])]?.wrongCount ?? 0))
  if (order === 'random') for (let i = questions.length - 1; i > 0; i--) {
    const j = Math.floor(random() * (i + 1)); [questions[i], questions[j]] = [questions[j]!, questions[i]!]
  }
  return questions.map((q, i) => ({ ...q, id: i + 1 }))
}
