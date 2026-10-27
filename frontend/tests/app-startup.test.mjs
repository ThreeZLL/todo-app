import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { compileFunction } from 'node:vm'
import { compileScript, parse } from '@vue/compiler-sfc'
import * as vue from 'vue'
import ts from 'typescript'

const appSource = readFileSync(new URL('../src/App.vue', import.meta.url), 'utf8')
const htmlSource = readFileSync(new URL('../index.html', import.meta.url), 'utf8')
const { descriptor } = parse(appSource, { filename: 'App.vue' })
const compiledApp = ts.transpileModule(
  compileScript(descriptor, { id: 'startup-test', inlineTemplate: true }).content,
  { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } },
).outputText

function createWindow() {
  const timers = new Map()
  const listeners = new Map()
  let reloads = 0
  let timerId = 0
  return {
    timers,
    listeners,
    get reloads() { return reloads },
    location: { reload() { reloads += 1 } },
    setTimeout(callback, milliseconds) {
      timers.set(++timerId, { callback, milliseconds })
      return timerId
    },
    clearTimeout(id) { timers.delete(id) },
    addEventListener(event, callback) { listeners.set(event, callback) },
    runTimer(milliseconds) {
      const entry = [...timers].find(([, timer]) => timer.milliseconds === milliseconds)
      assert.ok(entry, `Expected a ${milliseconds} ms timer`)
      timers.delete(entry[0])
      entry[1].callback()
    },
  }
}

function node(type, text = '') {
  return { type, text, props: {}, children: [], parent: null }
}

const renderer = vue.createRenderer({
  createElement: (type) => node(type),
  createText: (text) => node('#text', text),
  createComment: () => node('#comment'),
  setText: (element, text) => { element.text = text },
  setElementText(element, text) {
    element.text = text
    element.children = []
  },
  patchProp: (element, key, _previous, value) => { element.props[key] = value },
  insert(element, parent, anchor = null) {
    if (element.parent) {
      element.parent.children.splice(element.parent.children.indexOf(element), 1)
    }
    const position = anchor ? parent.children.indexOf(anchor) : -1
    parent.children.splice(position < 0 ? parent.children.length : position, 0, element)
    element.parent = parent
  },
  remove(element) {
    element.parent.children.splice(element.parent.children.indexOf(element), 1)
    element.parent = null
  },
  parentNode: (element) => element.parent,
  nextSibling(element) {
    return element.parent?.children[element.parent.children.indexOf(element) + 1] ?? null
  },
})

function find(element, predicate) {
  if (predicate(element)) return element
  for (const child of element.children) {
    const found = find(child, predicate)
    if (found) return found
  }
  return null
}

function renderedText(element) {
  return element.text + element.children.map(renderedText).join('')
}

async function flushRender() {
  await Promise.resolve()
  await vue.nextTick()
  await vue.nextTick()
}

function mountApp() {
  const window = createWindow()
  const errors = []
  let resolveReady
  let rejectReady
  let routeErrorHandler
  let removedHandlers = 0
  const ready = new Promise((resolve, reject) => {
    resolveReady = resolve
    rejectReady = reject
  })
  const router = {
    isReady: () => ready,
    onError(handler) {
      routeErrorHandler = handler
      return () => { removedHandlers += 1 }
    },
  }
  const dependencies = { vue, 'vue-router': { useRouter: () => router } }
  const module = { exports: {} }
  compileFunction(compiledApp, ['require', 'module', 'exports', 'window', 'console'])(
    (specifier) => {
      assert.ok(Object.hasOwn(dependencies, specifier), `Unexpected dependency: ${specifier}`)
      return dependencies[specifier]
    },
    module,
    module.exports,
    window,
    { error: (...values) => errors.push(values) },
  )
  const root = node('root')
  const app = renderer.createApp(module.exports.default)
  app.component('RouterView', { render: () => vue.h('section', { id: 'protected-route' }, 'Protected route') })
  app.mount(root)
  return {
    app, root, window, errors, resolveReady, rejectReady,
    routeError: (error) => routeErrorHandler(error),
    get removedHandlers() { return removedHandlers },
  }
}

test('pending navigation remains visible, gains a slow hint, and reveals the route only when ready', async () => {
  const harness = mountApp()
  assert.match(renderedText(harness.root), /正在打开待办事项管理系统/)
  assert.ok(find(harness.root, (element) => element.props.role === 'status'))
  assert.equal(find(harness.root, (element) => element.props.id === 'protected-route'), null)
  assert.equal(find(harness.root, (element) => element.type === 'main').props['aria-busy'], true)

  harness.window.runTimer(8000)
  await flushRender()
  assert.match(renderedText(harness.root), /连接耗时较长/)
  assert.equal(find(harness.root, (element) => element.props.id === 'protected-route'), null)

  harness.resolveReady()
  await flushRender()
  assert.ok(find(harness.root, (element) => element.props.id === 'protected-route'))
  assert.doesNotMatch(renderedText(harness.root), /正在打开|连接耗时较长/)
  assert.equal(harness.window.timers.size, 0)
  harness.app.unmount()
  assert.equal(harness.removedHandlers, 1)
})

