import type { FormData, JsonValue, ReceptionPage } from '@/types/reception'

const equal = (a: JsonValue | undefined, b: JsonValue | undefined): boolean => JSON.stringify(a) === JSON.stringify(b)
const present = (value: JsonValue | undefined): boolean => value !== undefined && value !== null && value !== '' && value !== 'unknown'

/** 合并展示，不改写原页；酒水明细逐行保留，其他完全相同记录去重。 */
export function mergeApplication(pages: ReceptionPage[]): { data: FormData; conflicts: string[] } {
  const data: FormData = {}; const conflicts: string[] = []
  const keys = new Set(pages.flatMap(p => Object.keys(p.data)))
  for (const key of keys) {
    const values = pages.map(p => p.data[key]).filter(present) as JsonValue[]
    if (values.some(Array.isArray)) {
      const rows: JsonValue[] = []
      for (const value of values) if (Array.isArray(value)) for (const row of value) if (key === 'alcohol_items' || !rows.some(r => equal(r, row))) rows.push(row)
      data[key] = rows
    } else {
      const unique = values.filter((v, i) => values.findIndex(other => equal(other, v)) === i)
      if (unique.length > 1 && !['raw_text', 'notes', 'readable', 'belongs'].includes(key)) {
        data[key] = null; conflicts.push(key)
      } else data[key] = unique[0] ?? pages[0]?.data[key] ?? null
    }
  }
  return { data, conflicts }
}

/** 将单次表单修改写回来源页。重复行同步修改，新增行归首个有效页。 */
export function updateApplication(pages: ReceptionPage[], before: FormData, after: FormData): ReceptionPage[] {
  const next = pages.map(p => ({ ...p, data: { ...p.data } }))
  if (!next.length) return next
  for (const key of Object.keys(after)) {
    if (equal(before[key], after[key])) continue
    const oldValue = before[key]; const newValue = after[key]
    if (Array.isArray(oldValue) && Array.isArray(newValue)) {
      if (key === 'alcohol_items') {
        // 每个相同行各占一个来源位置，编辑或删除其中一行不影响其他相同行。
        const slots = next.flatMap((p, pageIndex) => (Array.isArray(p.data[key]) ? p.data[key] as JsonValue[] : [])
          .map(row => ({ pageIndex, row, matched: false, value: undefined as JsonValue | undefined })))
        const added: JsonValue[] = []
        for (const row of newValue) {
          const slot = slots.find(s => !s.matched && equal(s.row, row))
          if (slot) { slot.matched = true; slot.value = row }
          else added.push(row)
        }
        for (const slot of slots.filter(s => !s.matched)) slot.value = added.shift()
        next.forEach((p, pageIndex) => {
          p.data[key] = slots.filter(s => s.pageIndex === pageIndex && s.value !== undefined).map(s => s.value!)
        })
        if (added.length) next[0]!.data[key] = [...next[0]!.data[key] as JsonValue[], ...added]
        continue
      }
      const unmatchedOld = oldValue.filter(row => !newValue.some(n => equal(n, row)))
      const unmatchedNew = newValue.filter(row => !oldValue.some(o => equal(o, row)))
      const replacements = new Map(unmatchedOld.map((row, i) => [JSON.stringify(row), unmatchedNew[i]]))
      for (const p of next) {
        const rows = Array.isArray(p.data[key]) ? p.data[key] as JsonValue[] : []
        p.data[key] = rows.flatMap(row => {
          if (!replacements.has(JSON.stringify(row))) return [row]
          const replacement = replacements.get(JSON.stringify(row))
          return replacement === undefined ? [] : [replacement]
        })
      }
      const added = unmatchedNew.slice(unmatchedOld.length)
      if (added.length) next[0]!.data[key] = [...(next[0]!.data[key] as JsonValue[]), ...added]
    } else {
      const owners = next.filter(p => present(p.data[key]))
      for (const p of owners.length ? owners : [next[0]!]) p.data[key] = newValue ?? null
    }
  }
  for (const p of next) if (!equal(p.data, pages.find(old => old.id === p.id)?.data)) p.reviewed = false
  return next
}
