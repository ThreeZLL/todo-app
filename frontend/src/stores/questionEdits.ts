import { ref, watch } from 'vue'
import { questionStorage as localStorage } from '@/utils/questionStorage'
import { defineStore } from 'pinia'
import { useAuthStore } from '@/stores/auth'
import { validateQuestions } from '@/utils/questionEditing'
import type { PracticeQuestion, QuestionBank } from '@/types/questionBank'

interface Revision {
  questions: PracticeQuestion[]
  previous: PracticeQuestion[] | null
  nextId: number
}
interface SavedEdits { version: 1; banks: Record<string, Revision> }

function decode(raw: string | null): SavedEdits {
  if (!raw) return { version: 1, banks: {} }
  const value = JSON.parse(raw) as SavedEdits
  if (!value || value.version !== 1 || !value.banks || typeof value.banks !== 'object' || Array.isArray(value.banks)) throw new Error('题目修改记录格式无效。')
  for (const [id, revision] of Object.entries(value.banks)) {
    if (!/^(cdga(?:-\d+)?|custom-[a-zA-Z0-9-]+)$/.test(id) || !revision) throw new Error('题库编号无效。')
    revision.questions = validateQuestions(revision.questions)
    revision.previous = revision.previous === null ? null : validateQuestions(revision.previous)
    const maxId = Math.max(...revision.questions.map(q => q.id), ...(revision.previous ?? []).map(q => q.id))
    if (!Number.isSafeInteger(revision.nextId) || revision.nextId <= maxId) throw new Error('新题编号无效。')
  }
  return value
}

export const useQuestionEditsStore = defineStore('questionEdits', () => {
  const auth = useAuthStore()
  const revisions = ref<Record<string, Revision>>({})
  const error = ref('')
  let key: string | null = null
  let lastRaw: string | null = null
  watch(() => auth.user?.id, id => {
    key = id === undefined ? null : `question-bank-edits:v1:user:${id}`
    revisions.value = {}
    error.value = ''
    lastRaw = null
    if (!key) return
    try {
      lastRaw = localStorage.getItem(key)
      revisions.value = decode(lastRaw).banks
    } catch (cause) {
      console.warn('[Question edits] Restore failed', cause)
      error.value = '题目修改记录读取失败，原记录已保留；请刷新后重试。'
    }
  }, { immediate: true, flush: 'sync' })

  /** Store content and its previous version in one write; refuse stale-tab overwrites. */
  function persist(bankId: string, revision: Revision): void {
    if (!key || error.value) throw new Error('当前无法保存题目，请登录或刷新后重试。')
    if (localStorage.getItem(key) !== lastRaw) throw new Error('另一页面已修改题库，请刷新后重新编辑。')
    const data = decode(JSON.stringify({ version: 1, banks: { ...revisions.value, [bankId]: revision } }))
    const raw = JSON.stringify(data)
    localStorage.setItem(key, raw)
    lastRaw = raw
    revisions.value = data.banks
  }

  function nextId(bank: QuestionBank): number {
    return Math.max(revisions.value[bank.id]?.nextId ?? 1, ...bank.questions.map(q => q.id + 1))
  }

  function save(bank: QuestionBank, questions: PracticeQuestion[]): void {
    const validated = validateQuestions(questions)
    const previous = validateQuestions(revisions.value[bank.id]?.questions ?? bank.questions)
    persist(bank.id, { questions: validated, previous, nextId: Math.max(nextId(bank), ...validated.map(q => q.id + 1)) })
  }

  function undo(bankId: string): void {
    const revision = revisions.value[bankId]
    if (!revision?.previous) throw new Error('没有可撤销的修改。')
    persist(bankId, { questions: revision.previous, previous: null, nextId: revision.nextId })
  }

  return { revisions, error, nextId, save, undo }
})
