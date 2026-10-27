import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { compileFunction } from 'node:vm'
import { compileScript, parse } from '@vue/compiler-sfc'
import * as vue from 'vue'
import * as pinia from 'pinia'
import ts from 'typescript'

const read = path => readFileSync(new URL(path, import.meta.url), 'utf8')
const bank = JSON.parse(read('../src/data/cdga-questions.json'))

test('lifetime counts survive removal, reentry, reload and correct answers before retention', () => {
  const previousStorage = globalThis.localStorage
  const storage = new Map()
  globalThis.localStorage = { getItem: key => storage.get(key) ?? null, setItem: (key, value) => storage.set(key, value) }
  pinia.setActivePinia(pinia.createPinia())
  const scope = vue.effectScope()
  const auth = vue.reactive({ user: { id: 991 } })
  const module = evaluate(read('../src/stores/wrongQuestions.ts'), {
    vue, pinia, '@/stores/auth': { useAuthStore: () => auth },
    '@/utils/questionBank': evaluate(read('../src/utils/questionBank.ts')),
  })
  try {
    scope.run(() => {
      const store = module.useWrongQuestionsStore()
      const q = bank[0]
      const wrong = q.answer === 'A' ? 'B' : 'A'
      const key = JSON.stringify(['cdga', q.id])
      store.record('cdga', 'CDGA', q, q.answer)
      assert.equal(store.items.length, 0)
      store.record('cdga', 'CDGA', q, wrong)
      store.record('cdga', 'CDGA', q, wrong)
      assert.deepEqual([store.items[0].correctCount, store.items[0].wrongCount], [1, 2])
      store.remove([key])
      assert.equal(store.attempts[key].wrongCount, 2)
      auth.user = { id: 992 }
      assert.equal(store.attempts[key], undefined)
      store.record('cdga', 'CDGA', q, wrong)
      assert.equal(store.items[0].wrongCount, 1)
      auth.user = { id: 991 }
      assert.equal(store.attempts[key].wrongCount, 2)
      assert.equal(store.items.length, 0)
      store.record('cdga', 'CDGA', q, wrong)
      assert.deepEqual([store.items[0].correctCount, store.items[0].wrongCount], [1, 3])
      store.remove([key])
      store.retain('cdga', 'CDGA', q)
      assert.equal(store.items[0].wrongCount, 3)
      const raw = JSON.parse(storage.get('wrong-question-bank:v1:user:991'))
      delete raw.attempts
      storage.set('wrong-question-bank:v1:user:991', JSON.stringify(raw))
      store.remove([key])
      store.record('cdga', 'CDGA', q, wrong)
      assert.equal(store.items[0].wrongCount, 4)
      const before = storage.get('wrong-question-bank:v1:user:991')
      globalThis.localStorage.setItem = () => { throw new Error('quota exceeded') }
      assert.throws(() => store.record('cdga', 'CDGA', q, wrong))
      assert.equal(store.items[0].wrongCount, 4)
      assert.equal(storage.get('wrong-question-bank:v1:user:991'), before)
    })
  } finally {
    scope.stop()
    globalThis.localStorage = previousStorage
  }
})

test('record import filters lifetime error thresholds without recounting or duplicating', () => {
  const previousStorage = globalThis.localStorage
  const storage = new Map()
  globalThis.localStorage = { getItem: key => storage.get(key) ?? null, setItem: (key, value) => storage.set(key, value) }
  pinia.setActivePinia(pinia.createPinia())
  const scope = vue.effectScope()
  const auth = vue.reactive({ user: { id: 903 } })
  const module = evaluate(read('../src/stores/wrongQuestions.ts'), {
    vue, pinia, '@/stores/auth': { useAuthStore: () => auth },
    '@/utils/questionBank': evaluate(read('../src/utils/questionBank.ts')),
  })
  try {
    scope.run(() => {
      const store = module.useWrongQuestionsStore()
      const banks = [{ id: 'cdga', name: 'CDGA', questions: bank.slice(0, 5) }]
      for (const [index, count] of [1, 2, 3, 4, 5].entries()) {
        const q = bank[index]
        for (let i = 0; i < count; i++) store.record('cdga', 'CDGA', q, q.answer === 'A' ? 'B' : 'A')
        store.record('cdga', 'CDGA', q, q.answer)
      }
      store.remove(store.items.map(item => item.key))
      const before = [...storage]
      assert.equal(store.recoveryCandidates(banks, 1).length, 5)
      assert.equal(store.recoveryCandidates(banks, 3).length, 3)
      assert.equal(store.recoveryCandidates(banks, 5).length, 1)
      assert.deepEqual([...storage], before)
      assert.throws(() => store.recoveryCandidates(banks, 2))
      assert.equal(store.recoverFromProgress(banks, 5), 1)
      assert.equal(store.items[0].wrongCount, 5)
      assert.equal(store.items[0].correctCount, 1)
      assert.equal(store.recoverFromProgress(banks, 5), 0)
      assert.equal(store.recoverFromProgress(banks, 3), 2)
      assert.equal(store.items.length, 3)
      assert.equal(store.recoveryCandidates([], 1).length, 0)
    })
  } finally {
    scope.stop()
    globalThis.localStorage = previousStorage
  }
})

test('explicit recovery previews without writes and restores only missing current mistakes', () => {
  const previousStorage = globalThis.localStorage
  const storage = new Map()
  globalThis.localStorage = { getItem: key => storage.get(key) ?? null, setItem: (key, value) => storage.set(key, value) }
  pinia.setActivePinia(pinia.createPinia())
  const scope = vue.effectScope()
  const auth = vue.reactive({ user: { id: 901 } })
  const utils = evaluate(read('../src/utils/questionBank.ts'), {})
  const module = evaluate(read('../src/stores/wrongQuestions.ts'), {
    vue, pinia, '@/stores/auth': { useAuthStore: () => auth }, '@/utils/questionBank': utils,
  })
  try {
    scope.run(() => {
      const store = module.useWrongQuestionsStore()
      const banks = [{ id: 'cdga', name: 'CDGA', questions: bank }]
      const wrong = bank[0].answer === 'A' ? 'B' : 'A'
      const key = 'question-bank:cdga:v1:user:901'
      storage.set(key, JSON.stringify({ version: 1, questionId: 3, answers: { 1: wrong, 2: bank[1].answer } }))
      store.migrate(banks)
      store.remove(store.items.map(item => item.key))
      const before = [...storage]
      assert.equal(store.recoveryCandidates(banks).length, 1)
      assert.deepEqual([...storage], before)
      assert.equal(store.recoverFromProgress(banks), 1)
      assert.equal(store.items[0].question.id, 1)
      assert.equal(store.items[0].wrongCount, 0)
      assert.equal(storage.get(key), new Map(before).get(key))
      assert.equal(store.recoverFromProgress(banks), 0)
      const retainedKey = store.items[0].key
      assert.equal(store.setImportant(retainedKey, true), true)
      store.record('cdga', 'CDGA', bank[0], bank[0].answer)
      store.retain('cdga', 'CDGA', bank[0])
      store.migrate(banks)
      assert.equal(store.items[0].important, true)
      auth.user = { id: 902 }
      assert.equal(store.recoveryCandidates(banks).length, 0)
      auth.user = { id: 901 }
      assert.equal(store.items[0].important, true)
      const persist = globalThis.localStorage.setItem
      globalThis.localStorage.setItem = () => { throw new Error('quota exceeded') }
      assert.equal(store.setImportant(retainedKey, false), false)
      assert.equal(store.items[0].important, true)
      globalThis.localStorage.setItem = persist
      assert.equal(store.setImportant(retainedKey, false), true)
      assert.equal(store.items.length, 1)
      assert.equal(store.items[0].important, false)
      store.remove(store.items.map(item => item.key))
      globalThis.localStorage.setItem = () => { throw new Error('quota exceeded') }
      assert.throws(() => store.recoverFromProgress(banks))
      assert.equal(store.items.length, 0)
      storage.set(key, 'broken json')
      assert.throws(() => store.recoveryCandidates(banks))
    })
  } finally {
    scope.stop()
    globalThis.localStorage = previousStorage
  }
})

