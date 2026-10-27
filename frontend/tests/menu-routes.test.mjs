import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { compileFunction } from 'node:vm'
import ts from 'typescript'
import { parse } from '@vue/compiler-sfc'

function load(relativePath, dependencies = {}) {
  const filename = new URL(relativePath, import.meta.url)
  const { outputText } = ts.transpileModule(readFileSync(filename, 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
  })
  const module = { exports: {} }
  compileFunction(outputText, ['require', 'module', 'exports'], { filename: filename.pathname })(
    name => {
      assert.ok(Object.hasOwn(dependencies, name), `Unexpected import: ${name}`)
      return dependencies[name]
    }, module, module.exports,
  )
  return module.exports
}

const pages = load('../src/router/pageRoutes.ts')
const workspaceTabs = load('../src/utils/workspaceTabs.ts', { '@/router/pageRoutes': pages })
const auth = { authenticated: true, async initializeAuth() {}, get isAuthenticated() { return this.authenticated } }
const allowed = new Set(['memo:view'])
const permissions = {
  hasPermission: code => allowed.has(code),
  hasAnyPermission: codes => codes.some(code => allowed.has(code)),
}
let routes
let guard
load('../src/router/index.ts', {
  'vue-router': {
    createWebHistory: () => ({}),
    createRouter: config => {
      routes = config.routes
      return { beforeEach(callback) { guard = callback } }
    },
  },
  '@/stores/auth': { useAuthStore: () => auth },
  '@/stores/permission': { usePermissionStore: () => permissions },
  './pageRoutes': pages,
})

test('every sidebar destination has a distinct reloadable route', () => {
  assert.equal(new Set(routes.map(route => route.path)).size, routes.length)
  for (const page of pages.pageRoutes) {
    const route = routes.find(candidate => candidate.name === page.name)
    assert.equal(route?.path, page.path)
    assert.equal(route?.meta.requiresAuth, true)
    assert.equal(pages.pageForRouteName(page.name), page.page)
  }
  assert.equal(routes.find(route => route.name === 'home').path, '/')
  assert.equal(routes.find(route => route.name === 'memo').path, '/memo')
  assert.equal(routes.find(route => route.name === 'personal-plan').path, '/personal-plan')
})

test('direct links keep authentication and page permissions', async () => {
  const memo = routes.find(route => route.name === 'memo')
  const home = routes.find(route => route.name === 'home')
  const dictionary = routes.find(route => route.name === 'data-dictionary')
  auth.authenticated = false
  assert.deepEqual(await guard(memo), { name: 'login' })
  auth.authenticated = true
  assert.equal(await guard(memo), true)
  assert.deepEqual(await guard(home), { name: 'memo' })
  assert.deepEqual(await guard(dictionary), { name: 'memo' })
  allowed.clear()
  assert.deepEqual(await guard(memo), { name: 'forbidden' })
  allowed.add('work_type:manage')
  assert.equal(await guard(dictionary), true)
  allowed.clear()
  allowed.add('memo:view')
})

test('sidebar clicks activate internal tabs instead of creating browser tabs', () => {
  const source = readFileSync(new URL('../src/components/TodoApp.vue', import.meta.url), 'utf8')
  const { descriptor } = parse(source)
  const menuLinks = [...descriptor.template.content.matchAll(/<a\b[^>]*\bclass="menu-child"[^>]*>/gs)]
  assert.equal(menuLinks.length, pages.pageRoutes.length)
  const linkedPages = new Set()
  for (const link of menuLinks) {
    assert.doesNotMatch(link[0], /target="_blank"/)
    assert.match(link[0], /:href="pageHref\('/)
    assert.match(link[0], /@click="openMenuPage\(\$event, '/)
    const page = link[0].match(/pageHref\('([^']+)'\)/)?.[1]
    assert.ok(page)
    linkedPages.add(page)
  }
  assert.deepEqual(linkedPages, new Set(pages.pageRoutes.map(page => page.page)))
  assert.match(descriptor.template.content, /<WorkspaceTabs\b/)
})

test('reopening a menu reuses its tab, and closing chooses a nearby tab', () => {
  const allowed = page => ['todo', 'memo', 'personal-plan'].includes(page)
  const restored = workspaceTabs.restoreWorkspaceTabs(
    JSON.stringify(['memo', 'memo', 'user-management', 'personal-plan']), 'memo', allowed)
  assert.deepEqual(restored, ['todo', 'memo', 'personal-plan'])
  assert.deepEqual(workspaceTabs.addWorkspaceTab(restored, 'memo'), restored)
  assert.deepEqual(workspaceTabs.addWorkspaceTab(restored, 'weekly'), ['todo', 'memo', 'personal-plan', 'weekly'])
  assert.equal(workspaceTabs.nextTabAfterClose(restored, 'memo'), 'todo')
  assert.equal(workspaceTabs.nextTabAfterClose(restored, 'todo'), 'memo')
  assert.deepEqual(workspaceTabs.restoreWorkspaceTabs('{bad', 'memo', allowed), ['todo', 'memo'])
})
