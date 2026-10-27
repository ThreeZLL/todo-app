<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { onBeforeRouteLeave } from 'vue-router'
import WorkspaceToolbar from '@/components/ui/WorkspaceToolbar.vue'
import WorkspaceState from '@/components/ui/WorkspaceState.vue'
import YearDropdown from '@/components/YearDropdown.vue'
import ResearchSalaryDialog from '@/components/ResearchSalaryDialog.vue'
import { usePermissionStore } from '@/stores/permission'
import { showToast } from '@/composables/useToast'
import * as api from '@/api/researchPlan'
import type { ResearchNature, ResearchPlan, ResearchPlanInput, ResearchUnit, ResearchPlanFilters } from '@/types/researchPlan'
import { researchNatures } from '@/types/researchPlan'
import { missingAnnualExpenses, canChangeNature } from '@/utils/researchPlan'

const permissions = usePermissionStore()
const salaryDialog = ref<InstanceType<typeof ResearchSalaryDialog> | null>(null)
const canEdit = computed(() => permissions.hasPermission('research_plan:manage'))
const items = ref<ResearchPlan[]>([])
const units = ref<ResearchUnit[]>([])
const keyword = ref('')
const unitFilter = ref<number | null>(null)
const natureFilter = ref<ResearchNature | null>(null)
const startYear = ref<number | null>(null)
const endYear = ref<number | null>(null)
const yearOptions = Array.from({ length: 101 }, (_, i) => 2000 + i)
const currentYear = new Date().getFullYear()
const appliedFilters = ref<ResearchPlanFilters>({ keyword: '', unit_id: null, nature: null, start_year: null, end_year: null })
const queryAmount = ref('0.00')
const queryCapitalAmount = ref('0.00')
const page = ref(1)
const total = ref(0)
const loading = ref(false)
const saving = ref(false)
const error = ref('')
const editor = ref<ResearchPlanInput | null>(null)
const editingId = ref<number>()
const version = ref<number>()
const baseline = ref('')
const rowKeys = ref<number[]>([])
let nextKey = 0
const dirty = computed(() => editor.value !== null && JSON.stringify(editor.value) !== baseline.value)
const pages = computed(() => Math.max(1, Math.ceil(total.value / 20)))
// 使用整数分（0.01万元）合计，避免浮点相加显示误差。
const amountTotal = computed(() => ((editor.value?.expenses.reduce((sum, e) => sum + Math.round(Number(e.amount || 0) * 100), 0) || 0) / 100).toFixed(2))
function capitalTotal(plan: ResearchPlanInput): string {
  return (plan.expenses.reduce((sum, e) => sum + (e.category === '资本性支出' ? Math.round(Number(e.amount || 0) * 100) : 0), 0) / 100).toFixed(2)
}
const capitalAmountTotal = computed(() => editor.value ? capitalTotal(editor.value) : '0.00')
function message(e: unknown): string { return e instanceof Error ? e.message : '操作失败，请稍后重试' }
function money(value: string): string { return Number(value).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) }