test('all 857 built-in questions have aligned, complete answer explanations', () => {
  const counts = [50, 60, 100, 60, 100, 100, 100, 100, 100, 87]
  let total = 0
  for (const [index, count] of counts.entries()) {
    const number = index + 1
    const questions = JSON.parse(read(`../src/data/cdga-questions${number === 1 ? '' : `-${number}`}.json`))
    const notes = JSON.parse(read(`../../data/question-explanations-${number}.json`))
    assert.equal(questions.length, count)
    assert.equal(notes.length, count)
    for (const [position, question] of questions.entries()) {
      const row = notes[position]
      const answer = question.options.find(option => option.key === question.answer)
      assert.equal(question.id, position + 1)
      assert.ok(row.length === 6 || row.length === 7)
      assert.ok(row.every(text => typeof text === 'string' && text.trim()))
      assert.ok(question.explanation.startsWith(`正确答案（题库）：${answer.key}. ${answer.text}\n原因：${row[0]}\n`))
      question.options.forEach((option, i) => {
        assert.ok(question.explanation.includes(`\n${option.key} ${option.text}：${row[i + 1]}\n`))
      })
      assert.ok(question.explanation.includes(`\n记忆要点：${row[5]}`))
      if (row[6]) assert.ok(question.explanation.includes(`\n注意：${row[6]}`))
    }
    total += questions.length
  }
  assert.equal(total, 857)
})

test('known disputed answers remain unchanged and explicitly carry caveats', () => {
  for (const [number, id, answer] of [[7, 38, 'A'], [8, 15, 'D'], [9, 86, 'B'], [10, 61, 'B'], [10, 87, 'C']]) {
    const question = JSON.parse(read(`../src/data/cdga-questions-${number}.json`))[id - 1]
    assert.equal(question.answer, answer)
    assert.match(question.explanation, /\n注意：.+/)
  }
})

test('tenth bank publishes all 87 source questions with a separate library entry', () => {
  const tenth = JSON.parse(read('../src/data/cdga-questions-10.json'))
  const draft = JSON.parse(read('../../data/question-bank-10-draft.json'))
  assert.equal(draft.status, 'published')
  assert.equal(draft.questions.length, 87)
  assert.deepEqual(tenth.map(q => q.id), Array.from({ length: 87 }, (_, i) => i + 1))
  assert.equal(new Set(tenth.map(q => q.title)).size, 87)
  for (const [index, q] of tenth.entries()) {
    for (const field of ['title', 'options', 'answer', 'explanation']) assert.deepEqual(q[field], draft.questions[index][field])
    assert.ok(q.title && q.options.every(option => option.text))
    assert.deepEqual(q.options.map(option => option.key), ['A', 'B', 'C', 'D'])
    assert.match(q.answer, /^[ABCD]$/)
    assert.equal(q.sourceImage, undefined)
    assert.equal(q.answerEvidence, undefined)
  }
  assert.deepEqual(JSON.parse(read('../../backend/data/questions/cdga-questions-10.json')), JSON.parse(read('../src/data/cdga-questions-10.json')))
})

test('ninth bank publishes all 100 source questions with a separate library entry', () => {
  const ninth = JSON.parse(read('../src/data/cdga-questions-9.json'))
  const draft = JSON.parse(read('../../data/question-bank-9-draft.json'))
  assert.equal(draft.status, 'published')
  assert.equal(draft.questions.length, 100)
  assert.deepEqual(ninth.map(q => q.id), Array.from({ length: 100 }, (_, i) => i + 1))
  assert.equal(new Set(ninth.map(q => q.title)).size, 100)
  for (const [index, q] of ninth.entries()) {
    for (const field of ['title', 'options', 'answer', 'explanation']) assert.deepEqual(q[field], draft.questions[index][field])
    assert.ok(q.title && q.options.every(option => option.text))
    assert.deepEqual(q.options.map(option => option.key), ['A', 'B', 'C', 'D'])
    assert.match(q.answer, /^[ABCD]$/)
    assert.equal(q.sourceImage, undefined)
  }
  assert.deepEqual(JSON.parse(read('../../backend/data/questions/cdga-questions-9.json')), JSON.parse(read('../src/data/cdga-questions-9.json')))
})

test('eighth bank publishes all 100 source questions with a separate library entry', () => {
  const eighth = JSON.parse(read('../src/data/cdga-questions-8.json'))
  const draft = JSON.parse(read('../../data/question-bank-8-draft.json'))
  assert.equal(draft.status, 'published')
  assert.equal(draft.questions.length, 100)
  assert.deepEqual(eighth.map(q => q.id), Array.from({ length: 100 }, (_, i) => i + 1))
  assert.equal(new Set(eighth.map(q => q.title)).size, 100)
  for (const [index, q] of eighth.entries()) {
    for (const field of ['title', 'options', 'answer', 'explanation']) assert.deepEqual(q[field], draft.questions[index][field])
    assert.ok(q.title && q.options.every(option => option.text))
    assert.deepEqual(q.options.map(option => option.key), ['A', 'B', 'C', 'D'])
    assert.match(q.answer, /^[ABCD]$/)
    assert.equal(q.sourceImage, undefined)
  }
  assert.deepEqual(JSON.parse(read('../../backend/data/questions/cdga-questions-8.json')), JSON.parse(read('../src/data/cdga-questions-8.json')))
})

test('seventh bank publishes all 100 source questions with a separate library entry', () => {
  const seventh = JSON.parse(read('../src/data/cdga-questions-7.json'))
  const draft = JSON.parse(read('../../data/question-bank-7-draft.json'))
  assert.equal(draft.status, 'published')
  assert.equal(draft.questions.length, 100)
  assert.deepEqual(seventh.map(q => q.id), Array.from({ length: 100 }, (_, i) => i + 1))
  for (const [index, q] of seventh.entries()) {
    for (const field of ['title', 'options', 'answer', 'explanation']) assert.deepEqual(q[field], draft.questions[index][field])
    assert.ok(q.title && q.options.every(option => option.text))
    assert.deepEqual(q.options.map(option => option.key), ['A', 'B', 'C', 'D'])
    assert.match(q.answer, /^[ABCD]$/)
  }
  assert.deepEqual(JSON.parse(read('../../backend/data/questions/cdga-questions-7.json')), JSON.parse(read('../src/data/cdga-questions-7.json')))
})

test('sixth bank publishes all 100 source questions with a separate library entry', () => {
  const sixth = JSON.parse(read('../src/data/cdga-questions-6.json'))
  const draft = JSON.parse(read('../../data/question-bank-6-draft.json'))
  assert.equal(draft.status, 'published')
  assert.equal(draft.questions.length, 100)
  assert.deepEqual(sixth.map(q => q.id), Array.from({ length: 100 }, (_, i) => i + 1))
  for (const [index, q] of sixth.entries()) {
    for (const field of ['title', 'options', 'answer', 'explanation']) assert.deepEqual(q[field], draft.questions[index][field])
    assert.ok(q.title && q.options.every(option => option.text))
    assert.deepEqual(q.options.map(option => option.key), ['A', 'B', 'C', 'D'])
    assert.match(q.answer, /^[ABCD]$/)
  }
  assert.deepEqual(JSON.parse(read('../../backend/data/questions/cdga-questions-6.json')), JSON.parse(read('../src/data/cdga-questions-6.json')))
})

test('fifth bank publishes all 100 source questions with a separate library entry', () => {
  const fifth = JSON.parse(read('../src/data/cdga-questions-5.json'))
  const draft = JSON.parse(read('../../data/question-bank-5-draft.json'))
  assert.equal(draft.status, 'published')
  assert.equal(draft.questions.length, 100)
  assert.deepEqual(fifth.map(q => q.id), Array.from({ length: 100 }, (_, i) => i + 1))
  for (const [index, q] of fifth.entries()) {
    for (const field of ['title', 'options', 'answer', 'explanation']) assert.deepEqual(q[field], draft.questions[index][field])
    assert.ok(q.title && q.options.every(option => option.text))
    assert.deepEqual(q.options.map(option => option.key), ['A', 'B', 'C', 'D'])
    assert.match(q.answer, /^[ABCD]$/)
  }
  assert.deepEqual(JSON.parse(read('../../backend/data/questions/cdga-questions-5.json')), JSON.parse(read('../src/data/cdga-questions-5.json')))
})

