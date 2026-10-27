import { isAnswerKey, restoreQuestionBanks } from '@/utils/questionBank'
import { questionStorage as localStorage } from '@/utils/questionStorage'
import { validateQuestions } from '@/utils/questionEditing'
import { readSession } from '@/utils/questionSession'
import { readIssues } from '@/utils/questionIssues'
import type { QuestionBank, WrongQuestion } from '@/types/questionBank'

type Records = Record<string, string>
export interface QuestionBackup { format: 'question-bank-backup'; version: 1; createdAt: string; records: Records }
export interface BackupEntry { id: string; reason: string; backup: QuestionBackup }
const allowed = /^(question-bank-library:v1|wrong-question-bank:v1|question-bank-edits:v1|question-import-prompt:v1|question-issues:v1|question-bank:(cdga(?:-\d+)?|custom-[a-zA-Z0-9-]+|wrong-book|important-book|mixed-practice):v1)$/
const archiveKey = (userId: number) => `question-bank-backups:v1:user:${userId}`
const keyFor = (name: string, userId: number) => `${name}:user:${userId}`
const object = (value: unknown): value is Record<string, unknown> => !!value && typeof value === 'object' && !Array.isArray(value)
const count = (value: unknown) => Number.isSafeInteger(value) && Number(value) >= 0

/** Validate only allowlisted learning records; never accept arbitrary storage keys. */
function validateRecord(name: string, raw: string): void {
  if (!allowed.test(name)) throw new Error('备份包含不支持的数据类型。')
  const value = JSON.parse(raw)
  if (name === 'question-bank-library:v1') { restoreQuestionBanks(raw); return }
  if (name === 'question-issues:v1') { readIssues(raw); return }
  if (!object(value) || value.version !== 1) throw new Error('学习记录版本或格式无效。')
  if (name === 'question-import-prompt:v1') {
    if (typeof value.text !== 'string' || !value.text.trim() || value.text.length > 20000) throw new Error('提示词格式无效。')
  } else if (name === 'question-bank-edits:v1') {
    if (!object(value.banks)) throw new Error('题目修改记录格式无效。')
    for (const [id, revision] of Object.entries(value.banks)) {
      if (!allowed.test(`question-bank:${id}:v1`) || !object(revision)) throw new Error('题库编号无效。')
      const questions = validateQuestions(revision.questions)
      const previous = revision.previous === null ? [] : validateQuestions(revision.previous)
      if (!count(revision.nextId) || Number(revision.nextId) <= Math.max(...questions.map(q => q.id), ...previous.map(q => q.id))) throw new Error('题目编号无效。')
    }
  } else if (name === 'wrong-question-bank:v1') {
    if (value.attemptAnswers !== undefined && (!object(value.attemptAnswers) || !Object.values(value.attemptAnswers).every(isAnswerKey))) throw new Error('作答凭据答案无效。')
    if (value.recordedAttempts !== undefined && (!Array.isArray(value.recordedAttempts) || !value.recordedAttempts.every(id => typeof id === 'string'))) throw new Error('作答凭据无效。')
    if (!Array.isArray(value.items) || !Array.isArray(value.migratedBanks) || !value.migratedBanks.every(id => typeof id === 'string') || (value.attempts !== undefined && !object(value.attempts))) throw new Error('错题记录格式无效。')
    const keys = new Set<string>()
    for (const item of value.items) {
      if (!object(item) || typeof item.bankId !== 'string' || typeof item.bankName !== 'string') throw new Error('错题来源无效。')
      const q = validateQuestions([item.question])[0]!
      if (item.key !== JSON.stringify([item.bankId, q.id]) || keys.has(String(item.key)) || (item.lastAnswer !== null && !isAnswerKey(item.lastAnswer)) || (item.important !== undefined && typeof item.important !== 'boolean')) throw new Error('错题内容无效。')
      if (![item.correctCount ?? 0, item.wrongCount ?? 0].every(count)) throw new Error('累计次数无效。')
      keys.add(String(item.key))
    }
    for (const [key, counts] of Object.entries(value.attempts ?? {})) {
      const identity = JSON.parse(key)
      if (!Array.isArray(identity) || identity.length !== 2 || typeof identity[0] !== 'string' || !Number.isSafeInteger(identity[1]) || identity[1] < 1 || JSON.stringify(identity) !== key || !object(counts) || !count(counts.correctCount) || !count(counts.wrongCount)) throw new Error('累计次数无效。')
      if (counts.lastAnsweredAt !== undefined && (typeof counts.lastAnsweredAt !== 'string' || !Number.isFinite(Date.parse(counts.lastAnsweredAt)))) throw new Error('答题时间无效。')
    }
  } else {
    readSession(raw)
    if (!Number.isSafeInteger(value.questionId) || Number(value.questionId) < 1 || !object(value.answers) || !Object.entries(value.answers).every(([id, answer]) => /^[1-9]\d*$/.test(id) && Number.isSafeInteger(Number(id)) && isAnswerKey(answer)) || (value.resolvedIds !== undefined && (!Array.isArray(value.resolvedIds) || !value.resolvedIds.every(id => Number.isSafeInteger(id) && id > 0)))) throw new Error('练习进度格式无效。')
  }
}

