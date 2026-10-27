import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { compileFunction } from 'node:vm'
import { compileScript, parse } from '@vue/compiler-sfc'
import * as vue from 'vue'
import * as pinia from 'pinia'
import ts from 'typescript'

function evaluate(source, dependencies = {}) {
  const { outputText } = ts.transpileModule(source, {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
  })
  const module = { exports: {} }
  compileFunction(outputText, ['require', 'module', 'exports'])(specifier => {
    assert.ok(Object.hasOwn(dependencies, specifier), `Unexpected import: ${specifier}`)
    return dependencies[specifier]
  }, module, module.exports)
  return module.exports
}
const source = path => readFileSync(new URL(path, import.meta.url), 'utf8')
const { searchTasks, searchExcerpt } = evaluate(source('../src/utils/taskSearch.ts'))
const log = (id, content, extra = {}) => ({ id, content, parent_id: null, children: [], attachments: [],
  is_completed: false, created_at: '2026-09-16', ...extra })
const task = (id, extra = {}) => ({ id, text: '设备改造', task_no: `T${id}`, status: 'active',
  completed: false, hidden: false, progress_logs: [], assignees: [], org_id: null, work_type_id: null,
  ...extra })

test('searches child logs and filenames across statuses, excludes deleted tasks', () => {
  const attachment = { id: 90, file_name: '验收记录.PDF', file_type: 'pdf' }
  const tasks = [task(1, { progress_logs: [log(10, '主日志', { children: [
    log(11, '验收反馈', { parent_id: 10, attachments: [attachment] }),
  ] })] }), task(2, { completed: true, text: '验收完毕' }),
  task(3, { status: 'pending', text: '验收准备' }), task(4, { hidden: true, text: '验收删除' })]
  const hits = searchTasks(tasks, ' 验收 ')
  assert.deepEqual(hits.map(hit => hit.key), ['log-11', 'attachment-90', 'task-2', 'task-3'])
  assert.deepEqual(hits[0].ancestorIds, [10])
  assert.equal(hits[0].path, '进度日志 1 → 子日志 1')
  assert.deepEqual(searchTasks(tasks, '验收', true).map(hit => hit.key), ['attachment-90'])
  assert.equal(searchTasks(tasks, 'pdf')[0].attachment.id, 90)
  assert.deepEqual(searchTasks(tasks, '   '), [])
})

test('preserves metadata search and literal text snippets without HTML generation', () => {
  assert.equal(searchTasks([task(1, { creator: { username: 'Alice' } })], 'alice').length, 1)
  const excerpt = searchExcerpt('前'.repeat(100) + '<img onerror=alert(1)>' + '后'.repeat(100), '<img')
  assert.ok(excerpt.before.startsWith('…'))
  assert.equal(excerpt.match, '<img')
  assert.ok(excerpt.after.endsWith('…'))
})

test('locates completed child logs across task pages and expands collapsed content', async () => {
  pinia.setActivePinia(pinia.createPinia())
  const { useTodoStore } = evaluate(source('../src/stores/todo.ts'), { vue, pinia, '@/api/todo': {} })
  const store = useTodoStore()
  const targetTask = task(99, { week_day: 3, progress_logs: [log(10, '主日志', {
    is_completed: true, children: [log(11, '验收', { parent_id: 10, is_completed: true })],
  })] })
  store.tasks = [...Array.from({ length: 20 }, (_, i) => task(i + 1, { week_day: 3 })), targetTask]
  store.advancedFilters.creatorId = 888
  const visited = []
  const oldWindow = globalThis.window
  const oldDocument = globalThis.document
  globalThis.window = { localStorage: { getItem: key => key.includes('minimized') ? '[99]' : '[10]' } }
  globalThis.document = { getElementById: id => {
    visited.push(id)
    return { scrollIntoView() {}, focus() {}, animate() {} }
  } }
  try {
    const { descriptor } = parse(source('../src/components/TaskList.vue'))
    const component = evaluate(compileScript(descriptor, { id: 'search-test' }).content, {
      vue: { ...vue, onMounted() {}, onUnmounted() {} },
      '@/api/session': { getAccessToken() {} }, '@/stores/todo': { useTodoStore },
      '@/stores/personalPlan': { usePersonalPlanStore: () => ({}) },
      '@/stores/permission': { usePermissionStore: () => ({ hasPermission: () => true }) },
      '@/api/todo': {}, '@/components/WpsOpenButton.vue': {}, '@/components/AttachmentPreview.vue': {}, '@/components/ConfirmDialog.vue': {},
      '@/composables/useToast': { showToast: message => assert.fail(message) },
    }).default
    let exposed
    const scope = vue.effectScope()
    const state = scope.run(() => component.setup({}, { expose: value => { exposed = value } }))
    await exposed.revealSearchResult(searchTasks(store.tasks, '验收')[0])
    assert.equal(store.currentFilter, 'active')
    assert.equal(store.currentWeek, 3)
    assert.equal(store.currentPage, 2)
    assert.ok(store.paginatedTasks.some(item => item.id === 99))
    assert.equal(store.advancedFilters.creatorId, null)
    assert.equal(state.isTaskMinimized(99), false)
    assert.equal(state.areChildProgressLogsHidden(10), false)
    assert.ok(state.expandedCompletedProgressTaskIds.value.includes(99))
    assert.deepEqual(visited, ['search-log-11'])
    store.tasks = [task(99, { completed: true, progress_logs: targetTask.progress_logs })]
    await exposed.revealSearchResult(searchTasks(store.tasks, '验收')[0])
    assert.equal(store.currentFilter, 'completed')
    scope.stop()
  } finally {
    globalThis.window = oldWindow
    globalThis.document = oldDocument
  }
})