test('fourth bank publishes all 60 source questions with both diagrams', () => {
  const fourth = JSON.parse(read('../src/data/cdga-questions-4.json'))
  const draft = JSON.parse(read('../../data/question-bank-4-draft.json'))
  assert.equal(draft.status, 'published')
  assert.deepEqual(fourth.map(q => q.id), Array.from({ length: 60 }, (_, i) => i + 1))
  for (const [index, q] of fourth.entries()) {
    for (const field of ['title', 'options', 'answer', 'explanation']) assert.deepEqual(q[field], draft.questions[index][field])
    assert.deepEqual(q.options.map(o => o.key), ['A', 'B', 'C', 'D'])
    assert.match(q.answer, /^[ABCD]$/)
  }
  assert.equal(fourth[7].diagram, 'student-application')
  assert.equal(fourth[34].diagram, 'master-data-process')
})

test('third bank matches its 100-question published draft and retains the diagram', () => {
  const third = JSON.parse(read('../src/data/cdga-questions-3.json'))
  const draft = JSON.parse(read('../../data/question-bank-3-draft.json'))
  assert.equal(draft.status, 'published')
  assert.equal(third.length, 100)
  assert.deepEqual(third.map(q => q.id), Array.from({ length: 100 }, (_, i) => i + 1))
  for (const [index, q] of third.entries()) {
    for (const field of ['title', 'options', 'answer', 'explanation']) assert.deepEqual(q[field], draft.questions[index][field])
    assert.deepEqual(q.options.map(o => o.key), ['A', 'B', 'C', 'D'])
    assert.ok('ABCD'.includes(q.answer) && q.answer.length === 1)
  }
  assert.equal(third[85].diagram, 'student-course')
})
function evaluate(source, dependencies = {}) {
  const { outputText } = ts.transpileModule(source, {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
  })
  const module = { exports: {} }
  compileFunction(outputText, ['require', 'module', 'exports'])(name => {
    if (name === '@/utils/questionStorage') return evaluate(read('../src/utils/questionStorage.ts'))
    if (name === '@/stores/questionDatabase') return { questionCatalog: vue.ref(Array.from({ length: 10 }, (_, i) => ({ id: i ? `cdga-${i + 1}` : 'cdga', name: 'CDGA 模拟题' + (i ? `（${['', '二', '三', '四', '五', '六', '七', '八', '九', '十'][i]}）` : ''), questions: JSON.parse(read(`../src/data/cdga-questions${i ? '-' + (i + 1) : ''}.json`)) }))) }
    // Backup persistence has its own storage/rollback suite.
    if (name === '@/utils/questionBackup') return { backupBeforeChange() {} }
    if (name === '@/components/QuestionDataPanel.vue') return {}
    if (['@/components/PracticeSettings.vue', '@/components/LearningOverview.vue', '@/components/QuestionIssueList.vue', '@/components/QuestionSearch.vue'].includes(name)) return {}
    if (name === '@/stores/auth' && !dependencies[name]) return { useAuthStore: () => ({ user: { id: 0 } }) }
    if (name === '@/utils/questionIssues') return evaluate(read('../src/utils/questionIssues.ts'))
    if (name === '@/utils/questionSession') return evaluate(read('../src/utils/questionSession.ts'), { '@/utils/questionBank': evaluate(read('../src/utils/questionBank.ts')), '@/utils/questionEditing': evaluate(read('../src/utils/questionEditing.ts'), { '@/utils/questionBank': evaluate(read('../src/utils/questionBank.ts')) }) })
    assert.ok(Object.hasOwn(dependencies, name), `Unexpected import: ${name}`)
    return dependencies[name]
  }, module, module.exports)
  return module.exports
}
const utils = evaluate(read('../src/utils/questionBank.ts'))
function freshStarts(state) {
  const start = state.startPractice
  state.startPractice = () => { start(); if (state.pendingPractice.value) state.launch(state.pendingPractice.value, true) }
}
function sessionStorage(t) {
  const previous = globalThis.localStorage, values = new Map()
  globalThis.localStorage = { getItem: key => values.get(key) ?? null, setItem: (key, value) => values.set(key, value) }
  t.after(() => { globalThis.localStorage = previous })
}

test('library shows newest banks first without mutating persisted creation order', () => {
  const { descriptor } = parse(read('../src/views/QuestionBankLibraryView.vue'))
  const dependencies = {
    vue, '@/stores/auth': { useAuthStore: () => ({ user: null }) },
    '@/stores/wrongQuestions': { useWrongQuestionsStore: () => ({ items: [], migrate() {} }) },
    '@/views/WrongQuestionBankView.vue': {}, '@/views/QuestionBankView.vue': {},
    '@/components/ConfirmDialog.vue': {}, '@/components/QuestionImportPrompt.vue': {}, '@/utils/questionBank': utils,
    '@/components/QuestionBankManager.vue': {}, '@/stores/questionEdits': { useQuestionEditsStore: () => ({ revisions: {}, error: '' }) },
  }
  for (let i = 1; i <= 10; i++) dependencies[`@/data/cdga-questions${i === 1 ? '' : `-${i}`}.json`] = bank
  const component = evaluate(compileScript(descriptor, { id: 'library-order' }).content, dependencies).default
  const scope = vue.effectScope()
  try {
    const state = scope.run(() => component.setup({}, { expose() {} }))
    assert.deepEqual(state.banks.value.map(item => item.id), ['cdga-10', 'cdga-9', 'cdga-8', 'cdga-7', 'cdga-6', 'cdga-5', 'cdga-4', 'cdga-3', 'cdga-2', 'cdga'])
    state.customBanks.value = [
      { id: 'custom-old', name: 'Old', source: sourceText },
      { id: 'custom-new', name: 'New', source: sourceText },
    ]
    assert.deepEqual(state.banks.value.slice(0, 3).map(item => item.id), ['custom-new', 'custom-old', 'cdga-10'])
    assert.deepEqual(state.customBanks.value.map(item => item.id), ['custom-old', 'custom-new'])
    state.selectedId.value = 'cdga'
    assert.equal(state.selectedBank.value.id, 'cdga')
  } finally {
    scope.stop()
  }
})

test('explanation resolution uses matching source notes without changing the saved snapshot', () => {
  const question = { ...structuredClone(bank[0]), explanation: '旧解析' }
  const before = structuredClone(question)
  assert.equal(utils.resolveQuestionExplanation(question, bank[0]), bank[0].explanation)
  assert.equal(utils.resolveQuestionExplanation(question), '旧解析')
  assert.equal(utils.resolveQuestionExplanation(question, { ...bank[0], explanation: '  ' }), '旧解析')
  for (const change of [
    { title: '另一题' }, { answer: bank[0].answer === 'A' ? 'B' : 'A' }, { diagram: 'student-course' },
    { options: bank[0].options.map((option, i) => i ? option : { ...option, text: '不同选项' }) },
  ]) assert.equal(utils.resolveQuestionExplanation(question, { ...bank[0], ...change }), '旧解析')
  assert.deepEqual(question, before)
})

