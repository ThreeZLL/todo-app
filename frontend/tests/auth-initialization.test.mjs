import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { compileFunction } from 'node:vm'
import * as pinia from 'pinia'
import * as vue from 'vue'
import ts from 'typescript'

// Execute the real stores with API responses supplied by each test. This keeps
// the startup checks dependency-free apart from the existing frontend tooling.
function loadTypeScript(relativePath, dependencies) {
  const filename = new URL(relativePath, import.meta.url)
  const { outputText } = ts.transpileModule(readFileSync(filename, 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
  })
  const module = { exports: {} }
  compileFunction(outputText, ['require', 'module', 'exports'], { filename: filename.pathname })(
    (specifier) => {
      assert.ok(Object.hasOwn(dependencies, specifier), `Unexpected dependency: ${specifier}`)
      return dependencies[specifier]
    },
    module,
    module.exports,
  )
  return module.exports
}

function createAuthHarness(api) {
  const dependencies = { vue, pinia }
  const permissions = loadTypeScript('../src/stores/permission.ts', dependencies)
  const session = loadTypeScript('../src/api/session.ts', {})
  const { useAuthStore } = loadTypeScript('../src/stores/auth.ts', {
    ...dependencies,
    '@/api/auth': api,
    '@/api/session': session,
    '@/stores/permission': permissions,
  })
  const instance = pinia.createPinia()
  return {
    auth: useAuthStore(instance),
    permissions: permissions.usePermissionStore(instance),
    session,
  }
}

const user = {
  id: 1,
  username: 'startup-test',
  is_active: true,
  is_admin: false,
  real_name: null,
  phone: null,
  org_id: null,
  org_name: null,
  role_names: [],
  permissions: ['todo:view'],
  created_at: '2026-01-01T00:00:00',
}

test('concurrent startup restores the session once without a redundant current-user request', async () => {
  let resolveRefresh
  const refreshResponse = new Promise((resolve) => { resolveRefresh = resolve })
  let refreshCalls = 0
  let currentUserCalls = 0
  const { auth, permissions, session } = createAuthHarness({
    refreshToken() {
      refreshCalls += 1
      return refreshResponse
    },
    async getCurrentUser() {
      currentUserCalls += 1
      return user
    },
  })

  const first = auth.initializeAuth()
  const second = auth.initializeAuth()
  assert.equal(refreshCalls, 1)
  assert.equal(auth.initialized, false)
  assert.equal(auth.isAuthenticated, false)

  resolveRefresh({ access_token: 'test-token', user, permissions: ['todo:view', 'memo:view'] })
  await Promise.all([first, second])
  await auth.initializeAuth()

  assert.equal(refreshCalls, 1)
  assert.equal(currentUserCalls, 0)
  assert.equal(auth.initialized, true)
  assert.equal(auth.isAuthenticated, true)
  assert.equal(session.getAccessToken(), 'test-token')
  assert.equal(auth.user.username, user.username)
  assert.deepEqual(permissions.permissions, ['todo:view', 'memo:view'])
})

test('failed startup completes unauthenticated and clears stale permissions', async () => {
  let currentUserCalls = 0
  const { auth, permissions, session } = createAuthHarness({
    async refreshToken() { throw new Error('No refresh session') },
    async getCurrentUser() {
      currentUserCalls += 1
      return user
    },
  })
  permissions.setPermissions(['*'])
  session.setAccessToken('stale-test-token')

  await auth.initializeAuth()

  assert.equal(auth.initialized, true)
  assert.equal(auth.isAuthenticated, false)
  assert.equal(auth.user, null)
  assert.equal(session.getAccessToken(), null)
  assert.deepEqual(permissions.permissions, [])
  assert.equal(currentUserCalls, 0)
})

test('an existing token without user information still recovers user and permissions', async () => {
  let refreshCalls = 0
  let currentUserCalls = 0
  const { auth, permissions, session } = createAuthHarness({
    async refreshToken() {
      refreshCalls += 1
      throw new Error('Unexpected refresh')
    },
    async getCurrentUser() {
      currentUserCalls += 1
      return { ...user, is_admin: true }
    },
  })
  auth.accessToken = 'existing-test-token'
  session.setAccessToken('existing-test-token')

  await auth.initializeAuth()

  assert.equal(refreshCalls, 0)
  assert.equal(currentUserCalls, 1)
  assert.equal(auth.initialized, true)
  assert.equal(auth.isAuthenticated, true)
  assert.equal(permissions.isAdmin, true)
  assert.deepEqual(permissions.permissions, ['todo:view', '*'])
})
