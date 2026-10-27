<script setup lang="ts">
import { computed } from 'vue'
import type { FormData, FormSchema, JsonValue, Reception, ReceptionConfiguration } from '@/types/reception'
import { valueLabels } from '@/utils/receptionForm'

const props = defineProps<{ events: Reception['events']; pages: Reception['pages']; config: ReceptionConfiguration | null }>()
const labels = computed(() => {
  const result: Record<string, string> = {}
  function visit(schema: FormSchema): void {
    for (const [key, field] of Object.entries(schema.properties ?? {})) { if (field.title) result[key] = field.title; visit(field) }
    for (const field of Object.values(schema.$defs ?? {})) visit(field)
    if (schema.items) visit(schema.items)
  }
  if (props.config) { visit(props.config.info); for (const schema of Object.values(props.config.documents)) visit(schema) }
  return { ...result, filename: '附件名称', file_id: '附件编号', page_id: '页面编号', page_ids: '涉及页面编号',
    kind: '材料类别', version: '数据版本', rule_version: '规则版本', history_count: '历史比对数量', findings: '审核检查项数',
    review_id: '审核记录编号', audit_id: '整体审核编号', reviewed: '人工确认状态', active: '是否纳入审核',
    group: '材料对应组', code: '失败原因', outcome: '处理结论', finding_key: '审核项', note: '说明', opinion: '审核意见' } as Record<string, string>
})
const values: Record<string, string> = { ...valueLabels, application:'业务招待申请单', invoice:'发票', menu:'菜单', alcohol:'酒水领料单', supplement:'补充材料', bundle:'整包材料', confirmed:'确认问题', explained:'已说明', corrected:'已修正', limited:'存在核实限制', pending:'待处理',
  RECEPTION_AI_CONNECTION:'识别服务连接失败', RECEPTION_AI_TIMEOUT:'识别超时', RECEPTION_AI_FAILED:'识别失败', RECEPTION_AI_CONFIG:'识别服务未配置' }
type Row = { field: string; before: string; after: string }
function object(value: JsonValue | undefined): FormData | null { return value !== null && typeof value === 'object' && !Array.isArray(value) ? value : null }
function format(value: JsonValue | undefined, key: string): string {
  if (value === null || value === undefined || value === '') return '未填写'
  if (key === 'raw_text') return `识别原文（${String(value).length}字）`
  if (typeof value === 'boolean') return key === 'reviewed' ? (value ? '已确认' : '未确认') : value ? '是' : '否'
  const text = String(value)
  return values[text] ?? text.replace(/^(\d{4}-\d{2}-\d{2})T/, '$1 ')
}
function pageName(id: JsonValue | undefined): string {
  const page = props.pages.find(p => p.id === id)
  return page ? `${page.filename} · 第${page.page_number}页` : `页面编号 ${id ?? '未知'}`
}
function changes(detail: FormData): Row[] {
  const rows: Row[] = []
  function walk(before: JsonValue | undefined, after: JsonValue | undefined, path: string[], key = ''): void {
    if (JSON.stringify(before) === JSON.stringify(after)) return
    if (key === 'raw_text') { rows.push({ field:path.join(' / '), before:format(before,key), after:format(after,key) + '（内容已更新）' }); return }
    if (Array.isArray(before) || Array.isArray(after)) {
      const a = Array.isArray(before) ? before : [], b = Array.isArray(after) ? after : []
      for (let i=0; i<Math.max(a.length,b.length); i++) walk(a[i], b[i], [...path, `第${i+1}条`], key)
      return
    }
    const a = object(before), b = object(after)
    if (a || b) {
      for (const name of new Set([...Object.keys(a ?? {}), ...Object.keys(b ?? {})])) {
        if (['version','info_origins'].includes(name)) continue
        walk(a?.[name], b?.[name], ['data','info'].includes(name) ? path : [...path, labels.value[name] ?? '其他字段'], name)
      }
      return
    }
    rows.push({ field:path.join(' / ') || '补充说明', before:format(before,key), after:format(after,key) })
  }
  if ('before' in detail || 'after' in detail) walk(detail.before, detail.after, detail.page_id ? [pageName(detail.page_id)] : [])
  if (Array.isArray(detail.pages)) for (const page of detail.pages) {
    const item = object(page)
    if (item && ('before' in item || 'after' in item)) walk(item.before, item.after, [pageName(item.page_id)])
  }
  return rows
}
function summary(detail: FormData): string {
  const parts: string[] = []
  if (detail.page_id) parts.push(pageName(detail.page_id))
  for (const key of ['filename','kind','code','version','rule_version','history_count','findings','finding_key','outcome','note','opinion']) {
    if (detail[key] !== undefined && detail[key] !== null && detail[key] !== '') parts.push(`${labels.value[key] ?? '说明'}：${format(detail[key],key)}`)
  }
  if (detail.pages !== undefined) parts.push(Array.isArray(detail.pages) ? `涉及${detail.pages.length}页材料` : `附件共${detail.pages}页`)
  if (Array.isArray(detail.page_ids)) parts.push(`涉及${detail.page_ids.length}页材料`)
  return parts.join('；') || '操作已记录。'
}
const entries = computed(() => props.events.map(event => ({ ...event, rows:changes(event.detail), summary:summary(event.detail) })))
</script>

<template>
  <details id="reception-history" class="panel history"><summary>操作历史（最近100条；审核记录保留最近20轮展示）</summary>
    <p v-if="!entries.length">暂无操作记录。</p>
    <article v-for="event in entries" :key="event.id">
      <header><strong>{{ event.action }}</strong><span>{{ event.created_at.replace('T', ' ') }} · 操作用户编号：{{ event.actor_id }}</span></header>
      <p>{{ event.summary }}</p>
      <details v-if="event.rows.length"><summary>查看修改内容（{{ event.rows.length }}项）</summary>
        <div class="history-table" tabindex="0" aria-label="修改前后对比"><table><thead><tr><th>修改内容</th><th>修改前</th><th>修改后</th></tr></thead><tbody><tr v-for="(row,index) in event.rows" :key="index"><th scope="row">{{ row.field }}</th><td>{{ row.before }}</td><td>{{ row.after }}</td></tr></tbody></table></div>
      </details>
    </article>
  </details>
</template>

<style scoped>
article { padding:16px 0; border-bottom:1px solid var(--gray-200); } header { display:flex; flex-wrap:wrap; align-items:center; gap:12px; } header span { color:var(--gray-600); font-size:13px; }
p { white-space:pre-wrap; overflow-wrap:anywhere; line-height:1.6; } summary { cursor:pointer; font-weight:600; } .history-table { overflow:auto; max-height:450px; margin-top:12px; }
table { width:100%; border-collapse:collapse; table-layout:fixed; min-width:480px; } th,td { padding:10px; border:1px solid var(--gray-200); text-align:left; vertical-align:top; white-space:pre-wrap; overflow-wrap:anywhere; } thead { background:var(--gray-50); } tbody th { font-weight:normal; }
</style>