test('record import previews and imports only the selected bank with the same threshold', t => {
  sessionStorage(t)
  const calls = []
  const store = vue.reactive({ items: [],
    recoveryCandidates(banks, threshold) { calls.push(['preview', banks.map(b => b.id), threshold]); return Array(banks.length * (threshold === 1 ? 2 : 1)).fill({}) },
    recoverFromProgress(banks, threshold) { calls.push(['import', banks.map(b => b.id), threshold]); return banks.length },
  })
  const { descriptor } = parse(read('../src/views/WrongQuestionBankView.vue'))
  const component = evaluate(compileScript(descriptor, { id: 'recovery-scope-test' }).content, {
    vue, '@/stores/wrongQuestions': { useWrongQuestionsStore: () => store },
    '@/views/QuestionBankView.vue': {}, '@/components/ConfirmDialog.vue': {}, '@/utils/questionBank': utils,
  }).default
  const state = component.setup({ banks: [{ id: 'a', name: 'First', questions: [] }, { id: 'b', name: 'Second', questions: [] }] }, { expose() {} })
  state.previewRecovery()
  assert.equal(state.recoveryCount.value, 4)
  state.recoveryBankIds.value = ['b']
  state.previewRecovery()
  assert.equal(state.recoveryCount.value, 2)
  assert.deepEqual(state.recoveryCounts.value, { 1: 2, 3: 1, 5: 1 })
  state.changeMinimumWrong({ target: { value: '5' } })
  assert.equal(state.recoveryCount.value, 1)
  state.recover()
  assert.deepEqual(calls.at(-1), ['import', ['b'], 5])
  assert.match(state.recoveryMessage.value, /Second/)
  state.recoveryBankIds.value = ['missing']
  state.previewRecovery()
  assert.equal(state.recoveryCount.value, 0)
  state.recoveryBankIds.value = ['a', 'b']
  state.previewRecovery()
  assert.equal(state.recoveryCount.value, 2)
  state.recover()
  assert.deepEqual(calls.at(-1), ['import', ['a', 'b'], 5])
  state.toggleAllRecoveryBanks()
  assert.equal(state.recoveryCount.value, 0)
  assert.deepEqual(state.recoveryBanks.value, [])
  state.toggleAllRecoveryBanks()
  assert.equal(state.recoveryCount.value, 2)
  assert.equal(state.allRecoveryBanks.value, true)
})

test('wrong-book all and selected practice get source explanations even when snapshots are stale', t => {
  sessionStorage(t)
  const items = bank.slice(0, 3).map((question, index) => ({ key: JSON.stringify(['cdga', question.id]), bankId: 'cdga', bankName: 'CDGA',
    question: { ...structuredClone(question), explanation: index === 2 ? '保留的旧解析' : '' }, correctCount: index, wrongCount: 3 - index }))
  const store = vue.reactive({ items })
  const { descriptor } = parse(read('../src/views/WrongQuestionBankView.vue'))
  const component = evaluate(compileScript(descriptor, { id: 'wrong-explanations-test' }).content, {
    vue, '@/stores/wrongQuestions': { useWrongQuestionsStore: () => store },
    '@/views/QuestionBankView.vue': {}, '@/components/ConfirmDialog.vue': {}, '@/utils/questionBank': utils,
  }).default
  const sources = structuredClone(bank.slice(0, 3))
  sources[2].title += '已变更'
  const state = component.setup({ banks: [{ id: 'cdga', name: 'CDGA', questions: sources }] }, { expose() {} })
  freshStarts(state)
  state.startPractice()
  assert.deepEqual(state.practice.value.questions.map(q => q.explanation), [bank[0].explanation, bank[1].explanation, '保留的旧解析'])
  assert.equal(store.items[0].question.explanation, '')
  state.selected.value = [items[1].key]
  state.startPractice()
  assert.equal(state.practice.value.questions[0].id, 1)
  assert.equal(state.practice.value.questions[0].sourceQuestionId, bank[1].id)
  assert.equal(state.practice.value.questions[0].explanation, bank[1].explanation)
  assert.equal(store.items.length, 3)
  store.items[1].important = true
  state.changeFilter(true)
  assert.deepEqual(state.selected.value, [])
  assert.equal(state.visibleItems.value.length, 1)
  state.selectAll()
  assert.deepEqual(state.selectedKeys.value, [items[1].key])
  state.startPractice()
  assert.equal(state.practice.value.name, '重点题目练习')
  assert.equal(state.practice.value.questions.length, 1)
  assert.equal(state.practice.value.questions[0].sourceQuestionId, bank[1].id)
  state.practice.value = null
  state.startPractice()
  assert.equal(state.practice.value.questions.length, 1)
  state.changeFilter(false)
  assert.equal(state.visibleItems.value.length, 3)
  assert.deepEqual(state.selectedKeys.value, [])
})
test('wrong-book practice prioritizes error rate, randomizes ties and preserves the source list', () => {
  const rows = [
    { key: 'low', correctCount: 9, wrongCount: 1 },
    { key: 'high', correctCount: 1, wrongCount: 9 },
    { key: 'same', correctCount: 2, wrongCount: 18 },
    { key: 'new', correctCount: 0, wrongCount: 0 },
    { key: 'correct', correctCount: 3, wrongCount: 0 },
  ]
  const before = structuredClone(rows)
  const ordered = utils.orderWrongPractice(rows, () => 0.999)
  assert.deepEqual(ordered.map(item => item.key), ['new', 'high', 'same', 'low', 'correct'])
  assert.deepEqual(utils.orderWrongPractice(rows, () => 0).map(item => item.key), ['new', 'high', 'same', 'low', 'correct'])
  const ties = rows.slice(1, 3)
  assert.deepEqual(utils.orderWrongPractice(ties, () => 0).map(item => item.key), ['same', 'high'])
  assert.deepEqual(utils.orderWrongPractice(ties, () => 0.999).map(item => item.key), ['high', 'same'])
  assert.deepEqual(rows, before)
  assert.deepEqual(utils.orderWrongPractice([]), [])
  assert.deepEqual(utils.orderWrongPractice([rows[0]]), [rows[0]])
})
const sourceText = '1、示例题\nA.选项一\nB.选项二\nC.选项三\nD.选项四\n正确答案：B\n答案解析：示例解析'