test('failed page imports expose a retry action instead of protected content or a blank page', async () => {
  const harness = mountApp()
  const failure = new Error('Failed to fetch dynamically imported module')
  harness.routeError(failure)
  harness.rejectReady(failure)
  await flushRender()

  assert.match(renderedText(harness.root), /页面加载失败/)
  assert.ok(find(harness.root, (element) => element.props.role === 'alert'))
  assert.equal(find(harness.root, (element) => element.type === 'main').props['aria-busy'], false)
  assert.equal(find(harness.root, (element) => element.props.id === 'protected-route'), null)
  assert.equal(harness.window.timers.size, 0)
  assert.ok(harness.errors.length > 0)
  const retry = find(harness.root, (element) => element.type === 'button')
  assert.equal(renderedText(retry), '重新加载')
  retry.props.onClick()
  assert.equal(harness.window.reloads, 1)
  harness.app.unmount()
  assert.equal(harness.removedHandlers, 1)
})

function runInitialFallback() {
  const script = htmlSource.match(/<script>([\s\S]*?)<\/script>/)?.[1]
  assert.ok(script, 'The fallback must run before the module entry point')
  assert.ok(htmlSource.indexOf('<script>') < htmlSource.indexOf('<script type="module"'))
  assert.match(htmlSource, /id="app-startup"[^>]*aria-busy="true"/)
  assert.match(htmlSource, /<button type="button" hidden>重新加载<\/button>/)
  const window = createWindow()
  const buttonListeners = new Map()
  const heading = { textContent: '正在打开待办事项管理系统' }
  const message = { textContent: '正在加载页面，请稍候。' }
  const status = { role: 'status', setAttribute(name, value) { this[name] = value } }
  const button = { hidden: true, addEventListener: (name, handler) => buttonListeners.set(name, handler) }
  const elements = { button, '[role]': status, h1: heading, p: message }
  const startup = {
    isConnected: true,
    'aria-busy': 'true',
    setAttribute(name, value) { this[name] = value },
    querySelector: (selector) => elements[selector],
  }
  class ErrorEvent {}
  class HTMLScriptElement {}
  compileFunction(script, ['document', 'window', 'ErrorEvent', 'HTMLScriptElement'])(
    { getElementById: (id) => id === 'app-startup' ? startup : null },
    window,
    ErrorEvent,
    HTMLScriptElement,
  )
  return { window, startup, heading, message, status, button, buttonListeners, ErrorEvent, HTMLScriptElement }
}

test('an entry script failure changes the initial HTML fallback to an actionable error', () => {
  const fallback = runInitialFallback()
  fallback.window.listeners.get('error')({ target: new fallback.HTMLScriptElement() })
  assert.equal(fallback.startup['aria-busy'], 'false')
  assert.equal(fallback.status.role, 'alert')
  assert.equal(fallback.heading.textContent, '页面未能完成加载')
  assert.match(fallback.message.textContent, /页面加载失败/)
  assert.equal(fallback.button.hidden, false)
  fallback.buttonListeners.get('click')()
  assert.equal(fallback.window.reloads, 1)
})

test('the initial fallback offers recovery if the entry module never finishes', () => {
  const fallback = runInitialFallback()
  fallback.window.runTimer(20000)
  assert.equal(fallback.status.role, 'alert')
  assert.match(fallback.message.textContent, /加载耗时较长/)
  assert.equal(fallback.button.hidden, false)
})

test('after Vue replaces the fallback, late errors and timers leave the mounted app alone', () => {
  const fallback = runInitialFallback()
  fallback.startup.isConnected = false
  // Detached fallback references remain in the handler; they must not be edited
  // or used to replace content belonging to the now-mounted application.
  Object.freeze(fallback.heading)
  Object.freeze(fallback.message)
  Object.freeze(fallback.status)
  Object.freeze(fallback.button)
  Object.freeze(fallback.startup)
  fallback.window.listeners.get('error')(new fallback.ErrorEvent())
  fallback.window.runTimer(20000)
  assert.equal(fallback.heading.textContent, '正在打开待办事项管理系统')
  assert.equal(fallback.button.hidden, true)
  assert.equal(fallback.window.reloads, 0)
})
