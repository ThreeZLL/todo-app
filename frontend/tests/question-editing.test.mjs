import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { compileFunction } from 'node:vm'
import test from 'node:test'
import * as vue from 'vue'
import * as pinia from 'pinia'
import ts from 'typescript'
import { compileScript, parse } from '@vue/compiler-sfc'

const read = path => readFileSync(new URL(path, import.meta.url), 'utf8')
function evaluate(source, dependencies = {}) {
  const module = { exports: {} }
  const compiled = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText
  compileFunction(compiled, ['require', 'module', 'exports'])(name => {
    if (name === '@/utils/questionStorage') return evaluate(read('../src/utils/questionStorage.ts'))
    assert.ok(Object.hasOwn(dependencies, name), name)
    return dependencies[name]
  }, module, module.exports)
  return module.exports
}
const utils = evaluate(read('../src/utils/questionBank.ts'))
const editing = evaluate(read('../src/utils/questionEditing.ts'), { '@/utils/questionBank': utils })
const questions = JSON.parse(read('../src/data/cdga-questions.json'))
const source = '1、追加题\nA.甲\nB.乙\nC.丙\nD.丁\n正确答案：B\n答案解析：原因：测试'

test('import prompt saves per account, reloads, cancels drafts and preserves drafts on failed saves', () => {
  const previousStorage = globalThis.localStorage
  const storage = new Map()
  const write = (key, value) => storage.set(key, value)
  globalThis.localStorage = { getItem: key => storage.get(key) ?? null, setItem: write }
  const auth = vue.reactive({ user: { id: 1 } })
  const { descriptor } = parse(read('../src/components/QuestionImportPrompt.vue'))
  const component = evaluate(compileScript(descriptor, { id: 'prompt-edit-test' }).content, {
    vue, '@/stores/auth': { useAuthStore: () => auth },
  }).default
  const scope = vue.effectScope()
  try {
    const state = scope.run(() => component.setup({}, { expose() {} }))
    const original = state.draft.value
    state.draft.value = '我的提示词'
    state.savePrompt()
    assert.equal(state.savedPrompt.value, '我的提示词')
    state.draft.value = '未保存'
    state.cancelEdit()
    assert.equal(state.draft.value, '我的提示词')
    auth.user = { id: 2 }
    assert.equal(state.draft.value, original)
    auth.user = { id: 1 }
    assert.equal(state.draft.value, '我的提示词')
    state.draft.value = ' '
    state.savePrompt()
    assert.match(state.message.value, /不能为空/)
    state.draft.value = '新内容'
    globalThis.localStorage.setItem = () => { throw new Error('quota') }
    state.savePrompt()
    assert.equal(state.savedPrompt.value, '我的提示词')
    assert.equal(state.draft.value, '新内容')
    assert.match(state.message.value, /保存失败/)
    globalThis.localStorage.setItem = write
    const key = 'question-import-prompt:v1:user:1'
    storage.set(key, JSON.stringify({ version: 1, text: '另一页面' }))
    state.savePrompt()
    assert.match(state.message.value, /另一页面/)
    auth.user = { id: 2 }
    storage.set(key, 'invalid')
    auth.user = { id: 1 }
    assert.equal(state.loadFailed.value, true)
    state.savePrompt()
    assert.equal(storage.get(key), 'invalid')
  } finally {
    scope.stop()
    globalThis.localStorage = previousStorage
  }
})

test('editor validation rejects incomplete options, invalid answers and repeated ids; preserves diagrams', () => {
  for (const change of [{ title: ' ' }, { answer: 'AB' }, { id: 0 }, { options: [] }, { options: questions[0].options.map((o, i) => i ? o : { ...o, text: '' }) }]) {
    assert.throws(() => editing.validateQuestions([{ ...questions[0], ...change }]))
  }
  assert.throws(() => editing.validateQuestions([questions[0], questions[0]]), /重复/)
  const q = { ...questions[0], diagram: 'student-course' }
  assert.deepEqual(editing.validateQuestions([q]), [q])
  const result = editing.appendQuestions(questions, source, 51)
  assert.equal(result.length, 51)
  assert.equal(result[50].id, 51)
  assert.deepEqual(result.slice(0, 50), questions)
  assert.throws(() => editing.appendQuestions(questions, `${source}\n${source}`, 51), /重复/)
  assert.throws(() => editing.appendQuestions(questions, source.replace('D.丁\n', ''), 51))
})

test('edits persist with one undo, immutable source, monotonic ids, isolated accounts and atomic failures', () => {
  const previousStorage = globalThis.localStorage
  const storage = new Map()
  const write = (key, value) => storage.set(key, value)
  globalThis.localStorage = { getItem: key => storage.get(key) ?? null, setItem: write }
  const instance = pinia.createPinia()
  pinia.setActivePinia(instance)
  const auth = vue.reactive({ user: { id: 999 } })
  const module = evaluate(read('../src/stores/questionEdits.ts'), {
    vue, pinia, '@/stores/auth': { useAuthStore: () => auth }, '@/utils/questionEditing': editing,
  })
  const scope = vue.effectScope()
  try {
    const store = scope.run(() => module.useQuestionEditsStore())
    const bank = { id: 'cdga', name: 'Test', questions }
    const edited = questions.map(q => ({ ...q, title: q.id === 1 ? '修改的题干' : q.title }))
    store.save(bank, edited)
    assert.equal(store.revisions.cdga.questions[0].title, '修改的题干')
    assert.equal(store.revisions.cdga.previous[0].title, questions[0].title)
    assert.notEqual(questions[0].title, '修改的题干')
    auth.user = { id: 1000 }
    assert.deepEqual(store.revisions, {})
    auth.user = { id: 999 }
    store.undo('cdga')
    assert.deepEqual(store.revisions.cdga.questions, questions)
    assert.equal(store.revisions.cdga.previous, null)
    store.save(bank, editing.appendQuestions(questions, source, store.nextId(bank)))
    assert.equal(store.revisions.cdga.questions.at(-1).id, 51)
    store.undo('cdga')
    assert.equal(store.nextId(bank), 52)
    store.save(bank, editing.appendQuestions(questions, source, store.nextId(bank)))
    assert.equal(store.revisions.cdga.questions.at(-1).id, 52)
    const key = 'question-bank-edits:v1:user:999'
    const raw = storage.get(key)
    globalThis.localStorage.setItem = () => { throw new Error('quota') }
    assert.throws(() => store.undo('cdga'), /quota/)
    assert.equal(store.revisions.cdga.questions.length, 51)
    assert.equal(storage.get(key), raw)
    globalThis.localStorage.setItem = write
    storage.set(key, raw + ' ')
    assert.throws(() => store.save(bank, edited), /另一页面/)
    assert.equal(storage.get(key), raw + ' ')
    auth.user = { id: 1000 }
    storage.set(key, 'broken')
    auth.user = { id: 999 }
    assert.match(store.error, /读取失败/)
    assert.throws(() => store.save(bank, edited))
    assert.equal(storage.get(key), 'broken')
  } finally {
    scope.stop()
    pinia.disposePinia(instance)
    globalThis.localStorage = previousStorage
  }
})
