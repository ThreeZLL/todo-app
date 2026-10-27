<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import * as api from '@/api/expenseMenu'
import type { ExpenseMenu, MenuContent, MenuItem, MenuRevision, MenuStatus, MenuSummary } from '@/types/expenseMenu'
import { usePermissionStore } from '@/stores/permission'
import { showToast } from '@/composables/useToast'

const permissions = usePermissionStore()
const canEdit = computed(() => permissions.hasPermission('expense_menu:manage'))
const rows = ref<MenuSummary[]>([])
const total = ref(0)
const offset = ref(0)
const selected = ref<ExpenseMenu | null>(null)
const draft = ref<MenuContent | null>(null)
const file = ref<File | null>(null)
const imageUrl = ref('')
const busy = ref('')
const error = ref('')
const history = ref<MenuRevision[]>([])
const historyOpen = ref(false)
const historyMore = ref(false)
const selectedRevision = ref<MenuRevision | null>(null)
const itemKeys = new WeakMap<MenuItem, string>()
function itemKey(item: MenuItem): string {
  if (!itemKeys.has(item)) itemKeys.set(item, crypto.randomUUID())
  return itemKeys.get(item)!
}
function removeItem(index: number): void {
  if (window.confirm('是否移除此行？保存后仍可在版本记录中查看原内容。')) draft.value?.items.splice(index, 1)
}
const dirty = computed(() => !!selected.value && JSON.stringify(draft.value) !== JSON.stringify(selected.value.content))
const statusLabels: Record<MenuStatus, string> = { uploaded: '待识别', recognized: '待核对', draft: '草稿', confirmed: '已确认' }
const reviewCount = computed(() => draft.value?.items.filter(row => row.needs_review || (row.unit_price === null && row.amount === null)).length ?? 0)
// 只汇总原单行金额，避免将菜品价目表的单价误认为消费合计。
const itemTotal = computed(() => {
  const items = draft.value?.items ?? []
  if (!items.length || items.some(item => item.amount === null)) return null
  return items.reduce((sum, item) => sum + Math.round(Number(item.amount) * 100), 0)
})
const totalMismatch = computed(() => draft.value?.total != null && itemTotal.value !== null && Math.round(Number(draft.value.total) * 100) !== itemTotal.value)

