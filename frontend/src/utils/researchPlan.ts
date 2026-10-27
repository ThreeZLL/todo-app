import type { ResearchExpense, ResearchNature, ResearchPlanInput } from '../types/researchPlan'

export function isJointNature(nature: ResearchNature): boolean {
  return nature === '联合研发' || nature === '联合研发（信息化）' || nature === '联合研发（智能化）'
}

/** 只补齐缺失的年度/类别，不覆盖金额、不删除周期外付款。 */
export function missingAnnualExpenses(plan: ResearchPlanInput): ResearchExpense[] {
  const month = /^(20\d{2}|2100)-(0[1-9]|1[0-2])$/
  if (!month.test(plan.start_month) || !month.test(plan.end_month) || plan.start_month > plan.end_month) return []
  const categories: ResearchExpense['category'][] = isJointNature(plan.nature)
    ? ['资本性支出', '人员薪酬及材料'] : ['资本性支出']
  const existing = new Set(plan.expenses.map(e => `${e.year}:${e.category}`))
  const missing: ResearchExpense[] = []
  for (let year = Number(plan.start_month.slice(0, 4)); year <= Number(plan.end_month.slice(0, 4)); year++) {
    for (const category of categories) {
      if (!existing.has(`${year}:${category}`)) missing.push({ year, category, amount: '', notes: '' })
    }
  }
  return missing
}

export function canChangeNature(plan: ResearchPlanInput, next: ResearchNature): boolean {
  return !isJointNature(plan.nature) || isJointNature(next)
    || !plan.expenses.some(e => e.category === '人员薪酬及材料')
}
