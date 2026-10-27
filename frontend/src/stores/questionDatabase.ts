import { ref } from 'vue'
import { questionBanksApi } from '@/api/questionBanks'
import { configureQuestionStorage, learningKey } from '@/utils/questionStorage'
import { readBackup } from '@/utils/questionBackup'
import { validateQuestions } from '@/utils/questionEditing'
import { saveQuestionSafetyBackup } from '@/utils/questionMigrationBackup'
import type { QuestionBank } from '@/types/questionBank'
import type { QuestionDocument, QuestionDocumentWrite } from '@/types/questionDatabase'

export const questionCatalog = ref<QuestionBank[]>([])
export const databaseStatus = ref<'loading' | 'ready' | 'saving' | 'error'>('loading')
export const databaseError = ref('')
let owner: number | null = null
let revision = 0
let draft: QuestionDocumentWrite | null = null
let scheduled = false
let generation = 0
const prefix = (id: number) => `question-db-outbox:user:${id}:`
const marker = (id: number) => `question-db-migrated:user:${id}`

function capture(id: number): Record<string, string> {
  const records: Record<string, string> = {}
  const suffix = `:user:${id}`
  for (let i = 0; i < localStorage.length; i++) {
    const key = localStorage.key(i)!
    if (learningKey.test(key) && key.endsWith(suffix)) records[key.slice(0, -suffix.length)] = localStorage.getItem(key)!
  }
  return records
}
function validate(document: QuestionDocument): void {
  if (document.account_id !== owner) throw new Error('账号已变更，请重新加载题库')
  if (!Number.isSafeInteger(document.revision) || document.revision < 0) throw new Error('数据库版本无效')
  readBackup(JSON.stringify({ format: 'question-bank-backup', version: 1, createdAt: new Date().toISOString(), records: document.records }))
}
function mirror(id: number, document: QuestionDocument): void {
  validate(document)
  const before = capture(id)
  const names = new Set([...Object.keys(before), ...Object.keys(document.records)])
  try {
    for (const name of names) {
      const key = `${name}:user:${id}`
      const value = document.records[name]
      if (value === undefined) localStorage.removeItem(key)
      else localStorage.setItem(key, value)
    }
  } catch (error) {
    for (const name of names) {
      if (before[name] === undefined) localStorage.removeItem(`${name}:user:${id}`)
      else localStorage.setItem(`${name}:user:${id}`, before[name])
    }
    throw error
  }
}
function fail(error: unknown): void {
  databaseStatus.value = 'error'
  databaseError.value = `数据库同步未完成，已暂停编辑，本地记录保留。${error instanceof Error ? error.message : '请检查网络后重试。'}`
}
async function flush(): Promise<void> {
  scheduled = false
  if (!draft || owner === null || databaseStatus.value === 'error') return
  const request = draft, id = owner, token = generation
  databaseStatus.value = 'saving'
  try {
    const saved = await questionBanksApi.save(request)
    validate(saved)
    // A replay may return a newer document from another device. Never overwrite that document.
    if (saved.revision !== request.revision + 1) throw new Error('其他设备已更新，请重新加载数据库记录。')
    localStorage.removeItem(prefix(id) + request.operation_id)
    if (token !== generation) return
    revision = saved.revision
    draft = null
    databaseStatus.value = 'ready'
  } catch (error) { if (token === generation) fail(error) }
}
function journal(): void {
  if (owner === null) throw new Error('题库尚未连接数据库')
  const next = { account_id: owner, revision, operation_id: draft?.operation_id ?? crypto.randomUUID(), records: capture(owner) }
  // Persist the retry receipt before reporting a successful cache mutation.
  localStorage.setItem(prefix(owner) + next.operation_id, JSON.stringify(next))
  draft = next
  if (!scheduled) { scheduled = true; queueMicrotask(() => { void flush() }) }
}

export async function connectQuestionDatabase(id: number): Promise<void> {
  const token = ++generation
  owner = id; draft = null; scheduled = false
  databaseStatus.value = 'loading'; databaseError.value = ''
  configureQuestionStorage(() => { throw new Error('题库尚未连接数据库') })
  try {
    const catalog = await questionBanksApi.catalog()
    if (token !== generation) return
    if (!Array.isArray(catalog) || !catalog.length) throw new Error('数据库题库目录为空')
    catalog.forEach(bank => validateQuestions(bank.questions))
    let remote = await questionBanksApi.read()
    if (token !== generation) return
    validate(remote)
    const pending = Object.keys(localStorage).filter(key => key.startsWith(prefix(id)))
    for (const key of pending) {
      const request: QuestionDocumentWrite = JSON.parse(localStorage.getItem(key)!)
      validate(request)
      remote = await questionBanksApi.save(request)
      if (token !== generation) return
      validate(remote)
      localStorage.removeItem(key)
    }
    if (!localStorage.getItem(marker(id))) {
      const local = capture(id)
      const original = { records: local, local_backups: localStorage.getItem(`question-bank-backups:v1:user:${id}`) }
      const serialized = JSON.stringify(original)
      const bytes = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(serialized))
      if (token !== generation) return
      const digest = Array.from(new Uint8Array(bytes), b => b.toString(16).padStart(2, '0')).join('')
      // Retain an independent pre-migration copy before touching either database or cache.
      await saveQuestionSafetyBackup(`question-db-migration-backup:user:${id}:${digest}`, serialized)
      if (token !== generation) return
      remote = await questionBanksApi.migrate({ ...original, account_id: id, revision: remote.revision, operation_id: digest })
      if (token !== generation) return
      validate(remote)
      localStorage.setItem(marker(id), digest)
    }
    if (token !== generation) return
    mirror(id, remote)
    questionCatalog.value = catalog
    revision = remote.revision
    databaseStatus.value = 'ready'
    configureQuestionStorage(key => {
      if (!key.endsWith(`:user:${id}`) || databaseStatus.value !== 'ready') throw new Error('数据库未就绪，请等待保存完成或重试。')
    }, journal)
  } catch (error) { if (token === generation) fail(error) }
}

export function disconnectQuestionDatabase(): void {
  generation++; owner = null
  configureQuestionStorage(() => { throw new Error('题库连接已关闭') })
}
export function hasPendingQuestionWrites(): boolean { return draft !== null || databaseStatus.value === 'saving' }
export function notifyQuestionCacheChange(key: string | null): void {
  if (owner !== null && key && learningKey.test(key) && key.endsWith(`:user:${owner}`)) fail(new Error('另一个页面已修改题库，请重新加载。'))
}

export async function reloadQuestionDatabase(id: number): Promise<void> {
  const token = generation
  try {
    const remote = await questionBanksApi.read()
    if (owner !== id || token !== generation) return
    validate(remote)
    const pendingKeys = Object.keys(localStorage).filter(key => key.startsWith(prefix(id)))
    const backup = { records: capture(id), pending: pendingKeys.map(key => localStorage.getItem(key)), createdAt: new Date().toISOString() }
    await saveQuestionSafetyBackup(`question-db-conflict-backup:user:${id}:${crypto.randomUUID()}`, JSON.stringify(backup))
    if (owner !== id || token !== generation) return
    mirror(id, remote)
    for (const key of pendingKeys) localStorage.removeItem(key)
    draft = null
    await connectQuestionDatabase(id)
  } catch (error) { if (token === generation) fail(error) }
}
