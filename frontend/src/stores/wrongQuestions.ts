import { ref, watch } from 'vue'
import { questionStorage as localStorage } from '@/utils/questionStorage'
import { defineStore } from 'pinia'
import { useAuthStore } from '@/stores/auth'
import { backupBeforeChange } from '@/utils/questionBackup'
import { sourceAnswers } from '@/utils/questionSession'
import { isAnswerKey, resolveQuestionExplanation } from '@/utils/questionBank'
import type { AnswerKey, PracticeQuestion, QuestionBank, WrongQuestion } from '@/types/questionBank'

interface WrongQuestionData {
  version: 1
  items: WrongQuestion[]
  migratedBanks: string[]
  attempts: Record<string, { correctCount: number; wrongCount: number; lastAnsweredAt?: string }>
  recordedAttempts?: string[]
  attemptAnswers?: Record<string, AnswerKey>
}

/** Reject damaged storage instead of overwriting the user's retained mistakes. */
function decode(raw: string | null): WrongQuestionData {
  if (!raw) return { version: 1, items: [], migratedBanks: [], attempts: {} }
  const value = JSON.parse(raw) as WrongQuestionData
  if (!value || value.version !== 1 || !Array.isArray(value.items) || !Array.isArray(value.migratedBanks)
    || !value.migratedBanks.every(id => typeof id === 'string')) throw new Error('错题库数据格式无效')
  if (value.attempts === undefined) value.attempts = {}
  if (value.recordedAttempts !== undefined && (!Array.isArray(value.recordedAttempts) || !value.recordedAttempts.every(id => typeof id === 'string'))) throw new Error('答题凭据格式无效')
  if (value.attemptAnswers !== undefined && (!value.attemptAnswers || typeof value.attemptAnswers !== 'object' || Array.isArray(value.attemptAnswers) || !Object.values(value.attemptAnswers).every(isAnswerKey))) throw new Error('作答凭据答案无效')
  if (!value.attempts || typeof value.attempts !== 'object' || Array.isArray(value.attempts)) throw new Error('答题次数格式无效')
  for (const [key, counts] of Object.entries(value.attempts)) {
    const identity = JSON.parse(key)
    if (!Array.isArray(identity) || identity.length !== 2 || typeof identity[0] !== 'string'
      || !Number.isSafeInteger(identity[1]) || identity[1] < 1 || JSON.stringify(identity) !== key
      || !counts || !Number.isSafeInteger(counts.correctCount) || counts.correctCount < 0
      || !Number.isSafeInteger(counts.wrongCount) || counts.wrongCount < 0) throw new Error('答题次数格式无效')
    if (counts.lastAnsweredAt !== undefined && (typeof counts.lastAnsweredAt !== 'string' || !Number.isFinite(Date.parse(counts.lastAnsweredAt)))) throw new Error('答题时间格式无效')
  }
  const keys = new Set<string>()
  for (const item of value.items) {
    const q = item?.question
    if (!item || typeof item.bankId !== 'string' || typeof item.bankName !== 'string'
      || !q || !Number.isSafeInteger(q.id) || q.id < 1 || typeof q.title !== 'string'
      || typeof q.explanation !== 'string' || !isAnswerKey(q.answer) || (item.lastAnswer !== null && !isAnswerKey(item.lastAnswer))
      || !Array.isArray(q.options) || q.options.length !== 4
      || !q.options.every((o, i) => o && o.key === 'ABCD'[i] && typeof o.text === 'string')
      || item.key !== JSON.stringify([item.bankId, q.id]) || keys.has(item.key)) throw new Error('错题库数据格式无效')
    keys.add(item.key)
    if (item.important !== undefined && typeof item.important !== 'boolean') throw new Error('重点标记格式无效')
    for (const field of ['correctCount', 'wrongCount'] as const) {
      if (item[field] === undefined) item[field] = 0
      if (!Number.isSafeInteger(item[field]) || item[field] < 0) throw new Error('错题次数格式无效')
    }
    // Seed the independent ledger from legacy entries without recounting attempts.
    const counts = value.attempts[item.key] ?? { correctCount: 0, wrongCount: 0 }
    counts.correctCount = Math.max(counts.correctCount, item.correctCount)
    counts.wrongCount = Math.max(counts.wrongCount, item.wrongCount)
    value.attempts[item.key] = counts
    Object.assign(item, counts)
  }
  return value
}

