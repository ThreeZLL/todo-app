import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { compileFunction } from 'node:vm'
import test from 'node:test'
import ts from 'typescript'
import * as vue from 'vue'
import * as pinia from 'pinia'

const read = path => readFileSync(new URL(path, import.meta.url), 'utf8')
function evaluate(source, dependencies = {}) {
  const module = { exports: {} }
  const js = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText
  compileFunction(js, ['require', 'module', 'exports'])(name => {
    if (name === '@/utils/questionStorage') return evaluate(read('../src/utils/questionStorage.ts'))
    assert.ok(Object.hasOwn(dependencies, name), name)
    return dependencies[name]
  }, module, module.exports)
  return module.exports
}
const utils = evaluate(read('../src/utils/questionBank.ts'))
const editing = evaluate(read('../src/utils/questionEditing.ts'), { '@/utils/questionBank': utils })
const sessions = evaluate(read('../src/utils/questionSession.ts'), { '@/utils/questionBank': utils, '@/utils/questionEditing': editing })
const issues = evaluate(read('../src/utils/questionIssues.ts'))
const backup = evaluate(read('../src/utils/questionBackup.ts'), { '@/utils/questionBank': utils, '@/utils/questionEditing': editing, '@/utils/questionSession': sessions, '@/utils/questionIssues': issues })
const q = JSON.parse(read('../src/data/cdga-questions.json'))[0]
test('practice entry starts unanswered rounds and continues all answered rounds', () => {
  assert.equal(sessions.practiceActionLabel(0), '开始练习')
  assert.equal(sessions.practiceActionLabel(1), '继续练习')
  assert.equal(sessions.practiceActionLabel(100), '继续练习')
})
test('restarting archives each round once while resume preserves history and original grades', () => {
  const bank = { id: 'test', name: 'Test', questions: [q] }
  const first = sessions.newSession(bank)
  first.answers[q.id] = q.answer
  const second = sessions.replacementSession(bank, JSON.stringify(first))
  assert.notEqual(second.sessionId, first.sessionId)
  assert.equal(second.history.length, 1)
  assert.equal(second.history[0].correct, 1)
  assert.deepEqual(second.answers, {})
  const resumed = sessions.readSession(JSON.stringify(second))
  assert.deepEqual(resumed.history, second.history)
  const third = sessions.replacementSession(bank, JSON.stringify(resumed))
  assert.equal(third.history.length, 2)
  assert.equal(third.history[1].answered, 0)
  const legacy = sessions.replacementSession(bank, JSON.stringify({ version: 1, questionId: q.id, answers: { [q.id]: q.answer }, resolvedIds: [] }))
  assert.equal(legacy.history[0].startedAt, '')
  assert.equal(legacy.history[0].correct, 1)
})
const key = (name, id = 1) => `${name}:user:${id}`
const progress = JSON.stringify({ version: 1, questionId: 1, answers: { 1: 'A' }, resolvedIds: [] })
const source = '1、测试题\nA.甲\nB.乙\nC.丙\nD.丁\n正确答案：A'
const wrong = (n, important = false) => JSON.stringify({ version: 1, migratedBanks: ['cdga'], attempts: { '["cdga",1]': { correctCount: 2, wrongCount: n } }, items: [{ key: '["cdga",1]', bankId: 'cdga', bankName: 'CDGA', question: q, lastAnswer: 'A', correctCount: 2, wrongCount: n, important }] })

function withStorage(run) {
  const previous = globalThis.localStorage
  const data = new Map()
  const storage = { get length() { return data.size }, key: index => [...data.keys()][index] ?? null, getItem: k => data.get(k) ?? null, setItem: (k, v) => data.set(k, String(v)), removeItem: k => data.delete(k) }
  globalThis.localStorage = storage
  try { run(data, storage) } finally { globalThis.localStorage = previous }
}

test('capture excludes credentials and other accounts; exports built-in content; validates untrusted files', () => withStorage(data => {
  data.set('access_token', 'secret')
  data.set(key('question-bank:cdga:v1'), progress)
  data.set(key('question-bank:cdga:v1', 2), progress)
  const saved = backup.captureBackup(1, [{ id: 'cdga', name: 'CDGA', questions: [q] }])
  assert.deepEqual(Object.keys(saved.records).sort(), ['question-bank-edits:v1', 'question-bank:cdga:v1'])
  assert.equal(JSON.parse(saved.records['question-bank-edits:v1']).banks.cdga.questions[0].title, q.title)
  for (const records of [{ access_token: '"evil"' }, { 'question-bank:cdga:v1': '{"version":1,"questionId":1,"answers":{"1":"Z"}}' }, { 'wrong-question-bank:v1': wrong(-1) }]) {
    assert.throws(() => backup.readBackup(JSON.stringify({ ...saved, records })))
  }
  assert.throws(() => backup.readBackup(JSON.stringify({ ...saved, version: 8 })))
}))