async function load(): Promise<void> {
  if (loading.value) return
  loading.value = true
  error.value = ''
  try {
    const [result, options] = await Promise.all([api.fetchResearchPlans(appliedFilters.value, page.value), api.fetchResearchUnits()])
    items.value = result.items
    total.value = result.total
    queryAmount.value = result.total_amount
    queryCapitalAmount.value = result.capital_amount
    units.value = options
  } catch (e) { error.value = message(e); showToast(error.value) }
  finally { loading.value = false }
}
function search(): void {
  if (loading.value) return
  appliedFilters.value = { keyword: keyword.value.trim(), unit_id: unitFilter.value, nature: natureFilter.value, start_year: startYear.value, end_year: endYear.value }
  page.value = 1
  void load()
}
function resetFilters(): void {
  keyword.value = ''
  unitFilter.value = null
  natureFilter.value = null
  startYear.value = null
  endYear.value = null
  search()
}
function movePage(delta: number): void { page.value += delta; void load() }
function setEditor(value: ResearchPlanInput, id?: number, currentVersion?: number): void {
  editor.value = value
  editingId.value = id
  version.value = currentVersion
  rowKeys.value = value.expenses.map(() => ++nextKey)
  baseline.value = JSON.stringify(value)
}
function create(): void {
  setEditor({ unit_id: units.value.find(u => u.is_active)?.id || 0, project_name: '', content: '', start_month: '', end_month: '', nature: '联合研发（信息化）', remarks: '', supplemental_notes: '', project_status: '正常推进', expenses: [] })
}
/** 新建时按完整周期补齐缺失行，保留已填金额及周期外尾款。 */
function generateExpenses(): void {
  if (!editor.value || editingId.value !== undefined) return
  const added = missingAnnualExpenses(editor.value)
  if (editor.value.expenses.length + added.length > 202) { showToast('支出明细最多202条，请先整理现有明细'); return }
  const rows = editor.value.expenses.map((expense, i) => ({ expense, key: rowKeys.value[i]! }))
  rows.push(...added.map(expense => ({ expense, key: ++nextKey })))
  rows.sort((a, b) => a.expense.year - b.expense.year || (a.expense.category === b.expense.category ? 0 : a.expense.category === '资本性支出' ? -1 : 1))
  editor.value.expenses = rows.map(row => row.expense)
  rowKeys.value = rows.map(row => row.key)
}
function changeNature(event: Event): void {
  if (!editor.value) return
  const select = event.target as HTMLSelectElement
  const next = select.value as ResearchNature
  if (!canChangeNature(editor.value, next)) {
    select.value = editor.value.nature
    showToast('请先删除年度支出安排中的“人员薪酬及材料”明细，再转换项目性质')
    return
  }
  editor.value.nature = next
  generateExpenses()
}
async function open(id: number): Promise<void> {
  if (loading.value) return
  loading.value = true
  try {
    const p = await api.fetchResearchPlan(id)
    setEditor({ unit_id: p.unit_id, project_name: p.project_name, content: p.content, start_month: p.start_month, end_month: p.end_month, nature: p.nature, remarks: p.remarks, supplemental_notes: p.supplemental_notes, project_status: p.project_status, expenses: p.expenses.map(e => ({ ...e })) }, p.id, p.version)
  } catch (e) { showToast(message(e)) }
  finally { loading.value = false }
}
function addExpense(): void {
  if (!editor.value) return
  editor.value.expenses.push({ year: Number(editor.value.start_month.slice(0, 4)) || new Date().getFullYear(), category: '资本性支出', amount: '', notes: '' })
  rowKeys.value.push(++nextKey)
}
function removeExpense(index: number): void {
  editor.value?.expenses.splice(index, 1)
  rowKeys.value.splice(index, 1)
}
function canLeave(): boolean {
  if (salaryDialog.value && !salaryDialog.value.canLeave()) return false
  if (saving.value) return false
  return !dirty.value || window.confirm('填报内容尚未保存，确定离开并放弃修改吗？')
}
function close(): void { if (canLeave()) editor.value = null }
function beforeUnload(event: BeforeUnloadEvent): void {
  if (dirty.value || saving.value) { event.preventDefault(); event.returnValue = '' }
}
async function save(): Promise<void> {
  const p = editor.value
  if (!p || saving.value || !canEdit.value) return
  if (p.nature === '联合研发') { showToast('请将原联合研发项目明确分类为联合研发（信息化）或联合研发（智能化）'); return }
  if (!p.unit_id || !p.project_name.trim() || !p.content.trim() || !p.start_month || !p.end_month) { showToast('请完整填写研发单位、项目名称、建设内容和研发周期'); return }
  if (p.start_month > p.end_month) { showToast('研发结束月份不能早于开始月份'); return }
  if (!p.expenses.length) { showToast('请至少填写一条年度支出明细'); return }
  const keys = new Set<string>()
  for (const expense of p.expenses) {
    const key = `${expense.year}:${expense.category}`
    if (keys.has(key)) { showToast(`${expense.year}年${expense.category}重复，请合并为一条`); return }
    keys.add(key)
    if (!Number.isInteger(expense.year) || expense.year < 2000 || expense.year > 2100 || !/^\d{1,12}(\.\d{1,2})?$/.test(String(expense.amount))) { showToast('请填写有效年度和非负金额，金额最多保留两位小数'); return }
  }
  saving.value = true
  try {
    await api.saveResearchPlan(p, editingId.value, version.value)
    baseline.value = JSON.stringify(p)
    editor.value = null
    showToast('研发投入计划已保存')
    await load()
  } catch (e) { showToast(message(e)) }
  finally { saving.value = false }
}
defineExpose({ canLeave })
onBeforeRouteLeave(() => canLeave())
onMounted(() => { void load(); window.addEventListener('beforeunload', beforeUnload) })
onUnmounted(() => window.removeEventListener('beforeunload', beforeUnload))
</script>