test('wrong-book view orders all or selected questions once and keeps original identities', t => {
  sessionStorage(t)
  const store = vue.reactive({ items: [
    { key: 'low', bankId: 'cdga', bankName: 'First', question: bank[0], correctCount: 9, wrongCount: 1 },
    { key: 'high', bankId: 'cdga-2', bankName: 'Second', question: bank[1], correctCount: 1, wrongCount: 9 },
    { key: 'new', bankId: 'cdga', bankName: 'First', question: bank[2], correctCount: 0, wrongCount: 0 },
  ] })
  const { descriptor } = parse(read('../src/views/WrongQuestionBankView.vue'))
  const component = evaluate(compileScript(descriptor, { id: 'wrong-order-test' }).content, {
    vue, '@/stores/wrongQuestions': { useWrongQuestionsStore: () => store },
    '@/views/QuestionBankView.vue': {}, '@/components/ConfirmDialog.vue': {}, '@/utils/questionBank': utils,
  }).default
  const state = component.setup({}, { expose() {} })
  freshStarts(state)
  assert.equal(state.visibleItems.value.length, 3)
  assert.deepEqual(state.paperGroups.value.map(group => [group.id, group.count, group.importantCount]), [['cdga', 2, 0], ['cdga-2', 1, 0]])
  state.startPractice()
  assert.deepEqual(state.practice.value.questions.map(q => q.sourceQuestionId), [3, 2, 1])
  assert.deepEqual(state.practice.value.questions.map(q => q.id), [1, 2, 3])
  assert.equal(state.practice.value.questions[1].sourceBankId, 'cdga-2')
  store.items[0].correctCount = 100
  store.items[0].wrongCount = 10
  state.selected.value = ['high', 'low', 'new']
  state.startPractice()
  assert.deepEqual(state.practice.value.questions.map(q => q.sourceQuestionId), [1, 2, 3])
  store.items[1].wrongCount = 10
  state.startPractice()
  assert.deepEqual(state.practice.value.questions.map(q => q.sourceQuestionId), [1, 2, 3])
  store.items[1].wrongCount = 9
  store.items[0].wrongCount = 1
  store.items[0].correctCount = 9
  state.selected.value = []
  state.startPractice()
  store.items[0].wrongCount = 1000
  assert.deepEqual(state.practice.value.questions.map(q => q.sourceQuestionId), [3, 2, 1])
  state.selected.value = ['low', 'high']
  state.startPractice()
  assert.deepEqual(state.practice.value.questions.map(q => q.sourceQuestionId), [1, 2])
  assert.deepEqual(store.items.map(item => item.key), ['low', 'high', 'new'])
  store.items[0].important = true
  store.items[1].important = true
  state.changeFilter(true)
  state.selectAll()
  state.startPractice()
  assert.deepEqual(state.practice.value.questions.map(q => q.sourceQuestionId), [1, 2])
  store.items[1].wrongCount = 2000
  assert.deepEqual(state.practice.value.questions.map(q => q.sourceQuestionId), [1, 2])
  state.practice.value = null
  state.changeFilter(false)
  assert.deepEqual(state.selectedKeys.value, [])
  const groupKeys = id => state.treeGroups.value.find(group => group.id === id).items.map(item => item.key)
  state.toggleGroup(groupKeys('cdga-2'))
  assert.deepEqual(state.selectedKeys.value, ['high'])
  state.startPractice()
  assert.deepEqual(state.practice.value.questions.map(q => q.sourceBankId), ['cdga-2'])
  state.toggleGroup(groupKeys('cdga'))
  assert.equal(state.selectedKeys.value.length, 3)
  assert.equal(state.groupSelection(groupKeys('')).checked, true)
  state.selected.value = ['low', 'high']
  assert.equal(state.groupSelection(groupKeys('cdga')).partial, true)
  state.toggleGroup(groupKeys(''))
  assert.equal(state.selectedKeys.value.length, 3)
  state.toggleGroup(groupKeys(''))
  assert.deepEqual(state.selectedKeys.value, [])
  state.changeFilter(true)
  state.toggleGroup(groupKeys('cdga'))
  assert.deepEqual(state.selectedKeys.value, ['low'])
  store.remove = keys => { store.items = store.items.filter(item => !keys.includes(item.key)); return true }
  state.clearSelected()
  assert.deepEqual(store.items.map(item => item.key), ['high', 'new'])
  assert.equal(state.visibleItems.value.length, 1)
  assert.deepEqual(state.selectedKeys.value, [])
  assert.deepEqual(state.paperGroups.value.map(group => [group.id, group.count, group.importantCount]), [['cdga-2', 1, 1], ['cdga', 1, 0]])
  state.changeFilter(false)
  assert.equal(state.visibleItems.value.length, 2)
})

test('imports multiple questions and rejects incomplete or duplicate question numbers', () => {
  const imported = utils.parseQuestionBank(`单选题，每题仅有一个正确的选项。\n\n${sourceText}\n\n${sourceText.replace('1、', '2、')}`)
  assert.equal(imported.length, 2)
  assert.equal(imported[1].answer, 'B')
  assert.throws(() => utils.parseQuestionBank(`${sourceText}\n${sourceText}`), /重复/)
  assert.throws(() => utils.parseQuestionBank(sourceText.replace('正确答案：B', '正确答案：AB')), /格式不完整/)
  assert.throws(() => utils.parseQuestionBank(sourceText.replace('D.选项四\n', '')), /格式不完整/)
  assert.equal(utils.parseQuestionBank(sourceText.split('\n答案解析')[0])[0].explanation, '')
  assert.deepEqual(utils.restoreQuestionBanks(JSON.stringify([{ id: 'custom-test', name: '测试', source: sourceText }])), [{ id: 'custom-test', name: '测试', source: sourceText }])
  assert.throws(() => utils.restoreQuestionBanks('[{"id":"cdga"}]'), /无效/)
  const explanation = '原因：说明\nA 选项一：分析\n记忆要点：记忆\n注意：争议'
  assert.equal(utils.parseQuestionBank(sourceText.replace('示例解析', explanation))[0].explanation, explanation)
  const multiline = sourceText.replace('示例解析', explanation)
  assert.deepEqual(utils.parseQuestionBank(`${multiline}\n${multiline.replace('1、', '2、')}`).map(q => q.explanation), [explanation, explanation])
})

test('bank contains all 50 numbered single-choice questions with valid answers and explanations', () => {
  assert.deepEqual(bank.map(q => q.id), Array.from({ length: 50 }, (_, i) => i + 1))
  for (const question of bank) {
    assert.deepEqual(question.options.map(o => o.key), ['A', 'B', 'C', 'D'])
    assert.ok(question.title && question.explanation)
    assert.ok(question.options.every(o => o.text))
    assert.ok(question.options.some(o => o.key === question.answer))
  }
})

test('restoring progress excludes removed questions, invalid answers and unsupported versions', () => {
  const saved = utils.restoreProgress(JSON.stringify({ version: 1, questionId: 51, answers: { 1: 'D', 2: 'Z', 999: 'A' } }), bank)
  assert.equal(saved.questionId, 1)
  assert.deepEqual(saved.answers, { 1: 'D' })
  assert.deepEqual(utils.restoreProgress('{"version":2}', bank).answers, {})
  assert.throws(() => utils.restoreProgress('invalid json', bank))
})

test('answers lock, navigation restores results, review resets only wrong answers, accounts stay separate', async () => {
  const previousStorage = globalThis.localStorage
  const storage = new Map()
  globalThis.localStorage = { getItem: key => storage.get(key) ?? null, setItem: (key, value) => storage.set(key, value) }
  const auth = vue.reactive({ user: { id: 101 } })
  const instance = pinia.createPinia()
  pinia.setActivePinia(instance)
  const wrongModule = evaluate(read('../src/stores/wrongQuestions.ts'), {
    vue, pinia, '@/stores/auth': { useAuthStore: () => auth }, '@/utils/questionBank': utils,
  })
  const { descriptor } = parse(read('../src/views/QuestionBankView.vue'))
  const component = evaluate(compileScript(descriptor, { id: 'question-bank-test' }).content, {
    vue, '@/components/ConfirmDialog.vue': {}, '@/stores/auth': { useAuthStore: () => auth },
    '@/data/cdga-questions.json': bank, '@/utils/questionBank': utils,
    '@/stores/wrongQuestions': wrongModule,
  }).default
  const scope = vue.effectScope()
  try {
    const state = scope.run(() => component.setup({}, { expose() {} }))
    assert.equal(state.selected.value, undefined)
    state.answer('A')
    state.answer('D')
    assert.equal(state.selected.value, 'A')
    assert.equal(wrongModule.useWrongQuestionsStore().items[0].wrongCount, 1)
    assert.equal(state.currentWrongCount.value, 1)
    assert.equal(state.wrongQuestions.value.length, 1)
    state.move(1)
    state.answer('B')
    assert.equal(state.correctCount.value, 1)
    state.move(-1)
    assert.equal(state.selected.value, 'A')
    const restored = utils.restoreProgress(storage.get(state.storageKey.value), bank)
    assert.equal(restored.answers[1], 'A')
    state.reviewWrong()
    assert.deepEqual(state.reviewIds.value, [1])
    assert.equal(state.selected.value, undefined)
    assert.equal(state.progress.value.answers[2], 'B')
    state.answer('D')
    assert.equal(state.completed.value, true)
    assert.equal(state.wrongQuestions.value.length, 0)
    assert.equal(state.reviewQuestions.value.length, 0)
    assert.equal(wrongModule.useWrongQuestionsStore().items[0].correctCount, 1)
    auth.user = { id: 102 }
    await vue.nextTick()
    assert.equal(state.answeredCount.value, 0)
    auth.user = { id: 101 }
    await vue.nextTick()
    assert.equal(state.answeredCount.value, 2)
    assert.deepEqual(state.reviewIds.value, [1])
    state.resumePractice()
    state.goTo(50)
    state.move(1)
    assert.equal(state.current.value.id, 50)
    state.restart()
    assert.equal(state.answeredCount.value, 0)
    assert.equal(state.current.value.id, 1)
  } finally {
    scope.stop()
    pinia.disposePinia(instance)
    globalThis.localStorage = previousStorage
  }
})