test('automatic backups are bounded, account isolated, and restore exact versions with undo snapshot', () => withStorage(data => {
  data.set(key('question-bank:cdga:v1'), progress)
  for (let i = 0; i < 7; i++) backup.backupBeforeChange(1, `delete ${i}`)
  assert.equal(backup.listBackups(1).length, 5)
  assert.equal(backup.listBackups(1)[0].reason, 'delete 6')
  assert.equal(backup.listBackups(2).length, 0)
  const saved = backup.captureBackup(1)
  data.set(key('question-bank-library:v1'), JSON.stringify([{ id: 'custom-abc', name: 'new', source }]))
  backup.applyBackup(1, saved, 'restore')
  assert.equal(data.has(key('question-bank-library:v1')), false)
  const undo = backup.listBackups(1)[0].backup
  backup.applyBackup(1, undo, 'restore')
  assert.equal(JSON.parse(data.get(key('question-bank-library:v1')))[0].name, 'new')
}))

test('merge is idempotent: max counters, union mistakes and important flags; keep existing conflicting content', () => withStorage(data => {
  data.set(key('wrong-question-bank:v1'), wrong(3))
  data.set(key('question-bank-library:v1'), JSON.stringify([{ id: 'custom-a', name: 'local', source }]))
  data.set(key('question-bank:cdga:v1'), progress)
  const incoming = backup.captureBackup(1)
  incoming.records['wrong-question-bank:v1'] = wrong(5, true)
  incoming.records['question-bank-library:v1'] = JSON.stringify([{ id: 'custom-a', name: 'remote', source }, { id: 'custom-b', name: 'new', source }])
  incoming.records['question-bank:cdga:v1'] = progress.replace('"A"', '"B"')
  backup.applyBackup(1, incoming, 'merge')
  const first = backup.captureBackup(1).records
  backup.applyBackup(1, incoming, 'merge')
  assert.deepEqual(backup.captureBackup(1).records, first)
  const saved = JSON.parse(first['wrong-question-bank:v1'])
  assert.equal(saved.items.length, 1)
  assert.equal(saved.items[0].wrongCount, 5)
  assert.equal(saved.items[0].important, true)
  assert.equal(saved.attempts['["cdga",1]'].correctCount, 2)
  assert.deepEqual(JSON.parse(first['question-bank-library:v1']).map(b => b.name), ['local', 'new'])
  assert.equal(first['question-bank:cdga:v1'], progress)
}))

test('failed write rolls back and retains pre-change backup; failed backup blocks all changes', () => withStorage((data, storage) => {
  data.set(key('question-bank:cdga:v1'), progress)
  const incoming = backup.captureBackup(1)
  incoming.records['question-bank-library:v1'] = JSON.stringify([{ id: 'custom-a', name: 'new', source }])
  const write = storage.setItem
  storage.setItem = (k, v) => { if (k === key('question-bank-library:v1')) throw new Error('quota'); write(k, v) }
  assert.throws(() => backup.applyBackup(1, incoming, 'merge'))
  assert.deepEqual(backup.captureBackup(1).records, { 'question-bank:cdga:v1': progress })
  assert.equal(backup.listBackups(1).length, 1)
  const before = [...data]
  storage.setItem = () => { throw new Error('quota') }
  assert.throws(() => backup.applyBackup(1, incoming, 'merge'))
  assert.deepEqual([...data], before)
}))

test('removal backs up wrong questions with real store; quota failure leaves entries and counts untouched', () => withStorage((data, storage) => {
  data.set(key('wrong-question-bank:v1'), wrong(3, true))
  pinia.setActivePinia(pinia.createPinia())
  const scope = vue.effectScope()
  const module = evaluate(read('../src/stores/wrongQuestions.ts'), { vue, pinia, '@/stores/auth': { useAuthStore: () => vue.reactive({ user: { id: 1 } }) }, '@/utils/questionBank': utils, '@/utils/questionBackup': backup, '@/utils/questionSession': sessions })
  try {
    scope.run(() => {
      const store = module.useWrongQuestionsStore()
      const write = storage.setItem
      storage.setItem = () => { throw new Error('quota') }
      assert.equal(store.remove(['["cdga",1]']), false)
      assert.equal(store.items.length, 1)
      storage.setItem = write
      assert.equal(store.remove(['["cdga",1]']), true)
      assert.equal(store.items.length, 0)
      assert.equal(store.attempts['["cdga",1]'].wrongCount, 3)
      const saved = JSON.parse(backup.listBackups(1)[0].backup.records['wrong-question-bank:v1'])
      assert.equal(saved.items[0].important, true)
    })
  } finally { scope.stop() }
}))