<template>
  <section class="research-plans ui-page ui-rollout">
    <ResearchSalaryDialog ref="salaryDialog" />
    <template v-if="!editor">
      <div class="project-toolbar ui-toolbar">
        <h2 class="ui-inline-title">研发投入计划</h2>
        <form class="project-filters" @submit.prevent="search">
          <input v-model="keyword" class="ui-field" type="search" maxlength="200" placeholder="搜索项目名称" aria-label="搜索项目名称" :disabled="loading" />
          <select v-model="unitFilter" class="ui-field" aria-label="全部建设单位" :disabled="loading"><option :value="null">全部建设单位</option><option v-for="u in units" :key="u.id" :value="u.id">{{ u.name }}</option></select>
          <select v-model="natureFilter" class="ui-field" aria-label="全部性质" :disabled="loading"><option :value="null">全部性质</option><option v-for="nature in researchNatures" :key="nature">{{ nature }}</option></select>
          <YearDropdown v-model="startYear" label="全部开始年份" :years="yearOptions" :scroll-to-year="currentYear" />
          <YearDropdown v-model="endYear" label="全部结束年份" :years="yearOptions" :scroll-to-year="currentYear" />
          <button type="submit" class="ui-button" :disabled="loading">查询</button>
          <button type="button" class="ui-button" :disabled="loading" @click="resetFilters">重置</button>
        </form>
        <div class="project-actions"><button type="button" class="ui-button" @click="salaryDialog?.open()">工资预估</button><button v-if="canEdit" type="button" class="ui-button ui-button-primary" :disabled="loading || !!error" @click="create">新建项目</button></div>
      </div>
      <WorkspaceState v-if="loading" kind="loading" message="正在加载研发投入计划…" />
      <WorkspaceState v-else-if="error" kind="error" :message="error" retry @retry="load" />
      <WorkspaceState v-else-if="!items.length" message="暂无符合条件的计划，可新建项目并填写年度支出。" />
      <div v-else class="ui-table-scroll">
        <table class="ui-data-table plan-table"><thead><tr><th>研发单位</th><th>项目名称</th><th>项目建设内容</th><th>研发周期</th><th>性质</th><th>计划投入（万元）</th><th>资本性支出（万元）</th><th>项目状态</th><th>操作</th></tr></thead>
          <tbody><tr v-for="p in items" :key="p.id"><td>{{ p.unit_name }}</td><td>{{ p.project_name }}</td><td class="content-cell">{{ p.content }}</td><td>{{ p.start_month }} 至 {{ p.end_month }}</td><td>{{ p.nature }}</td><td class="money">{{ money(p.total_amount) }}</td><td class="money">{{ money(capitalTotal(p)) }}</td><td>{{ p.project_status }}</td><td><button type="button" class="ui-button" @click="open(p.id)">{{ canEdit ? '查看 / 编辑' : '查看' }}</button></td></tr></tbody>
        </table>
      </div>
      <div v-if="!loading && !error" class="query-summary">当前查询结果：共 <strong>{{ total }}</strong> 个项目 <span>计划投入合计（万元）：<strong>{{ money(queryAmount) }}</strong></span><span>计划资本性支出合计（万元）：<strong>{{ money(queryCapitalAmount) }}</strong></span></div>
      <div class="pagination"><span>第 {{ page }} / {{ pages }} 页</span><button type="button" class="ui-button" :disabled="loading || !!error || page <= 1" @click="movePage(-1)">上一页</button><button type="button" class="ui-button" :disabled="loading || !!error || page >= pages" @click="movePage(1)">下一页</button></div>
    </template>
    <form v-else @submit.prevent="save">
      <WorkspaceToolbar :title="editingId ? (canEdit ? '编辑研发投入计划' : '查看研发投入计划') : '新建研发投入计划'">
        <template #context><span class="ui-meta">一个项目一份计划 · 金额单位：万元{{ dirty ? ' · 有未保存修改' : '' }}</span></template>
        <button type="button" class="ui-button" :disabled="saving" @click="close">返回列表</button>
        <button v-if="canEdit" type="submit" class="ui-button ui-button-primary" :disabled="saving">{{ saving ? '保存中…' : '保存计划' }}</button>
      </WorkspaceToolbar>
      <fieldset :disabled="saving || !canEdit">
        <legend>项目基本信息</legend>
        <div class="form-grid">
          <label>研发单位 <span>*</span><select v-model="editor.unit_id" class="ui-field" required><option :value="0" disabled>请选择研发单位</option><option v-for="u in units.filter(u => u.is_active || u.id === editor?.unit_id)" :key="u.id" :value="u.id">{{ u.name }}{{ u.is_active ? '' : '（已停用）' }}</option></select></label>
          <label>项目名称 <span>*</span><input v-model="editor.project_name" class="ui-field" required maxlength="200" placeholder="请输入项目名称" /></label>
          <label>研发开始月份 <span>*</span><input v-model="editor.start_month" class="ui-field" type="month" min="2000-01" max="2100-12" required @change="generateExpenses" /></label>
          <label>研发结束月份 <span>*</span><input v-model="editor.end_month" class="ui-field" type="month" :min="editor.start_month || '2000-01'" max="2100-12" required @change="generateExpenses" /></label>
          <label>性质 <span>*</span><select :value="editor.nature" class="ui-field" @change="changeNature"><option v-if="editor.nature === '联合研发'" value="联合研发" disabled>联合研发（待分类）</option><option v-for="nature in researchNatures" :key="nature">{{ nature }}</option></select></label>
          <label class="full">项目建设内容 <span>*</span><textarea v-model="editor.content" class="ui-field" required maxlength="10000" rows="4" placeholder="填写建设范围、研发内容及预期功能" /></label>
        </div>
      </fieldset>
      <fieldset :disabled="saving || !canEdit">
        <legend>年度支出安排</legend>
        <p class="ui-meta">按“年度＋支出类别”填写。支出年度可超出研发周期，用于安排尾款、质保金等。</p>
        <p v-if="!editingId" class="ui-meta">选择完整研发周期后自动生成年度明细，金额待填写。调整周期只补充缺失行，已有明细请按需移除。</p>
        <div class="ui-table-scroll"><table class="ui-data-table expense-table"><thead><tr><th>支出年度</th><th>支出类别</th><th>计划金额（万元）</th><th>明细说明</th><th v-if="canEdit">操作</th></tr></thead><tbody>
          <tr v-for="(expense, i) in editor.expenses" :key="rowKeys[i]">
            <td><input v-model.number="expense.year" class="ui-field" type="number" min="2000" max="2100" step="1" required :aria-label="`第${i + 1}行支出年度`" /></td>
            <td><select v-model="expense.category" class="ui-field" :aria-label="`第${i + 1}行支出类别`"><option>资本性支出</option><option>人员薪酬及材料</option></select></td>
            <td><input v-model="expense.amount" class="ui-field" type="text" inputmode="decimal" pattern="[0-9]{1,12}(\.[0-9]{1,2})?" required placeholder="0.00" :aria-label="`第${i + 1}行计划金额（万元）`" /></td>
            <td><input v-model="expense.notes" class="ui-field" maxlength="500" placeholder="如：质保金、人员工资测算" :aria-label="`第${i + 1}行明细说明`" /></td>
            <td v-if="canEdit"><button type="button" class="ui-button" @click="removeExpense(i)">移除</button></td>
          </tr>
        </tbody></table></div>
        <div class="expense-footer"><button v-if="canEdit" type="button" class="ui-button" :disabled="editor.expenses.length >= 202" @click="addExpense">＋ 添加支出明细</button><div class="expense-totals"><strong>本计划全部年度合计：{{ amountTotal }} 万元</strong><strong>本计划全部年度资本性支出合计：{{ capitalAmountTotal }} 万元</strong></div></div>
      </fieldset>
      <fieldset :disabled="saving || !canEdit"><legend>项目备注与状态</legend><div class="form-grid">
        <label>项目备注<textarea v-model="editor.remarks" class="ui-field" maxlength="5000" rows="3" placeholder="如：项目规划240万元，2028年支付到90%，质保2年" /></label>
        <div class="status-field" role="radiogroup" aria-labelledby="project-status-label">
          <span id="project-status-label">项目状态</span>
          <div class="status-options">
            <label v-for="state in (['正常推进', '暂缓', '取消'] as const)" :key="state" class="status-option"><input v-model="editor.project_status" type="radio" name="project-status" :value="state" />{{ state }}</label>
          </div>
        </div>
      </div></fieldset>
    </form>
  </section>