test('manual retention accepts unanswered and correct questions without changing progress and retains source identity', () => {
  const previousStorage = globalThis.localStorage
  const storage = new Map()
  globalThis.localStorage = { getItem: key => storage.get(key) ?? null, setItem: (key, value) => storage.set(key, value) }
  const instance = pinia.createPinia()
  pinia.setActivePinia(instance)
  const auth = vue.reactive({ user: { id: 301 } })
  const wrongModule = evaluate(read('../src/stores/wrongQuestions.ts'), {
    vue, pinia, '@/stores/auth': { useAuthStore: () => auth }, '@/utils/questionBank': utils,
  })
  const { descriptor } = parse(read('../src/views/QuestionBankView.vue'))
  const component = evaluate(compileScript(descriptor, { id: 'manual-retain-test' }).content, {
    vue, '@/components/ConfirmDialog.vue': {}, '@/stores/auth': { useAuthStore: () => auth },
    '@/data/cdga-questions.json': bank, '@/utils/questionBank': utils,
    '@/stores/wrongQuestions': wrongModule,
  }).default
  const scope = vue.effectScope()
  try {
    const store = wrongModule.useWrongQuestionsStore()
    const state = scope.run(() => component.setup({}, { expose() {} }))
    state.retainCurrent()
    assert.equal(store.items[0].lastAnswer, null)
    assert.equal(state.answeredCount.value, 0)
    assert.equal(state.retained.value, true)
    state.retainCurrent()
    assert.equal(store.items.length, 1)
    store.migrate([])
    assert.equal(store.items[0].lastAnswer, null)
    state.move(1)
    state.answer(bank[1].answer)
    const savedProgress = storage.get(state.storageKey.value)
    state.retainCurrent()
    assert.equal(store.items[0].lastAnswer, bank[1].answer)
    assert.equal(state.correctCount.value, 1)
    const afterRetain = JSON.parse(storage.get(state.storageKey.value))
    const beforeRetain = JSON.parse(savedProgress)
    delete afterRetain.updatedAt; delete beforeRetain.updatedAt
    assert.deepEqual(afterRetain, beforeRetain)
    store.remove([store.items[0].key])
    assert.equal(state.retained.value, false)
    globalThis.localStorage.setItem = () => { throw new Error('quota exceeded') }
    state.retainCurrent()
    assert.equal(state.retained.value, false)
    assert.match(state.retainError.value, /加入错题失败/)
    globalThis.localStorage.setItem = (key, value) => storage.set(key, value)
    const review = scope.run(() => component.setup({ transient: true, questionBank: {
      id: 'wrong-book', name: 'Review', questions: [{ ...bank[1], id: 1, sourceBankId: 'cdga-6', sourceBankName: 'Sixth', sourceQuestionId: 42 }],
    } }, { expose() {} }))
    review.retainCurrent()
    assert.equal(store.items[0].bankId, 'cdga-6')
    assert.equal(store.items[0].question.id, 42)
    assert.equal(review.retained.value, true)
    const beforeRemoval = JSON.stringify(review.progress.value)
    assert.equal(review.currentWrongCount.value, 0)
    review.toggleCurrentImportant()
    assert.equal(review.retainedEntry.value.important, true)
    assert.equal(store.items.find(item => item.bankId === 'cdga-6' && item.question.id === 42).important, true)
    assert.equal(JSON.stringify(review.progress.value), beforeRemoval)
    const persistMark = globalThis.localStorage.setItem
    globalThis.localStorage.setItem = () => { throw new Error('quota exceeded') }
    review.toggleCurrentImportant()
    assert.equal(review.retainError.value, '重点标记保存失败，请重试。')
    assert.equal(review.retainedEntry.value.important, true)
    globalThis.localStorage.setItem = persistMark
    review.toggleCurrentImportant()
    assert.equal(review.retainError.value, '')
    assert.equal(review.retainedEntry.value.important, false)
    assert.equal(review.retained.value, true)
    review.requestRemoval()
    assert.equal(review.pendingRemoval.value.key, JSON.stringify(['cdga-6', 42]))
    review.pendingRemoval.value = null
    review.removeCurrent()
    assert.equal(review.retained.value, true)
    review.requestRemoval()
    globalThis.localStorage.setItem = () => { throw new Error('quota exceeded') }
    review.removeCurrent()
    assert.equal(review.retained.value, true)
    assert.match(review.retainError.value, /移除失败/)
    globalThis.localStorage.setItem = (key, value) => storage.set(key, value)
    review.requestRemoval()
    review.removeCurrent()
    assert.equal(review.retained.value, false)
    assert.equal(store.items.some(item => item.bankId === 'cdga-6' && item.question.id === 42), false)
    assert.equal(JSON.stringify(review.progress.value), beforeRemoval)
    assert.equal(store.items.some(item => item.bankId === 'cdga'), true)
    review.retainCurrent()
    assert.deepEqual(review.reviewQuestions.value.map(q => q.id), [])
    assert.deepEqual(state.reviewQuestions.value.map(q => q.id), [1])
    state.retainCurrent()
    assert.deepEqual(state.reviewQuestions.value.map(q => q.id), [1, 2])
    assert.equal(state.wrongQuestions.value.length, 0)
    state.move(1)
    state.answer(bank[2].answer)
    state.reviewWrong()
    assert.deepEqual(state.reviewIds.value, [1, 2])
    assert.equal(state.progress.value.answers[1], undefined)
    assert.equal(state.progress.value.answers[2], undefined)
    assert.equal(state.progress.value.answers[3], bank[2].answer)
    state.answer(bank[0].answer === 'A' ? 'B' : 'A')
    assert.deepEqual(state.reviewQuestions.value.map(q => q.id), [1, 2])
    state.move(1)
    globalThis.localStorage.setItem = () => { throw new Error('quota exceeded') }
    state.answer(bank[1].answer)
    assert.equal(state.selected.value, undefined)
    assert.equal(state.retained.value, true)
    assert.match(state.storageError.value, /保存失败/)
    globalThis.localStorage.setItem = (key, value) => storage.set(key, value)
    state.answer(bank[1].answer)
    assert.equal(state.selected.value, bank[1].answer)
    assert.equal(state.retained.value, true)
    assert.deepEqual(state.reviewQuestions.value.map(q => q.id), [1])
    state.reviewWrong()
    assert.deepEqual(state.reviewIds.value, [1])
    state.answer(bank[0].answer)
    assert.equal(state.reviewQuestions.value.length, 0)
    assert.equal(state.completed.value, true)
    assert.equal(store.items.filter(item => item.bankId === 'cdga').length, 2)
    const restored = utils.restoreProgress(storage.get(state.storageKey.value), bank)
    assert.deepEqual(restored.resolvedIds, [1, 2])
    store.migrate([{ id: 'cdga', name: 'CDGA', questions: bank }])
    assert.equal(store.items.filter(item => item.bankId === 'cdga').length, 2)
    state.retainCurrent()
    assert.deepEqual(state.reviewQuestions.value.map(q => q.id), [1])
  } finally {
    scope.stop()
    pinia.disposePinia(instance)
    globalThis.localStorage = previousStorage
  }
})