test('session snapshots preserve order, answers, source identities and retry resume metadata', () => {
  const bank = { id: 'cdga', name: 'Test', questions: [q, { ...q, id: 8, title: 'second' }] }
  const arranged = sessions.arrangePractice([bank], 'all', 'random', {}, [], () => 0)
  const state = sessions.newSession({ id: 'wrong-book', name: 'Wrong', questions: arranged })
  state.answers[1] = 'B'; state.questionId = 2; state.reviewIds = [1]; state.resumeQuestionId = 2; state.attemptRound = 1
  const restored = sessions.readSession(JSON.stringify(state))
  assert.deepEqual(restored, state)
  bank.questions[1].title = 'changed after start'
  assert.equal(restored.sessionQuestions[0].title, 'second')
  assert.equal(restored.sessionQuestions[0].sourceQuestionId, 8)
  assert.deepEqual(sessions.sourceAnswers(JSON.stringify(state), bank), [{ questionId: 8, answer: 'B', correct: q.answer === 'B' }])
  assert.throws(() => sessions.readSession(JSON.stringify({ ...state, reviewIds: [999] })))
  assert.equal(sessions.readSession(progress), null)
})

test('practice filters deduplicate sources and sort by cumulative errors without mutating banks', () => {
  const bank = { id: 'cdga', name: 'Test', questions: [q, { ...q, id: 2 }, { ...q, id: 3 }] }
  const original = structuredClone(bank)
  const counts = { '["cdga",1]': { wrongCount: 2, correctCount: 1 }, '["cdga",2]': { wrongCount: 5, correctCount: 0 } }
  const retained = [{ key: '["cdga",1]', important: true }, { key: '["cdga",2]' }]
  const ids = (filter, order = 'original') => sessions.arrangePractice([bank, bank], filter, order, counts, retained).map(q => q.sourceQuestionId)
  assert.deepEqual(ids('all', 'wrong-count'), [2, 1, 3])
  assert.deepEqual(ids('unanswered'), [3])
  assert.deepEqual(ids('wrong'), [1, 2])
  assert.deepEqual(ids('important'), [1])
  assert.deepEqual(bank, original)
})

test('local issue lifecycle is account scoped, validated, and included with sessions in exports', () => withStorage(data => {
  const issue = { bankId: 'cdga', bankName: 'Test', questionId: 1, title: q.title, kind: '答案疑问', note: '需要核对' }
  issues.addIssue(1, issue)
  const first = issues.readIssues(data.get(issues.issuesKey(1)))[0]
  issues.resolveIssue(1, first.id, true)
  assert.equal(issues.readIssues(data.get(issues.issuesKey(1)))[0].resolved, true)
  assert.deepEqual(issues.readIssues(data.get(issues.issuesKey(2))), [])
  assert.throws(() => issues.addIssue(1, { ...issue, note: '' }))
  const session = sessions.newSession({ id: 'important-book', name: '重点', questions: [q] })
  data.set(key('question-bank:important-book:v1'), JSON.stringify(session))
  const exported = backup.captureBackup(1)
  assert.ok(exported.records['question-issues:v1'])
  assert.ok(exported.records['question-bank:important-book:v1'])
  backup.applyBackup(2, exported, 'merge')
  assert.equal(issues.readIssues(data.get(issues.issuesKey(2))).length, 1)
  assert.equal(sessions.readSession(data.get(key('question-bank:important-book:v1', 2))).sessionId, session.sessionId)
}))

test('one answer receipt survives retry and preserves the first submitted answer without double counting', () => withStorage(() => {
  pinia.setActivePinia(pinia.createPinia())
  const scope = vue.effectScope()
  const module = evaluate(read('../src/stores/wrongQuestions.ts'), { vue, pinia, '@/stores/auth': { useAuthStore: () => vue.reactive({ user: { id: 1 } }) }, '@/utils/questionBank': utils, '@/utils/questionBackup': backup, '@/utils/questionSession': sessions })
  try { scope.run(() => {
    const store = module.useWrongQuestionsStore()
    const answer = q.answer === 'A' ? 'B' : 'A'
    store.record('cdga', 'Test', q, answer, 'round:0:1')
    assert.equal(store.record('cdga', 'Test', q, q.answer, 'round:0:1'), answer)
    assert.equal(store.attempts['["cdga",1]'].wrongCount, 1)
    assert.equal(store.attempts['["cdga",1]'].correctCount, 0)
    assert.ok(store.attempts['["cdga",1]'].lastAnsweredAt)
    store.record('cdga', 'Test', q, q.answer, 'round:1:1')
    assert.equal(store.attempts['["cdga",1]'].correctCount, 1)
  }) } finally { scope.stop() }
}))