export function readBackup(raw: string): QuestionBackup {
  if (raw.length > 20000000) throw new Error('备份文件不能超过 20 MB。')
  const value = JSON.parse(raw)
  if (!object(value) || value.format !== 'question-bank-backup' || value.version !== 1 || typeof value.createdAt !== 'string' || !Number.isFinite(Date.parse(value.createdAt)) || !object(value.records)) throw new Error('不是有效的题库备份文件。')
  for (const [name, content] of Object.entries(value.records)) {
    if (typeof content !== 'string') throw new Error('备份内容无效。')
    validateRecord(name, content)
  }
  return value as unknown as QuestionBackup
}

export function captureBackup(userId: number, banks?: QuestionBank[]): QuestionBackup {
  const records: Records = {}
  const suffix = `:user:${userId}`
  for (let i = 0; i < localStorage.length; i++) {
    const key = localStorage.key(i)!
    if (key.endsWith(suffix) && allowed.test(key.slice(0, -suffix.length))) records[key.slice(0, -suffix.length)] = localStorage.getItem(key)!
  }
  // Exports carry built-in content too, so later app revisions cannot change the exported questions.
  if (banks) {
    const edits = JSON.parse(records['question-bank-edits:v1'] ?? '{"version":1,"banks":{}}')
    for (const bank of banks) if (!edits.banks[bank.id]) edits.banks[bank.id] = { questions: bank.questions, previous: null, nextId: Math.max(...bank.questions.map(q => q.id)) + 1 }
    records['question-bank-edits:v1'] = JSON.stringify(edits)
  }
  return readBackup(JSON.stringify({ format: 'question-bank-backup', version: 1, createdAt: new Date().toISOString(), records }))
}

export function listBackups(userId: number): BackupEntry[] {
  const entries = JSON.parse(localStorage.getItem(archiveKey(userId)) ?? '[]')
  if (!Array.isArray(entries) || entries.length > 5) throw new Error('自动备份记录损坏，请先导出当前数据。')
  return entries.map(item => {
    if (!item || typeof item.id !== 'string' || typeof item.reason !== 'string') throw new Error('自动备份记录无效。')
    return { id: item.id, reason: item.reason, backup: readBackup(JSON.stringify(item.backup)) }
  })
}

export function backupBeforeChange(userId: number, reason: string): void {
  const entries = listBackups(userId)
  const entry = { id: crypto.randomUUID(), reason, backup: captureBackup(userId) }
  // Write first; quota failures must prevent the destructive operation.
  localStorage.setItem(archiveKey(userId), JSON.stringify([entry, ...entries].slice(0, 5)))
}