function report(exc: unknown): void {
  error.value = exc instanceof Error ? exc.message : '操作失败，请重试'
  showToast(error.value, 5000)
}
async function run(label: string, action: () => Promise<void>): Promise<void> {
  if (busy.value) return
  busy.value = label
  error.value = ''
  try { await action() } catch (exc) { report(exc) } finally { busy.value = '' }
}
async function loadList(): Promise<void> {
  const result = await api.listMenus(offset.value)
  rows.value = result.items
  total.value = result.total
}
function resetImage(): void {
  if (imageUrl.value) URL.revokeObjectURL(imageUrl.value)
  imageUrl.value = ''
}
function accept(menu: ExpenseMenu): void {
  selected.value = menu
  draft.value = structuredClone(menu.content)
  history.value = []
  historyOpen.value = false
  selectedRevision.value = null
}
function canLeave(): boolean {
  if (busy.value) { showToast('操作进行中，请稍候'); return false }
  return !dirty.value || window.confirm('当前修改尚未保存，是否放弃修改？')
}
async function openMenu(id: number): Promise<void> {
  if (!canLeave()) return
  await run('加载菜单中…', async () => {
    const menu = await api.getMenu(id)
    resetImage()
    accept(menu)
    imageUrl.value = URL.createObjectURL(await api.getMenuImage(id))
  })
}
function chooseFile(event: Event): void {
  file.value = (event.target as HTMLInputElement).files?.[0] ?? null
}
async function upload(): Promise<void> {
  if (!file.value || !canLeave()) return
  const source = file.value
  if (!/\.(jpe?g|png|webp)$/i.test(source.name) || !['image/jpeg', 'image/png', 'image/webp'].includes(source.type) || source.size > 8 * 1024 * 1024 || !source.size) {
    report(new Error('请选择 8 MB 以内的 JPG、PNG 或 WebP 图片'))
    return
  }
  await run('上传并识别中…', async () => {
    const menu = await api.uploadMenu(source)
    resetImage()
    accept(menu)
    imageUrl.value = URL.createObjectURL(source)
    offset.value = 0
    await loadList()
    accept(await api.recognizeMenu(menu.id, menu.version))
    await loadList()
  })
}
async function recognize(): Promise<void> {
  if (!selected.value) return
  if ((dirty.value || selected.value.content.items.length) && !window.confirm('重新识别将替换当前明细，已保存的版本仍保留在历史记录中。是否继续？')) return
  await run('识别中…', async () => {
    if (!selected.value) return
    accept(await api.recognizeMenu(selected.value.id, selected.value.version))
    await loadList()
  })
}
function addItem(): void {
  draft.value?.items.push({ name: '', unit_price: null, quantity: null, unit: '', amount: null, needs_review: true, notes: '' })
}
function setNumber(item: MenuItem, field: 'unit_price' | 'quantity' | 'amount', event: Event): void {
  item[field] = (event.target as HTMLInputElement).value || null
  item.needs_review = true
}
function validate(confirm: boolean): void {
  if (!draft.value) return
  if (confirm && (!draft.value.items.length || reviewCount.value)) throw new Error('请补全各菜品的单价或金额，并逐项取消待核对标记')
  if (!/^[A-Z]{3}$/.test(draft.value.currency)) throw new Error('币种请输入三位大写字母，例如 CNY')
  const money = (value: string | null) => value === null || (/^\d+(\.\d{1,2})?$/.test(value) && Number(value) <= 99999999)
  if (!money(draft.value.total)) throw new Error('总额须为非负金额，最多两位小数')
  for (const item of draft.value.items) {
    if (!item.name.trim()) throw new Error('菜名不能为空，请填写或移除空白行')
    if (!money(item.unit_price) || !money(item.amount)) throw new Error('单价和金额须为非负数，最多两位小数')
    if (item.quantity !== null && (!/^\d+(\.\d{1,3})?$/.test(item.quantity) || Number(item.quantity) <= 0 || Number(item.quantity) > 99999)) throw new Error('数量须大于 0、最多三位小数且不超过 99999')
  }
}
async function save(confirm: boolean): Promise<void> {
  await run('保存中…', async () => {
    validate(confirm)
    if (!selected.value || !draft.value) return
    accept(await api.saveMenu(selected.value.id, selected.value.version, draft.value, confirm))
    showToast(confirm ? '菜单已确认保存' : '草稿已保存')
    await loadList()
  })
}
async function showHistory(more = false): Promise<void> {
  await run('加载历史中…', async () => {
    if (!selected.value) return
    const records = await api.getMenuRevisions(selected.value.id, more ? history.value.length : 0)
    history.value = more ? [...history.value, ...records] : records
    historyMore.value = records.length === 20
    historyOpen.value = true
  })
}
function beforeUnload(event: BeforeUnloadEvent): void {
  if (dirty.value) { event.preventDefault(); event.returnValue = '' }
}
onMounted(() => {
  void run('加载中…', loadList)
  window.addEventListener('beforeunload', beforeUnload)
})
onBeforeUnmount(() => {
  resetImage()
  window.removeEventListener('beforeunload', beforeUnload)
})
defineExpose({ canLeave })
</script>