export const useWrongQuestionsStore = defineStore('wrongQuestions', () => {
  const auth = useAuthStore()
  const items = ref<WrongQuestion[]>([])
  const attempts = ref<WrongQuestionData['attempts']>({})
  const error = ref('')
  let storageKey: string | null = null

  function read(): WrongQuestionData {
    if (!storageKey) throw new Error('请先登录')
    return decode(localStorage.getItem(storageKey))
  }

  watch(() => auth.user?.id, id => {
    storageKey = id === undefined ? null : `wrong-question-bank:v1:user:${id}`
    items.value = []
    attempts.value = {}
    error.value = ''
    if (!storageKey) return
    try {
      const data = read()
      items.value = data.items
      attempts.value = data.attempts
    } catch (cause) {
      console.warn('[Wrong questions] Restore failed', cause)
      error.value = '错题库读取失败，原始记录已保留，请刷新重试。'
    }
  }, { immediate: true, flush: 'sync' })

  function save(data: WrongQuestionData): void {
    if (!storageKey) throw new Error('请先登录')
    for (const item of data.items) Object.assign(item, data.attempts[item.key])
    localStorage.setItem(storageKey, JSON.stringify(data))
    items.value = data.items
    attempts.value = data.attempts
    error.value = ''
  }

  function entry(bankId: string, bankName: string, q: PracticeQuestion, lastAnswer: AnswerKey | null): WrongQuestion {
    return {
      key: JSON.stringify([bankId, q.id]), bankId, bankName, lastAnswer,
      correctCount: 0, wrongCount: 0,
      question: { id: q.id, title: q.title, options: q.options.map(o => ({ ...o })), answer: q.answer, explanation: q.explanation, ...(q.diagram && ['student-course', 'student-application', 'master-data-process'].includes(q.diagram) ? { diagram: q.diagram } : {}) },
    }
  }

  // Read before every mutation so changes from other open tabs are not overwritten.
  function record(bankId: string, bankName: string, question: PracticeQuestion, answer: AnswerKey, attemptId?: string): AnswerKey {
    try {
      const data = read()
      if (attemptId && data.recordedAttempts?.includes(attemptId)) return data.attemptAnswers?.[attemptId] ?? answer
      const key = JSON.stringify([bankId, question.id])
      let item = data.items.find(existing => existing.key === key)
      const counts = data.attempts[key] ?? { correctCount: 0, wrongCount: 0 }
      if (answer === question.answer) counts.correctCount += 1
      else counts.wrongCount += 1
      data.attempts[key] = counts
      data.attempts[key]!.lastAnsweredAt = new Date().toISOString()
      if (attemptId) data.recordedAttempts = [...(data.recordedAttempts ?? []), attemptId]
      if (attemptId) data.attemptAnswers = { ...data.attemptAnswers, [attemptId]: answer }
      if (!item && answer !== question.answer) {
        item = entry(bankId, bankName, question, answer)
        data.items.unshift(item)
      }
      if (item && answer !== question.answer) item.lastAnswer = answer
      save(data)
      return answer
    } catch (cause) {
      error.value = '答题次数保存失败，请检查浏览器存储后重新选择答案。'
      throw cause
    }
  }

  function retain(bankId: string, bankName: string, question: PracticeQuestion, answer: AnswerKey | null = null): void {
    try {
      const data = read()
      const item = entry(bankId, bankName, question, answer)
      const existing = data.items.find(saved => saved.key === item.key)
      if (existing) {
        item.important = existing.important
        item.correctCount = existing.correctCount
        item.wrongCount = existing.wrongCount
      }
      data.items = [item, ...data.items.filter(existing => existing.key !== item.key)]
      save(data)
    } catch (cause) {
      error.value = '错题保存失败，请检查浏览器存储后重试。'
      throw cause
    }
  }

  /** Import each bank's old progress once; manual removal must never resurrect it on reload. */
  function migrate(banks: QuestionBank[]): void {
    if (!storageKey || !auth.user) return
    try {
      const data = read()
      let changed = false
      for (const bank of banks) {
        // Refresh explanations only when the saved question still matches its source.
        for (const item of data.items.filter(item => item.bankId === bank.id)) {
          const source = bank.questions.find(question => question.id === item.question.id)
          const explanation = resolveQuestionExplanation(item.question, source)
          if (explanation !== item.question.explanation) {
            item.question.explanation = explanation
            changed = true
          }
        }
        if (data.migratedBanks.includes(bank.id)) continue
        const answers = sourceAnswers(localStorage.getItem(`question-bank:${bank.id}:v1:user:${auth.user.id}`), bank)
        for (const question of bank.questions) {
          const previous = answers.find(item => item.questionId === question.id)
          const answer = previous?.answer
          const key = JSON.stringify([bank.id, question.id])
          if (isAnswerKey(answer) && previous && !previous.correct && !data.items.some(item => item.key === key)) {
            data.items.push(entry(bank.id, bank.name, question, answer))
          }
        }
        data.migratedBanks.push(bank.id)
        changed = true
      }
      if (changed) save(data)
      else {
        items.value = data.items
        attempts.value = data.attempts
      }
    } catch (cause) {
      console.warn('[Wrong questions] Migration failed', cause)
      error.value = '历史错题读取或保存失败，原记录已保留，请检查浏览器存储后刷新重试。'
    }
  }

  /** Use lifetime counts; legacy current mistakes establish only a one-error lower bound. */
  function recoveryCandidates(banks: QuestionBank[], minimumWrong = 1): WrongQuestion[] {
    if (![1, 3, 5].includes(minimumWrong)) throw new Error('请选择有效的答错次数')
    const data = read()
    if (!auth.user) throw new Error('请先登录')
    const keys = new Set(data.items.map(item => item.key))
    const candidates: WrongQuestion[] = []
    for (const bank of banks) {
      const answers = sourceAnswers(localStorage.getItem(`question-bank:${bank.id}:v1:user:${auth.user.id}`), bank)
      for (const question of bank.questions) {
        const previous = answers.find(item => item.questionId === question.id)
        const answer = previous?.answer
        const key = JSON.stringify([bank.id, question.id])
        const wrongCount = Math.max(data.attempts[key]?.wrongCount ?? 0, previous && !previous.correct ? 1 : 0)
        if (wrongCount < minimumWrong || keys.has(key)) continue
        const candidate = entry(bank.id, bank.name, question, isAnswerKey(answer) && previous && !previous.correct ? answer : null)
        Object.assign(candidate, data.attempts[key])
        candidates.push(candidate)
        keys.add(key)
      }
    }
    return candidates
  }

  function recoverFromProgress(banks: QuestionBank[], minimumWrong = 1): number {
    const candidates = recoveryCandidates(banks, minimumWrong)
    const data = read()
    if (candidates.length) save({ ...data, items: [...data.items, ...candidates] })
    return candidates.length
  }

  /** Mark retained questions without affecting answers, counters or source practice. */
  function setImportant(key: string, important: boolean): boolean {
    try {
      const data = read()
      const item = data.items.find(item => item.key === key)
      if (!item) throw new Error('错题已被移除')
      item.important = important
      save(data)
      return true
    } catch (cause) {
      console.warn('[Wrong questions] Mark failed', cause)
      error.value = '重点标记保存失败，请刷新后重试。'
      return false
    }
  }

  function remove(keys: string[]): boolean {
    try {
      const data = read()
      if (data.items.some(item => keys.includes(item.key))) backupBeforeChange(auth.user!.id, `清除错题前备份（${data.items.filter(item => keys.includes(item.key)).length}题）`)
      data.items = data.items.filter(item => !keys.includes(item.key))
      save(data)
      return true
    } catch (cause) {
      console.warn('[Wrong questions] Removal failed', cause)
      error.value = '备份或清除失败，错题记录已保留；请导出数据并检查浏览器存储空间后重试。'
      return false
    }
  }

  return { items, attempts, error, record, retain, migrate, remove, recoveryCandidates, recoverFromProgress, setImportant }
})
