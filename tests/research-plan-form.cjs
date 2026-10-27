// Run with: node tests/research-plan-form.cjs
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { createRequire } = require('node:module')
const vm = require('node:vm')
const root = path.resolve(__dirname, '..')
const ts = createRequire(path.join(root, 'frontend/package.json'))('typescript')
const source = fs.readFileSync(path.join(root, 'frontend/src/utils/researchPlan.ts'), 'utf8')
const context = { exports: {} }
vm.runInNewContext(ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText, context)
const { missingAnnualExpenses, canChangeNature } = context.exports
const plan = { start_month: '2026-10', end_month: '2028-01', nature: '联合研发（信息化）', expenses: [] }
const rows = missingAnnualExpenses(plan)
assert.equal(rows.length, 6)
assert.equal(rows.map(e => `${e.year}:${e.category}`).join('|'), '2026:资本性支出|2026:人员薪酬及材料|2027:资本性支出|2027:人员薪酬及材料|2028:资本性支出|2028:人员薪酬及材料')
assert.ok(rows.every(e => e.amount === ''))
assert.equal(missingAnnualExpenses({ ...plan, nature: '联合研发（智能化）' }).length, 6)
assert.equal(canChangeNature({ ...plan, expenses: rows }, '联合研发（智能化）'), true)
assert.equal(canChangeNature({ ...plan, nature: '联合研发（智能化）', expenses: rows }, '信息化'), false)
assert.equal(canChangeNature({ ...plan, nature: '联合研发', expenses: rows }, '联合研发（智能化）'), true)
for (const nature of ['信息化', '智能化']) {
  assert.equal(missingAnnualExpenses({ ...plan, nature }).length, 3)
  for (const next of ['信息化', '智能化', '联合研发（信息化）']) assert.equal(canChangeNature({ ...plan, nature, expenses: rows }, next), true)
  assert.equal(canChangeNature({ ...plan, expenses: rows }, nature), false)
  assert.equal(canChangeNature({ ...plan, expenses: [{ ...rows[1], amount: '0.00' }] }, nature), false)
  assert.equal(canChangeNature({ ...plan, expenses: rows.filter(e => e.category === '资本性支出') }, nature), true)
}
const existing = [{ ...rows[0], amount: '12.00', notes: '保留' }, { ...rows[0], year: 2030, amount: '3.00' }]
assert.equal(missingAnnualExpenses({ ...plan, expenses: existing }).length, 5)
assert.equal(existing[0].amount, '12.00')
assert.equal(existing[1].year, 2030)
assert.equal(missingAnnualExpenses({ ...plan, expenses: rows }).length, 0)
for (const end_month of ['', '2025-12', '2028-13']) assert.equal(missingAnnualExpenses({ ...plan, end_month }).length, 0)
assert.equal(missingAnnualExpenses({ ...plan, start_month: '2028-01' }).length, 2)
console.log('PASS: annual generation, ordering, deduplication, preservation, nature conversion, date boundaries')