<template>
  <section class="menus ui-page" :aria-busy="!!busy">
    <header class="ui-page-header"><div><h2>菜单识别与核对</h2><p>上传手写或机打菜单，逐项核对后保存，为后续报销审核保留依据。</p></div></header>
    <div v-if="canEdit" class="upload-bar ui-panel">
      <label>菜单图片 <input type="file" accept="image/jpeg,image/png,image/webp" :disabled="!!busy" @change="chooseFile" /></label>
      <button type="button" class="ui-btn ui-btn-primary" :disabled="!file || !!busy" @click="upload">上传并识别</button>
      <small>每次一张，JPG / PNG / WebP，最大 8 MB。点击后将原图发送至 DeepSeek 识别。</small>
    </div>
    <p v-if="busy" role="status">{{ busy }}请稍候。</p>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <div class="workspace">
      <aside class="menu-list ui-panel" aria-label="已保存菜单">
        <div class="list-title"><strong>已保存菜单（{{ total }}）</strong><button type="button" class="ui-btn" :disabled="!!busy" @click="run('刷新中…', loadList)">刷新</button></div>
        <p v-if="!rows.length && !busy">暂无菜单，请先上传。</p>
        <button v-for="row in rows" :key="row.id" type="button" class="menu-row" :class="{ selected: selected?.id === row.id }" :disabled="!!busy" @click="openMenu(row.id)">
          <strong>{{ row.filename }}</strong><span>{{ statusLabels[row.status] }} · {{ row.created_at.replace('T', ' ') }}</span>
        </button>
        <div class="paging"><button type="button" class="ui-btn" :disabled="offset === 0 || !!busy" @click="offset -= 20; run('加载中…', loadList)">上一页</button><button type="button" class="ui-btn" :disabled="offset + 20 >= total || !!busy" @click="offset += 20; run('加载中…', loadList)">下一页</button></div>
      </aside>
      <div v-if="selected && draft" class="editor ui-panel">
        <div class="editor-heading"><strong>{{ selected.filename }}</strong><span class="ui-badge">{{ statusLabels[selected.status] }} · 版本 {{ selected.version }}{{ dirty ? ' · 有未保存修改' : '' }}</span></div>
        <div class="actions">
          <button v-if="canEdit" type="button" class="ui-btn" :disabled="!!busy" @click="recognize">重新识别</button>
          <button type="button" class="ui-btn" :disabled="!!busy" @click="openMenu(selected.id)">重新打开</button>
          <button type="button" class="ui-btn" :disabled="!!busy" @click="showHistory()">版本记录</button>
          <span v-if="!canEdit">只读</span>
        </div>
          <fieldset class="menu-information" :disabled="!canEdit || !!busy">
            <legend>菜单信息</legend>
            <div class="metadata"><label>餐厅名称<input v-model="draft.restaurant" class="ui-control" maxlength="200" /></label><label>用餐日期（原文）<input v-model="draft.dining_date" class="ui-control" maxlength="50" /></label><label>币种<input v-model="draft.currency" class="ui-control" maxlength="3" /></label><label>原单总额<input class="ui-control" type="number" min="0" max="99999999" step="0.01" :value="draft.total" @input="draft.total = ($event.target as HTMLInputElement).value || null" /></label></div>
            <label>菜单备注<textarea v-model="draft.notes" class="ui-control" maxlength="4000" placeholder="折扣、服务费、其他说明或无法辨认的内容" /></label>
            <details><summary>完整识别文字（可补充）</summary><textarea v-model="draft.raw_text" class="ui-control raw-text" maxlength="30000" aria-label="完整识别文字" /></details>
          </fieldset>
        <div class="comparison">
          <section class="source" aria-label="菜单原图">
            <h3>菜单原图</h3>
            <a v-if="imageUrl" :href="imageUrl" target="_blank" rel="noopener">打开原图放大核对</a>
            <div class="source-scroll"><img v-if="imageUrl" :src="imageUrl" alt="上传的菜单原图" /></div>
          </section>
          <section class="recognized-menu" aria-label="识别明细">
            <h3>识别明细</h3>
        <p>共 {{ draft.items.length }} 项，{{ reviewCount }} 项待核对。未识别的数值保留为空；单价、数量和金额分开记录。</p>
        <p v-if="itemTotal !== null">行金额合计：{{ (itemTotal / 100).toFixed(2) }} {{ draft.currency }}</p>
        <p v-if="totalMismatch" class="error">行金额合计与原单总额不一致，请核实折扣、服务费或录入差异，并在备注中说明。</p>
        <div class="table-scroll"><table><thead><tr><th>序号</th><th>菜名 / 收费项</th><th>单价</th><th>数量</th><th>单位</th><th>金额</th><th>待核对</th><th>备注</th><th v-if="canEdit">操作</th></tr></thead><tbody>
          <tr v-for="(item, index) in draft.items" :key="itemKey(item)"><td>{{ index + 1 }}</td><td><input v-model="item.name" :disabled="!canEdit || !!busy" maxlength="200" :aria-label="`第 ${index + 1} 项菜名`" @input="item.needs_review = true" /></td>
            <td><input :value="item.unit_price" type="number" min="0" max="99999999" step="0.01" :disabled="!canEdit || !!busy" :aria-label="`第 ${index + 1} 项单价`" @input="setNumber(item, 'unit_price', $event)" /></td>
            <td><input :value="item.quantity" type="number" min="0.001" max="99999" step="0.001" :disabled="!canEdit || !!busy" :aria-label="`第 ${index + 1} 项数量`" @input="setNumber(item, 'quantity', $event)" /></td>
            <td><input v-model="item.unit" maxlength="30" :disabled="!canEdit || !!busy" :aria-label="`第 ${index + 1} 项单位`" @input="item.needs_review = true" /></td>
            <td><input :value="item.amount" type="number" min="0" max="99999999" step="0.01" :disabled="!canEdit || !!busy" :aria-label="`第 ${index + 1} 项金额`" @input="setNumber(item, 'amount', $event)" /></td>
            <td><label><input v-model="item.needs_review" type="checkbox" :disabled="!canEdit || !!busy" />{{ item.needs_review ? '待核对' : '已核对' }}</label></td>
            <td><input v-model="item.notes" maxlength="500" :disabled="!canEdit || !!busy" :aria-label="`第 ${index + 1} 项备注`" /></td><td v-if="canEdit"><button type="button" class="ui-btn" :disabled="!!busy" @click="removeItem(index)">移除</button></td></tr>
        </tbody></table></div>
        <p v-if="!draft.items.length">尚无明细，可重新识别或手动添加菜品。</p>
        <div v-if="canEdit" class="actions"><button type="button" class="ui-btn" :disabled="!!busy || draft.items.length >= 300" @click="addItem">添加菜品</button><button type="button" class="ui-btn" :disabled="!!busy" @click="save(false)">保存草稿</button><button type="button" class="ui-btn ui-btn-primary" :disabled="!!busy || !draft.items.length || reviewCount > 0" @click="save(true)">确认并保存</button></div>
          </section>
        </div>
        <div v-if="historyOpen" class="history"><h3>版本记录</h3><p>原始识别和每次保存均独立保留，点击查看当时内容。</p><button v-for="revision in history" :key="revision.id" type="button" class="ui-btn" @click="selectedRevision = revision">版本 {{ revision.version }} · {{ statusLabels[revision.action] }} · {{ revision.created_at.replace('T', ' ') }}</button><button v-if="historyMore" type="button" class="ui-btn" :disabled="!!busy" @click="showHistory(true)">更多记录</button><template v-if="selectedRevision"><p>操作人 ID：{{ selectedRevision.actor_id }} <span v-if="selectedRevision.model"> · 识别模型：{{ selectedRevision.model }}</span></p><pre>{{ JSON.stringify(selectedRevision.content, null, 2) }}</pre></template></div>
      </div>
      <div v-else class="ui-panel empty">选择一份菜单，查看原图、识别结果与核对记录。</div>
    </div>
  </section>