test('wrong-book counters persist, isolate sources, upgrade legacy records and do not count retention', () => {
  const previousStorage = globalThis.localStorage
  const storage = new Map()
  globalThis.localStorage = { getItem: key => storage.get(key) ?? null, setItem: (key, value) => storage.set(key, value) }
  const instance = pinia.createPinia()
  pinia.setActivePinia(instance)
  const auth = vue.reactive({ user: { id: 401 } })
  const module = evaluate(read('../src/stores/wrongQuestions.ts'), {
    vue, pinia, '@/stores/auth': { useAuthStore: () => auth }, '@/utils/questionBank': utils,
  })
  try {
    const store = module.useWrongQuestionsStore()
    store.record('cdga', 'CDGA', bank[0], 'A')
    store.record('cdga', 'CDGA', bank[0], 'D')
    store.record('cdga', 'CDGA', bank[0], 'B')
    store.retain('cdga', 'CDGA', bank[0], 'D')
    assert.deepEqual([store.items[0].correctCount, store.items[0].wrongCount], [1, 2])
    store.retain('cdga-2', 'Second', bank[0])
    assert.deepEqual([store.items[0].correctCount, store.items[0].wrongCount], [0, 0])
    store.migrate([])
    assert.deepEqual([store.items[1].correctCount, store.items[1].wrongCount], [1, 2])
    const raw = JSON.parse(storage.get('wrong-question-bank:v1:user:401'))
    delete raw.items[0].correctCount
    delete raw.items[0].wrongCount
    storage.set('wrong-question-bank:v1:user:401', JSON.stringify(raw))
    auth.user = { id: 402 }
    assert.equal(store.items.length, 0)
    auth.user = { id: 401 }
    assert.deepEqual([store.items[0].correctCount, store.items[0].wrongCount], [0, 0])
    const saved = storage.get('wrong-question-bank:v1:user:401')
    globalThis.localStorage.setItem = () => { throw new Error('quota exceeded') }
    assert.throws(() => store.record('cdga', 'CDGA', bank[0], 'D'))
    assert.equal(storage.get('wrong-question-bank:v1:user:401'), saved)
    assert.equal(store.items[1].correctCount, 1)
  } finally {
    pinia.disposePinia(instance)
    globalThis.localStorage = previousStorage
  }
})

test('explanation refresh preserves retained answers, counters, source changes and removals', () => {
  const previousStorage = globalThis.localStorage
  const storage = new Map()
  globalThis.localStorage = { getItem: key => storage.get(key) ?? null, setItem: (key, value) => storage.set(key, value) }
  const instance = pinia.createPinia()
  pinia.setActivePinia(instance)
  const auth = vue.reactive({ user: { id: 501 } })
  const { useWrongQuestionsStore } = evaluate(read('../src/stores/wrongQuestions.ts'), {
    vue, pinia, '@/stores/auth': { useAuthStore: () => auth }, '@/utils/questionBank': utils,
  })
  try {
    const store = useWrongQuestionsStore()
    const original = bank.slice(0, 6).map(q => ({ ...structuredClone(q), explanation: '旧解析' }))
    original.forEach(q => store.retain('cdga', 'CDGA', q, 'A'))
    store.record('cdga', 'CDGA', original[0], original[0].answer)
    store.migrate([{ id: 'cdga', name: 'CDGA', questions: original }])
    const before = JSON.parse(JSON.stringify(store.items))
    const updated = structuredClone(original)
    updated.forEach(q => { q.explanation = '新解析' })
    updated[1].title += '修改'
    updated[2].options[0].text += '修改'
    updated[3].answer = updated[3].answer === 'A' ? 'B' : 'A'
    updated[4].diagram = 'student-course'
    updated.pop()
    const banks = [{ id: 'cdga', name: 'CDGA', questions: updated }]
    store.migrate(banks)
    const expected = structuredClone(before)
    expected.find(item => item.question.id === 1).question.explanation = '新解析'
    assert.deepEqual(JSON.parse(JSON.stringify(store.items)), expected)
    const key = 'wrong-question-bank:v1:user:501'
    const saved = storage.get(key)
    updated[0].explanation = '保存失败的解析'
    globalThis.localStorage.setItem = () => { throw new Error('quota exceeded') }
    store.migrate(banks)
    assert.equal(storage.get(key), saved)
    assert.deepEqual(JSON.parse(JSON.stringify(store.items)), expected)
    assert.match(store.error, /原记录已保留/)
    globalThis.localStorage.setItem = (key, value) => storage.set(key, value)
    store.remove([expected.find(item => item.question.id === 1).key])
    storage.set('question-bank:cdga:v1:user:501', JSON.stringify({ version: 1, questionId: 1, answers: { 1: 'A' } }))
    store.migrate(banks)
    assert.equal(store.items.some(item => item.question.id === 1), false)
    auth.user = { id: 502 }
    assert.equal(store.items.length, 0)
  } finally {
    pinia.disposePinia(instance)
    globalThis.localStorage = previousStorage
  }
})

test('explanation lines preserve long option labels, embedded colons and plain custom text', () => {
  const question = structuredClone(bank[0])
  question.options[0].text = '业务场景：' + '跨部门数据管理'.repeat(25)
  const label = `A ${question.options[0].text}：`
  question.explanation = `原因：简短说明\n\n${label}判断依据：业务用途\n记忆要点：统一口径\n注意：争议说明\n自定义：<script>alert(1)</script>`
  const { descriptor } = parse(read('../src/views/QuestionBankView.vue'))
  const component = evaluate(compileScript(descriptor, { id: 'explanation-render-test' }).content, {
    vue, '@/components/ConfirmDialog.vue': {}, '@/stores/auth': { useAuthStore: () => ({ user: null }) },
    '@/data/cdga-questions.json': bank, '@/utils/questionBank': utils,
    '@/stores/wrongQuestions': { useWrongQuestionsStore: () => ({ items: [] }) },
  }).default
  const scope = vue.effectScope()
  try {
    const state = scope.run(() => component.setup({ transient: true, questionBank: { id: 'test', name: 'Test', questions: [question] } }, { expose() {} }))
    assert.deepEqual(state.explanationLines.value, [
      { label: '原因：', text: '简短说明' },
      { label, text: '判断依据：业务用途' },
      { label: '记忆要点：', text: '统一口径' },
      { label: '注意：', text: '争议说明' },
      { label: '', text: '自定义：<script>alert(1)</script>' },
    ])
    assert.doesNotMatch(descriptor.template.content, /v-html/)
  } finally { scope.stop() }
})

