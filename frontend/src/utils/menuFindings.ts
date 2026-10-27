import type { Finding, ReceptionPage } from '@/types/reception'

const statusLabels: Record<Finding['status'], string> = { issue: '发现问题或差异', incomplete: '未完成', review: '待核实', pass: '通过', na: '不适用' }
const priority: Record<Finding['status'], number> = { issue: 4, incomplete: 3, review: 2, pass: 1, na: 0 }

/** 同菜单组、同规则合并展示；跨菜单检查单列，保留每条结论及原件引用。 */
export function mergeMenuFindings(findings: Finding[], pages: ReceptionPage[]): Finding[] {
  const menus = new Map(pages.filter(p => p.kind === 'menu').map(p => [p.id, p]))
  const grouped = new Map<string, { finding: Finding; messages: Set<string> }>()
  for (const finding of findings) {
    const refs = finding.pages.flatMap(id => menus.has(id) ? [menus.get(id)!] : [])
    const groups = [...new Set(refs.map(p => p.group || `原件页${p.id}`))].sort((a, b) => a.localeCompare(b, 'zh-CN', { numeric: true }))
    // 无可追溯菜单的历史记录不猜测归属，避免将不同餐单误合并。
    const key = JSON.stringify([groups.length ? groups : [finding.key], finding.rule])
    const caption = groups.length === 1 ? `菜单组 ${groups[0]}` : groups.length ? `菜单组 ${groups.join('、')}（联合检查）` : '菜单汇总检查'
    let item = grouped.get(key)
    if (!item) {
      item = { finding: { ...finding, key, title: `${caption} · ${finding.title}`, pages: [], related_claims: [], message: '' }, messages: new Set() }
      grouped.set(key, item)
    }
    if (priority[finding.status] > priority[item.finding.status]) item.finding.status = finding.status
    item.finding.pages = [...new Set([...item.finding.pages, ...finding.pages])]
    item.finding.related_claims = [...new Set([...item.finding.related_claims, ...finding.related_claims])]
    item.finding.attention ||= finding.attention
    item.finding.limitation ||= finding.limitation
    const origin = refs.map(p => `${p.filename} 第${p.page_number}页`).join('、')
    item.messages.add(`${origin ? origin + '：' : ''}${statusLabels[finding.status]} · ${finding.message}`)
  }
  return [...grouped.values()].map(item => ({ ...item.finding, message: [...item.messages].join('\n') }))
}