</template>

<style scoped>
.menus { width: 100%; min-width: 0; }
h2 { margin: 0; font-size: var(--ui-title-size); }
p, small { color: var(--gray-600); line-height: 1.6; }
.upload-bar, .actions, .paging, .editor-heading, .list-title { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; }
.upload-bar { padding: 16px; margin-bottom: 16px; }
.upload-bar small { flex-basis: 100%; }
.workspace { display: grid; grid-template-columns: 240px minmax(0, 1fr); gap: 16px; }
.ui-panel { border: 1px solid var(--gray-200); border-radius: var(--ui-panel-radius); background: white; }
.menu-list, .editor, .empty { padding: 16px; min-width: 0; }
.menu-list { align-self: start; }
.menu-row { display: block; width: 100%; text-align: left; border: 0; border-bottom: 1px solid var(--gray-200); background: transparent; padding: 12px 8px; cursor: pointer; color: var(--gray-700); }
.menu-row strong, .menu-row span { display: block; overflow-wrap: anywhere; }
.menu-row span { margin-top: 6px; font-size: 12px; }
.menu-row.selected { background: var(--primary-50); color: var(--primary-700); }
.paging, .actions { margin-top: 12px; }
.comparison { display: grid; grid-template-columns: minmax(0, 2fr) minmax(0, 3fr); align-items: start; gap: 16px; margin-top: 20px; }
.comparison h3 { margin: 0 0 12px; font-size: 15px; color: var(--gray-700); }
.source, .recognized-menu { min-width: 0; }
.source { position: sticky; top: 16px; }
.source-scroll { max-height: 70vh; overflow: auto; margin-top: 8px; }
.source img { display: block; width: 100%; margin-top: 8px; }
.menu-information { margin-top: 16px; }
fieldset { min-width: 0; margin: 0; padding: 12px; border: 1px solid var(--gray-200); border-radius: 6px; }
.metadata { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; }
label { display: block; font-size: 13px; }
textarea { width: 100%; margin-top: 6px; min-height: 75px; resize: vertical; }
.raw-text { min-height: 180px; }
details { margin-top: 12px; }
.table-scroll { max-height: 70vh; overflow: auto; }
thead { position: sticky; top: 0; background: white; z-index: 1; }
table { width: 100%; border-collapse: collapse; font-size: 13px; }
th, td { padding: 8px; border-bottom: 1px solid var(--gray-200); text-align: left; }
td input:not([type=checkbox]) { width: 85px; padding: 7px; border: 1px solid var(--gray-300); border-radius: 4px; font: inherit; }
td:nth-child(2) input, td:nth-child(8) input { width: 150px; }
td label { white-space: nowrap; }
.error { color: var(--danger-600); }
.history { margin-top: 24px; }
.history button { margin: 4px; }
pre { white-space: pre-wrap; overflow-wrap: anywhere; max-height: 400px; overflow: auto; background: var(--gray-50); padding: 12px; }
@media (max-width: 1050px) { .workspace { grid-template-columns: 1fr; } .menu-list { max-height: 260px; overflow: auto; } }
@media (max-width: 640px) { .comparison, .metadata { grid-template-columns: 1fr; } .source { position: static; } input[type=file] { width: 100%; } }
</style>