function mergeWrong(current: string, incoming: string): string {
  const a = JSON.parse(current), b = JSON.parse(incoming)
  const attempts: Record<string, { correctCount: number; wrongCount: number; lastAnsweredAt?: string }> = {}
  for (const data of [a, b]) {
    const entries = [...Object.entries(data.attempts ?? {}), ...data.items.map((item: WrongQuestion) => [item.key, item])] as [string, { correctCount?: number; wrongCount?: number; lastAnsweredAt?: string }][]
    for (const [key, counts] of entries) attempts[key] = {
      correctCount: Math.max(attempts[key]?.correctCount ?? 0, counts.correctCount ?? 0),
      wrongCount: Math.max(attempts[key]?.wrongCount ?? 0, counts.wrongCount ?? 0),
      lastAnsweredAt: [attempts[key]?.lastAnsweredAt, counts.lastAnsweredAt].filter((value): value is string => !!value).sort().at(-1),
    }
  }
  const items = new Map<string, WrongQuestion>()
  for (const item of [...b.items, ...a.items] as WrongQuestion[]) items.set(item.key, { ...item, important: !!item.important || !!items.get(item.key)?.important, ...attempts[item.key] })
  return JSON.stringify({ version: 1, items: [...items.values()], attempts, attemptAnswers: { ...b.attemptAnswers, ...a.attemptAnswers }, recordedAttempts: [...new Set([...(a.recordedAttempts ?? []), ...(b.recordedAttempts ?? [])])], migratedBanks: [...new Set([...a.migratedBanks, ...b.migratedBanks])] })
}

export function mergeBackups(current: QuestionBackup, incoming: QuestionBackup): { backup: QuestionBackup; conflicts: number; added: number } {
  const records = { ...current.records }
  let conflicts = 0, added = 0
  for (const [name, raw] of Object.entries(incoming.records)) {
    const existing = records[name]
    if (existing === undefined) { records[name] = raw; added++; continue }
    if (existing === raw) continue
    conflicts++
    if (name === 'wrong-question-bank:v1') records[name] = mergeWrong(existing, raw)
    else if (name === 'question-issues:v1') {
      const a = readIssues(existing), b = readIssues(raw)
      records[name] = JSON.stringify({ version: 1, items: [...a, ...b.filter(item => !a.some(saved => saved.id === item.id))] })
    }
    else if (name === 'question-bank-library:v1') {
      const a = restoreQuestionBanks(existing), b = restoreQuestionBanks(raw)
      records[name] = JSON.stringify([...a, ...b.filter(item => !a.some(saved => saved.id === item.id))])
    } else if (name === 'question-bank-edits:v1') {
      const a = JSON.parse(existing), b = JSON.parse(raw)
      const banks = { ...b.banks, ...a.banks }
      for (const id of Object.keys(a.banks)) if (b.banks[id]) banks[id].nextId = Math.max(a.banks[id].nextId, b.banks[id].nextId)
      records[name] = JSON.stringify({ version: 1, banks })
    }
    // Existing progress, prompt and conflicting question content win by default.
  }
  return { backup: readBackup(JSON.stringify({ ...current, records })), conflicts, added }
}

/** Restore only learning keys, with a durable pre-change snapshot and rollback on write failures. */
export function applyBackup(userId: number, incoming: QuestionBackup, mode: 'merge' | 'restore'): void {
  const validated = readBackup(JSON.stringify(incoming))
  const before = captureBackup(userId)
  const target = mode === 'merge' ? mergeBackups(before, validated).backup : validated
  backupBeforeChange(userId, mode === 'merge' ? '导入前备份' : '恢复前备份')
  const names = new Set([...Object.keys(before.records), ...Object.keys(target.records)])
  try {
    for (const name of names) {
      const raw = target.records[name]
      if (raw === undefined) localStorage.removeItem(keyFor(name, userId))
      else localStorage.setItem(keyFor(name, userId), raw)
    }
  } catch (cause) {
    try {
      for (const name of names) {
        const raw = before.records[name]
        if (raw === undefined) localStorage.removeItem(keyFor(name, userId))
        else localStorage.setItem(keyFor(name, userId), raw)
      }
    } catch { throw new Error('写入和回滚失败，请使用自动备份恢复，暂勿继续答题。') }
    throw cause
  }
}