test('wrong-book retries include only current-session mistakes and preserve retained history', () => {
  const previousStorage = globalThis.localStorage
  const storage = new Map()
  globalThis.localStorage = { getItem: key => storage.get(key) ?? null, setItem: (key, value) => storage.set(key, value) }
  const instance = pinia.createPinia()
  pinia.setActivePinia(instance)
  const auth = vue.reactive({ user: { id: 601 } })
  const wrongModule = evaluate(read('../src/stores/wrongQuestions.ts'), {
    vue, pinia, '@/stores/auth': { useAuthStore: () => auth }, '@/utils/questionBank': utils,
  })
  const { descriptor } = parse(read('../src/views/QuestionBankView.vue'))
  const component = evaluate(compileScript(descriptor, { id: 'wrong-session-test' }).content, {
    vue, '@/components/ConfirmDialog.vue': {}, '@/stores/auth': { useAuthStore: () => auth },
    '@/data/cdga-questions.json': bank, '@/utils/questionBank': utils, '@/stores/wrongQuestions': wrongModule,
  }).default
  const scope = vue.effectScope()
  try {
    const store = wrongModule.useWrongQuestionsStore()
    const source = bank.slice(10, 13)
    source.forEach(question => store.retain('cdga', 'CDGA', question))
    const sourceKey = 'question-bank:cdga:v1:user:601'
    storage.set(sourceKey, 'unchanged-source-progress')
    const questions = source.map((question, index) => ({ ...question, id: index + 1, sourceBankId: 'cdga', sourceBankName: 'CDGA', sourceQuestionId: question.id }))
    const props = { transient: true, questionBank: { id: 'wrong-book', name: 'Review', questions } }
    const setup = () => scope.run(() => component.setup(props, { expose() {} }))
    const state = setup()
    assert.equal(state.reviewQuestions.value.length, 0)
    state.reviewWrong()
    assert.equal(state.reviewIds.value, null)
    state.answer(questions[0].answer)
    assert.equal(state.reviewQuestions.value.length, 0)
    state.move(1)
    const wrong = questions[1].answer === 'A' ? 'B' : 'A'
    state.answer(wrong)
    assert.deepEqual(state.reviewQuestions.value.map(q => q.id), [2])
    assert.equal(state.explanationLines.value.map(line => line.label + line.text).join('\n'), questions[1].explanation)
    state.reviewWrong()
    assert.deepEqual(state.visibleQuestions.value.map(q => q.id), [2])
    assert.equal(state.progress.value.answers[1], questions[0].answer)
    assert.equal(state.progress.value.answers[3], undefined)
    state.answer(wrong)
    assert.equal(state.completed.value, true)
    assert.deepEqual(state.reviewQuestions.value.map(q => q.id), [2])
    state.reviewWrong()
    globalThis.localStorage.setItem = () => { throw new Error('quota exceeded') }
    state.answer(questions[1].answer)
    assert.equal(state.selected.value, undefined)
    assert.match(state.storageError.value, /保存失败/)
    globalThis.localStorage.setItem = (key, value) => storage.set(key, value)
    state.answer(questions[1].answer)
    assert.equal(state.completed.value, true)
    assert.equal(state.explanationLines.value.map(line => line.label + line.text).join('\n'), questions[1].explanation)
    assert.equal(state.reviewQuestions.value.length, 0)
    assert.deepEqual(state.progress.value.resolvedIds, [])
    assert.equal(state.retained.value, true)
    assert.equal(store.items.length, 3)
    const record = store.items.find(item => item.question.id === source[1].id)
    assert.deepEqual([record.correctCount, record.wrongCount], [1, 2])
    assert.equal(state.currentWrongCount.value, 2)
    assert.equal(storage.get(sourceKey), 'unchanged-source-progress')
    assert.equal(storage.has('question-bank:wrong-book:v1:user:601'), true)
    state.reviewIds.value = null
    state.goTo(3)
    state.answer(questions[2].answer === 'A' ? 'B' : 'A')
    assert.deepEqual(state.reviewQuestions.value.map(q => q.id), [3])
    assert.equal(setup().reviewQuestions.value.length, 1)
    state.restart()
    assert.equal(state.answeredCount.value, 0)
    assert.equal(state.reviewQuestions.value.length, 0)
    assert.equal(state.visibleQuestions.value.length, 3)
    assert.equal(store.items.length, 3)
    storage.delete(sourceKey)
    const normal = scope.run(() => component.setup({}, { expose() {} }))
    normal.goTo(source[1].id)
    assert.equal(normal.currentWrongCount.value, 2)
    normal.answer(wrong)
    assert.equal(normal.currentWrongCount.value, 3)
    normal.answer(wrong)
    assert.equal(normal.currentWrongCount.value, 3)
    state.goTo(2)
    assert.equal(state.currentWrongCount.value, 3)
    state.answer(wrong)
    assert.equal(state.currentWrongCount.value, 4)
    assert.equal(normal.currentWrongCount.value, 4)
    normal.reviewWrong()
    normal.goTo(source[1].id)
    normal.answer(source[1].answer)
    assert.equal(normal.currentWrongCount.value, 4)
    const reopened = setup()
    reopened.goTo(2)
    assert.equal(reopened.currentWrongCount.value, 4)
    assert.equal(store.items.find(item => item.question.id === source[1].id).wrongCount, 4)
  } finally {
    scope.stop()
    pinia.disposePinia(instance)
    globalThis.localStorage = previousStorage
  }
})

test('retry mode resumes the original unfinished practice across multiple rounds and early exits', () => {
  const { descriptor } = parse(read('../src/views/QuestionBankView.vue'))
  const component = evaluate(compileScript(descriptor, { id: 'resume-practice-test' }).content, {
    vue, '@/components/ConfirmDialog.vue': {}, '@/stores/auth': { useAuthStore: () => ({ user: null }) },
    '@/data/cdga-questions.json': bank, '@/utils/questionBank': utils,
    '@/stores/wrongQuestions': { useWrongQuestionsStore: () => ({ items: [], record() {} }) },
  }).default
  const scope = vue.effectScope()
  try {
    const questions = bank.slice(0, 5)
    const state = scope.run(() => component.setup({ transient: true, questionBank: { id: 'wrong-book', name: 'Review', questions } }, { expose() {} }))
    const wrong = q => q.answer === 'A' ? 'B' : 'A'
    state.answer(questions[0].answer)
    state.move(1)
    state.answer(wrong(questions[1]))
    state.reviewWrong()
    assert.equal(state.resumeQuestionId.value, 3)
    assert.deepEqual(state.visibleQuestions.value.map(q => q.id), [2])
    state.answer(wrong(questions[1]))
    state.reviewWrong()
    assert.equal(state.resumeQuestionId.value, 3)
    state.answer(questions[1].answer)
    assert.equal(state.remainingCount.value, 3)
    state.resumePractice()
    assert.equal(state.current.value.id, 3)
    assert.equal(state.visibleQuestions.value.length, 5)
    assert.deepEqual(state.progress.value.answers, { 1: questions[0].answer, 2: questions[1].answer })
    state.answer(wrong(questions[2]))
    state.move(1)
    state.reviewWrong()
    assert.equal(state.resumeQuestionId.value, 4)
    state.resumePractice()
    assert.equal(state.current.value.id, 4)
    assert.equal(state.progress.value.answers[3], undefined)
    assert.equal(state.resumeQuestionId.value, null)
    state.answer(questions[3].answer)
    state.move(1)
    state.answer(wrong(questions[4]))
    state.reviewWrong()
    assert.equal(state.resumeQuestionId.value, 3)
    state.answer(questions[4].answer)
    state.resumePractice()
    assert.equal(state.current.value.id, 3)
    state.answer(wrong(questions[2]))
    state.reviewWrong()
    assert.equal(state.resumeQuestionId.value, 3)
    state.answer(questions[2].answer)
    assert.equal(state.remainingCount.value, 0)
    state.resumePractice()
    assert.equal(state.current.value.id, 3)
    assert.equal(state.completed.value, true)
    state.restart()
    assert.equal(state.resumeQuestionId.value, null)
    assert.equal(state.current.value.id, 1)
  } finally { scope.stop() }
})

test('wrong book retains mistakes across corrections, resets, migration and accounts; manual removal stays removed', async () => {
  const previousStorage = globalThis.localStorage
  const storage = new Map()
  globalThis.localStorage = { getItem: key => storage.get(key) ?? null, setItem: (key, value) => storage.set(key, value) }
  const instance = pinia.createPinia()
  pinia.setActivePinia(instance)
  const auth = vue.reactive({ user: { id: 201 } })
  const { useWrongQuestionsStore } = evaluate(read('../src/stores/wrongQuestions.ts'), {
    vue, pinia, '@/stores/auth': { useAuthStore: () => auth }, '@/utils/questionBank': utils,
  })
  try {
    const store = useWrongQuestionsStore()
    storage.set('question-bank:cdga:v1:user:201', JSON.stringify({ version: 1, questionId: 1, answers: { 1: 'A' } }))
    const banks = [{ id: 'cdga', name: 'CDGA', questions: bank }]
    store.migrate(banks)
    assert.equal(store.items.length, 1)
    store.record('cdga', 'CDGA', bank[0], 'B')
    assert.equal(store.items.length, 1)
    store.record('cdga', 'CDGA', bank[0], 'D')
    assert.equal(store.items.length, 1)
    store.record('cdga-2', 'Second bank', bank[0], 'A')
    assert.equal(store.items.length, 2)
    store.migrate([])
    assert.equal(store.items.length, 2)
    const originalKey = store.items.find(item => item.bankId === 'cdga').key
    assert.equal(store.remove([originalKey]), true)
    store.migrate(banks)
    assert.equal(store.items.length, 1)
    auth.user = { id: 202 }
    assert.equal(store.items.length, 0)
    auth.user = { id: 201 }
    assert.equal(store.items.length, 1)
    store.migrate(banks)
    assert.equal(store.items.length, 1)
    store.record('cdga', 'CDGA', bank[0], 'C')
    assert.equal(store.items.length, 2)
    const saved = storage.get('wrong-question-bank:v1:user:201')
    globalThis.localStorage.setItem = () => { throw new Error('quota exceeded') }
    assert.equal(store.remove([originalKey]), false)
    assert.equal(store.items.length, 2)
    assert.equal(storage.get('wrong-question-bank:v1:user:201'), saved)
  } finally {
    pinia.disposePinia(instance)
    globalThis.localStorage = previousStorage
  }
})