</template>

<style scoped>
.research-plans { display: flex; flex-direction: column; gap: 16px; }
.pagination, .expense-footer { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; }
.project-toolbar { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.project-filters { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; min-width: 0; flex: 1; }
.project-filters .ui-field { width: auto; }
.project-filters input { width: 220px; }
.project-actions { margin-left: auto; flex-shrink: 0; display: flex; gap: 8px; }
.query-summary { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; padding: 16px; background: var(--gray-50); border: 1px solid var(--gray-200); border-radius: var(--radius-md); color: var(--gray-700); }
.query-summary span { margin-left: 14px; }
.pagination { justify-content: flex-end; }
.plan-table { min-width: 1150px; }
.plan-table th:nth-child(2), .plan-table td:nth-child(2) { width: 14%; }
.plan-table td { vertical-align: top; white-space: normal; overflow-wrap: anywhere; }
.content-cell { min-width: 200px; max-width: 340px; white-space: pre-wrap !important; }
.money { text-align: right; font-variant-numeric: tabular-nums; }
.research-plans .plan-table :is(th, td):nth-child(n+4):nth-child(-n+8) { text-align: center; }
fieldset { min-width: 0; margin: 20px 0 0; padding: 16px; border: 1px solid var(--gray-200); border-radius: var(--ui-panel-radius); }
legend { padding: 0 8px; font-weight: 600; }
.form-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }
label { display: flex; flex-direction: column; gap: 6px; }
label span { display: none; }
.status-field { display: flex; flex-direction: column; gap: 12px; }
.status-options { display: flex; gap: 20px; flex-wrap: wrap; }
.status-option { flex-direction: row; align-items: center; gap: 6px; }
.full { grid-column: 1 / -1; }
.ui-field { width: 100%; box-sizing: border-box; }
textarea { resize: vertical; }
.expense-table { min-width: 750px; }
.expense-table th:first-child { width: 110px; }
.expense-table th:nth-child(2) { width: 190px; }
.expense-table th:nth-child(3) { width: 170px; }
.expense-footer { justify-content: space-between; margin-top: 14px; }
.expense-totals { display: flex; gap: 12px 24px; flex-wrap: wrap; margin-left: auto; }
@media (max-width: 700px) { .form-grid { grid-template-columns: 1fr; } .project-toolbar { align-items: stretch; flex-direction: column; } .project-filters { width: 100%; } .project-filters .ui-field { width: 100%; } .create-project { margin-left: 0; } fieldset { padding: 10px; } .query-summary span { margin-left: 0; } }
</style>
