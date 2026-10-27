<script setup lang="ts">
import { computed, nextTick, onMounted, onBeforeUnmount, ref, shallowRef } from 'vue'
import { onBeforeRouteLeave } from 'vue-router'
import * as api from '@/api/reception'
import type { FormData, MaterialKind, Reception, ReceptionPage, ReceptionSummary, ReceptionConfiguration, Finding, ReviewKind } from '@/types/reception'
import SchemaFields from '@/components/reception/SchemaFields.vue'
import ApplicationForm from '@/components/reception/ApplicationForm.vue'
import ReceptionHistory from '@/components/reception/ReceptionHistory.vue'
import ApplicationRulesHelp from '@/components/reception/ApplicationRulesHelp.vue'
import WildlifeDictionaryDialog from '@/components/reception/WildlifeDictionaryDialog.vue'
import AIReviewControls from '@/components/reception/AIReviewControls.vue'
import WineLibraryDialog from '@/components/reception/WineLibraryDialog.vue'
import ApplicationPreview from '@/components/reception/ApplicationPreview.vue'
import { mergeMenuFindings } from '@/utils/menuFindings'
import { mergeApplication, updateApplication } from '@/utils/applicationMerge'
import { emptyValue, resolveSchema } from '@/utils/receptionForm'
import { showToast } from '@/composables/useToast'
import { usePermissionStore } from '@/stores/permission'

const aiControls = ref<InstanceType<typeof AIReviewControls> | null>(null)
const aiRunning = ref(false)
const permission = usePermissionStore()
const pageTop = ref<HTMLElement | null>(null)
// 兼容已保存的历史意见，仅隐藏已移除的提示行。
function displayOpinion(value: string | null | undefined): string {
  const removedLines = ['其余意见请查看完整检查明细。', '已包含对应发票日期、销售方及金额核对。', '本次已执行的检查未发现异常，不代表财务审批通过。', '其余跨材料一致性和历史比对将在整体审核中执行。', '跨材料一致性和历史比对将在整体审核中执行。', '已包含申请金额、接待日期、购买方及数据库发票查重。']
  return String(value ?? '').split(/\r?\n/).filter(line => !removedLines.includes(line.trim())).join('\n')
}
const editable = computed(() => permission.hasPermission('reception:manage'))
const config = shallowRef<ReceptionConfiguration | null>(null)
const claims = ref<ReceptionSummary[]>([])
const count = ref(0)
const filters = ref({ offset: 0, keyword: '', status: '', start: '', end: '' })
const claim = shallowRef<Reception | null>(null)
function markWildlifeChanged(): void {
  const current = claim.value
  if (current?.material_reviews.menu) {
    claim.value = { ...current, stale: current.stale || current.audits.length > 0, material_reviews: { ...current.material_reviews, menu: { ...current.material_reviews.menu, stale: true } } }
  }
}
function markWineChanged(): void {
  const current = claim.value
  if (current?.material_reviews.alcohol) {
    claim.value = { ...current, stale: current.stale || current.audits.length > 0, material_reviews: { ...current.material_reviews, alcohol: { ...current.material_reviews.alcohol, stale: true } } }
  }
}
const info = ref<FormData>({})
const stockAlcohol = computed<'yes' | 'no' | ''>({
  get: () => { const value = info.value.stock_alcohol; return value === 'yes' || value === 'no' ? value : '' },
  set: (value) => { info.value = { ...info.value, stock_alcohol: value || 'unknown' } },
})
const page = ref<ReceptionPage | null>(null)
const applicationDrafts = ref<ReceptionPage[]>([])
const mergedApplication = computed(() => mergeApplication(applicationDrafts.value))
const applicationDirty = computed(() => applicationDrafts.value.some(p => JSON.stringify(p.data) !== JSON.stringify(claim.value?.pages.find(old => old.id === p.id)?.data)))
function editApplication(data: FormData): void { applicationDrafts.value = updateApplication(applicationDrafts.value, mergedApplication.value.data, data) }
const selectedStage = ref<ReviewKind | 'overall'>('application')
const compactStage = computed(() => ['application', 'invoice', 'menu', 'alcohol'].includes(selectedStage.value))
const stageKinds: ReviewKind[] = ['application', 'invoice', 'menu', 'alcohol']
const skipReason = ref('')
const materialNote = ref('')
const stagePages = computed(() => claim.value?.pages.filter(p => p.kind === selectedStage.value && p.active) ?? [])
function invoiceLabel(id: number): string {
  const index = stagePages.value.findIndex(item => item.id === id) + 1
  const digits = '零一二三四五六七八九'
  const number = index < 10 ? digits[index] : index < 100
    ? `${index < 20 ? '' : digits[Math.floor(index / 10)]}十${index % 10 ? digits[index % 10] : ''}`
    : String(index)
  return index > 0 ? `第${number}张` : '发票'
}
const stageReview = computed(() => selectedStage.value === 'overall' ? undefined : claim.value?.material_reviews[selectedStage.value])
const stageFindings = computed(() => selectedStage.value === 'menu' ? mergeMenuFindings(stageReview.value?.findings ?? [], claim.value?.pages ?? []) : stageReview.value?.findings ?? [])
const stageLabels: Record<ReviewKind, string> = { application: '业务招待申请单', invoice: '发票', menu: '菜单', alcohol: '酒水领料单', supplement: '补充材料' }
const stageCompleteCount = computed(() => stageKinds.filter(k => claim.value?.material_reviews[k] && !claim.value.material_reviews[k]!.stale).length)

const busy = ref('')
const error = ref('')
const imageUrl = ref('')
const zoom = ref(100)
const applicationPreview = ref<InstanceType<typeof ApplicationPreview> | null>(null)
const applicationPages = computed(() => claim.value?.pages.filter(p => p.kind === 'application' && (p.active || p.id === page.value?.id)) ?? [])
const stopRecognition = ref(false)
const selectedAudit = ref<number | null>(null)
const resultFilter = ref('pending')
const groupFilter = ref('all')
const finding = ref<Finding | null>(null)
const outcome = ref('explained')
const note = ref('')
const evidence = ref<{ label: string; url: string }[]>([])
const kinds: Record<MaterialKind, string> = { application: '业务招待申请单', invoice: '发票', menu: '菜单', alcohol: '业务用酒领料单', supplement: '补充材料', bundle: '整包PDF待分类' }
const classificationKinds = computed(() => Object.fromEntries(Object.entries(kinds).filter(([kind]) => kind !== 'supplement')))
const statuses: Record<string, string> = { pending: '待上传／待识别', review: '材料审核中', ready: '待 AI 复审', processing: '审核意见待处理', completed: '审核处理完成' }
const results: Record<string, string> = { pass: '通过', issue: '发现问题或差异', review: '待核实', na: '不适用', incomplete: '未完成' }
const outcomes: Record<string, string> = { confirmed: '确认存在问题', explained: '差异有合理说明', corrected: '识别错误，需修改并重新审核', waiting: '待补充材料', limited: '确认历史覆盖限制' }
const currentAudit = computed(() => claim.value?.audits.find(a => a.id === selectedAudit.value) ?? claim.value?.audits[0])
const latest = computed(() => currentAudit.value?.id === claim.value?.audits[0]?.id)
const findings = computed(() => currentAudit.value?.findings.filter(f => (resultFilter.value === 'all' || (resultFilter.value === 'pending' ? ['issue', 'review', 'incomplete'].includes(f.status) : f.status === resultFilter.value)) && (groupFilter.value === 'all' || f.rule.startsWith(groupFilter.value))) ?? [])
const totals = computed(() => Object.keys(results).map(status => ({ status, count: currentAudit.value?.findings.filter(f => f.status === status).length ?? 0 })))
const infoDirty = computed(() => !!claim.value && JSON.stringify(info.value) !== JSON.stringify(claim.value.info))
const pageDirty = computed(() => !!page.value && JSON.stringify(page.value) !== JSON.stringify(claim.value?.pages.find(p => p.id === page.value?.id)))
const materialNoteDirty = computed(() => materialNote.value !== (stageReview.value?.note ?? ''))
const dirty = computed(() => !!claim.value && (infoDirty.value || pageDirty.value || materialNoteDirty.value || applicationDirty.value))
const activePages = computed(() => claim.value?.pages.filter(p => p.active) ?? [])
const reviewedCount = computed(() => activePages.value.filter(p => p.reviewed).length)
const canAnalyze = computed(() => !!claim.value && !claim.value.overall_issues.length && !dirty.value && !aiRunning.value)
const summaryFields = new Set(['department', 'applicant', 'organization', 'entity', 'reception_date', 'venue', 'amount', 'actual_diners'])
const summarySchema = computed(() => ({ ...config.value?.info, properties: Object.fromEntries(Object.entries(config.value?.info.properties ?? {}).filter(([key]) => summaryFields.has(key))) }))
const origins = computed(() => Object.entries(claim.value?.info_origins ?? {}).filter(([, value]) => value.note))
function sourceLabel(ids: number[] = []): string { return ids.map(id => { const p = claim.value?.pages.find(p => p.id === id); return p ? `${kinds[p.kind]} · 第${p.page_number}页` : `页面${id}` }).join('、') }

const pageSchema = computed(() => {
  if (!config.value || !page.value) return {}
  const schema = config.value.documents[page.value.kind]
  if (page.value.kind === 'invoice') return { ...schema, properties: Object.fromEntries(Object.entries(schema.properties ?? {}).filter(([key]) => !['raw_text', 'notes', 'readable', 'belongs', 'code', 'continuation'].includes(key))) }
  if (page.value.kind === 'menu') return {
    ...schema,
    properties: Object.fromEntries(Object.entries(schema.properties ?? {})
      .filter(([key]) => !['raw_text', 'notes', 'readable', 'belongs', 'diners_scope', 'merchant_key', 'meal', 'style_description', 'style_layout', 'style_heading', 'style_columns', 'style_stamp'].includes(key))
      .map(([key, field]) => {
        if (key === 'discount') return [key, { ...field, title: '优惠／抹零金额', default: 0, menuSummary: true }]
        if (key === 'total') return [key, { ...field, title: '菜单总金额' }]
        if (key === 'stamp') return [key, { ...field, title: '盖章名称（用于发票核对）', description: '必填' }]
        if (key === 'dining_date') return [key, { ...field, description: '必填' }]
        if (key === 'diners') return [key, { ...field, title: '菜单人数', description: '必填' }]
        if (key === 'items') {
          const itemSchema = resolveSchema(field.items ?? {}, schema)
          const orderedKeys = ['name', 'quantity', 'unit', 'unit_price', 'amount', 'evidence']
          return [key, { ...field, title: '识别明细', menuTable: true, items: { ...itemSchema, properties: Object.fromEntries(
            orderedKeys.filter(name => itemSchema.properties?.[name]).map(name => [name, name === 'quantity' ? { ...itemSchema.properties![name]!, default: 1 } : name === 'unit' ? { ...itemSchema.properties![name]!, default: '份' } : itemSchema.properties![name]!]),
          ) } }]
        }
        return [key, field]
      })),
  }
  if (page.value.kind === 'alcohol') return {
    ...schema,
    properties: Object.fromEntries(Object.entries(schema.properties ?? {})
      .filter(([key]) => !['raw_text', 'notes', 'belongs', 'readable'].includes(key))
      .map(([key, field]) => {
        if (key !== 'items') return [key, field]
        return [key, { ...field, alcoholTable: true, items: resolveSchema(field.items ?? {}, schema) }]
      })),
  }
  return schema
})
const clone = <T,>(value: T): T => JSON.parse(JSON.stringify(value)) as T
function releaseImage(): void { if (imageUrl.value) URL.revokeObjectURL(imageUrl.value); imageUrl.value = '' }
function releaseEvidence(): void { evidence.value.forEach(e => URL.revokeObjectURL(e.url)); evidence.value = [] }
function accept(value: Reception): void {
  claim.value = value; info.value = clone(value.info)
  applicationDrafts.value = clone(value.pages.filter(p => p.kind === 'application' && p.active))
  materialNote.value = selectedStage.value === 'overall' ? '' : value.material_reviews[selectedStage.value]?.note ?? ''
  if (page.value) page.value = clone(value.pages.find(p => p.id === page.value?.id) ?? null)
  if (!value.audits.some(a => a.id === selectedAudit.value)) selectedAudit.value = value.audits[0]?.id ?? null
}
function canLeave(): boolean {
  if (busy.value) { showToast('操作进行中，请稍候或停止后离开'); return false }
  return !dirty.value || window.confirm('修改尚未保存，是否放弃？')
}
async function run(label: string, action: () => Promise<void>): Promise<void> {
  if (busy.value) return
  busy.value = label; error.value = ''
  try { await action() } catch (e) { error.value = e instanceof Error ? e.message : '操作失败'; showToast(error.value, 5000) } finally { busy.value = '' }
}
async function load(): Promise<void> { const value = await api.list(filters.value); claims.value = value.items; count.value = value.total }
async function returnToList(): Promise<void> {
  if (!canLeave()) return
  // 清除已离开事项的草稿，避免列表继续与不存在的原值比较。
  claim.value = null
  page.value = null
  info.value = {}
  applicationDrafts.value = []
  materialNote.value = ''
  skipReason.value = ''
  finding.value = null
  selectedAudit.value = null
  note.value = ''
  releaseImage()
  releaseEvidence()
  await run('刷新列表…', load)
}
async function open(id: number): Promise<void> {
  if (!canLeave()) return
  await run('加载报销事项…', async () => { releaseImage(); releaseEvidence(); page.value = null; selectedStage.value = 'application'; finding.value = null; selectedAudit.value = null; accept(await api.get(id)); await openStageReview() })
}
async function create(): Promise<void> {
  if (!canLeave() || !config.value) return
  await run('新建事项…', async () => { releaseImage(); page.value = null; selectedStage.value = 'application'; finding.value = null; accept(await api.create({})); await load() })
}
async function openStageReview(): Promise<void> {
  if (!compactStage.value || !claim.value) return
  const target = claim.value.pages.find(p => p.kind === selectedStage.value && p.active && !p.reviewed)
    ?? claim.value.pages.find(p => p.kind === selectedStage.value && p.active)
  if (!target) return
  page.value = clone(target); releaseImage(); zoom.value = 100
  if (target.kind !== 'application') imageUrl.value = URL.createObjectURL(await api.image(claim.value.id, target.id))
  // 申请原件由连续预览组件加载；发票逐张独立复核。
}
async function selectPage(p: ReceptionPage): Promise<void> {
  if (p.kind === 'application' && page.value?.kind === 'application') { await switchApplicationPage(p.id); return }
  if (!canLeave() || !claim.value) return
  await run('加载原件…', async () => { page.value = clone(p); releaseImage(); zoom.value = 100; imageUrl.value = URL.createObjectURL(await api.image(claim.value!.id, p.id)) })
}
async function switchApplicationPage(id: number): Promise<void> {
  if (busy.value || !claim.value || page.value?.id === id) return
  const target = claim.value.pages.find(p => p.id === id && p.kind === 'application')
  if (target) page.value = clone(target)
}
async function saveBoth(): Promise<void> {
  if (!claim.value) return
  const savedApplications = applicationDirty.value ? clone(applicationDrafts.value) : null
  const savedPage = pageDirty.value && page.value ? clone(page.value) : null
  let value = claim.value
  if (materialNoteDirty.value && stageReview.value && selectedStage.value !== 'overall') {
    value = await api.saveMaterialNote(value.id, selectedStage.value, value.version, stageReview.value.id, materialNote.value)
  }
  if (infoDirty.value) value = await api.save(value.id, value.version, info.value)
  if (savedApplications) {
    try { value = await api.saveApplicationPages(value.id, value.version, savedApplications) }
    catch (e) { claim.value = value; info.value = clone(value.info); throw e }
  }
  if (savedPage) {
    try { value = await api.savePage(value.id, savedPage.id, { version: value.version, kind: savedPage.kind, group: savedPage.group, data: savedPage.data, reviewed: savedPage.reviewed, active: savedPage.active }) }
    catch (e) { claim.value = value; info.value = clone(value.info); throw e }
  }
  accept(value)
}
async function deleteAttachment(target: ReceptionPage): Promise<void> {
  if (!claim.value || busy.value) return
  await run('正在删除附件…', async () => {
    await saveBoth()
    await api.deleteFile(claim.value!.id, target.file_id, claim.value!.version)
    if (page.value?.file_id === target.file_id) { page.value = null; releaseImage() }
    accept(await api.get(claim.value!.id))
    if (!page.value) await openStageReview()
    await load()
    showToast('附件已删除')
  })
}
async function upload(kind: MaterialKind, event: Event): Promise<void> {
  const input = event.target as HTMLInputElement
  const files = Array.from(input.files ?? []); input.value = ''
  if (!claim.value || !files.length) return
  await run('保存并上传材料…', async () => {
    await saveBoth()
    const existing = new Set(claim.value!.pages.map(p => p.id))
    for (const file of files) {
      if (!/\.(pdf|jpe?g|png|webp)$/i.test(file.name) || !file.size || file.size > 20 * 1024 * 1024) throw new Error('支持20MB以内PDF及8MB以内图片，PDF最多30页')
      accept(await api.upload(claim.value!.id, claim.value!.version, kind, file))
    }
    await recognizePages(claim.value!.pages.filter(p => !existing.has(p.id)))
  })
}
async function recognizePages(targets: ReceptionPage[]): Promise<void> {
  stopRecognition.value = false
  const failed: string[] = []
  for (let i = 0; i < targets.length && !stopRecognition.value; i++) {
    const target = targets[i]!
    busy.value = `正在识别 ${kinds[target.kind]} 第 ${i + 1}/${targets.length} 页…`
    try { accept(await api.recognize(claim.value!.id, target.id, claim.value!.version)) }
    catch (e) { failed.push(`${target.filename} 第${target.page_number}页：${e instanceof Error ? e.message : '识别失败'}`); accept(await api.get(claim.value!.id)) }
  }
  await load()
  await openStageReview()
  if (failed.length) throw new Error(failed.join('；'))
}
async function recognizeApplication(): Promise<void> {
  if (!claim.value || busy.value || !window.confirm('按新版表单重新识别全部有效申请页，将替换当前提取内容。原件及历史修改记录保留，是否继续？')) return
  await run('正在按新版表单识别申请单…', async () => {
    await saveBoth()
    await recognizePages(claim.value!.pages.filter(p => p.active && p.kind === 'application'))
  })
}
async function recognize(one?: number): Promise<void> {
  if (!claim.value) return
  if (one && !window.confirm('重新识别将替换本页当前提取内容，历史记录保留。是否继续？')) return
  await run('正在识别材料…', async () => {
    await saveBoth()
    const targets = claim.value!.pages.filter(p => one ? p.id === one : p.active && p.kind === selectedStage.value && !p.original && !p.reviewed)
    if (!targets.length) { showToast('本类没有待识别页面，可选择单页重新识别'); return }
    await recognizePages(targets)
  })
}
async function selectStage(kind: ReviewKind | 'overall'): Promise<void> {
  if (!canLeave()) return
  applicationDrafts.value = clone(claim.value!.pages.filter(p => p.kind === 'application' && p.active))
  selectedStage.value = kind; page.value = null; info.value = clone(claim.value!.info); materialNote.value = kind === 'overall' ? '' : claim.value!.material_reviews[kind]?.note ?? ''; skipReason.value = ''; releaseImage()
  await run('加载申请原件…', openStageReview)
}
async function reviewStage(skip = false): Promise<void> {
  if (!claim.value || selectedStage.value === 'overall') return
  const kind = selectedStage.value
  if (kind === 'alcohol' && !stockAlcohol.value) { showToast('请先选择公司酒水领用情况：有领用或未领用'); return }
  if (skip && !skipReason.value.trim()) { showToast('请填写不涉及的原因'); return }
  await run(`正在审核${kinds[kind]}并填写意见…`, async () => {
    await saveBoth()
    accept(await api.reviewMaterial(claim.value!.id, kind, claim.value!.version, skip ? skipReason.value : ''))
    await load()
  })
}
async function saveReviewedPage(): Promise<void> {
  if (page.value?.kind === 'application') { await confirmAllApplication(); return }
  if (!page.value || page.value.kind === 'bundle') return
  const kind = page.value.kind
  if (kind === 'menu') {
    const labels: Record<string, string> = { stamp: '盖章名称（用于发票核对）', dining_date: '菜单日期', diners: '菜单人数' }
    const missing = Object.entries(labels).filter(([key]) => !String(page.value!.data[key] ?? '').trim()).map(([, label]) => label)
    if (missing.length) { showToast(`请填写${missing.join('、')}后再保存审核`); return }
  }
  await run('保存人工确认内容…', async () => {
    page.value!.reviewed = true
    await saveBoth()
    const own = claim.value!.pages.filter(p => p.active && p.kind === kind)
    if (own.length && own.every(p => p.reviewed)) {
      busy.value = `正在审核${kinds[kind]}并填写意见…`
      accept(await api.reviewMaterial(claim.value!.id, kind, claim.value!.version))
    } else { showToast('本页已保存，请继续复核本类其他页面；全部确认后自动审核') }
    await load()
  })
}
async function confirmAllApplication(): Promise<void> {
  if (!claim.value || selectedStage.value !== 'application') return
  await run('正在保存并一并确认申请单，生成审核意见…', async () => {
    await saveBoth()
    accept(await api.confirmApplication(claim.value!.id, claim.value!.version))
    await load()
    showToast('全部有效申请页已确认，审核意见已保存')
  })
}
async function audit(): Promise<void> {
  if (!canAnalyze.value) { showToast('请先完成四类材料有效审核并保存修改'); return }
  selectedStage.value = 'overall'
  await nextTick()
  await aiControls.value?.start()
}
function receiveAIReview(value: Reception): void {
  if (dirty.value) { showToast('AI复审任务已结束，当前有未保存修改；请保存后重新打开查看结果'); return }
  accept(value); selectedAudit.value = value.audits[0]?.id ?? null; finding.value = null
}
async function complete(): Promise<void> {
  await run('检查复核完成条件…', async () => { await saveBoth(); accept(await api.complete(claim.value!.id, claim.value!.version)); showToast('人工复核完成，此状态不代表报销审批通过'); await load() })
}
function changeKind(kind: MaterialKind): void {
  if (!page.value || !config.value || kind === page.value.kind) return
  if (!window.confirm('调整分类将清空当前表单字段，保存前可重新打开恢复。原图及历史记录保留。')) return
  page.value.kind = kind; page.value.data = emptyValue(config.value.documents[kind], config.value.documents[kind]) as FormData; page.value.reviewed = false
}
async function showFinding(f: Finding): Promise<void> {
  if (!claim.value) return
  finding.value = f
  const decision = currentAudit.value?.decisions[f.key]; outcome.value = decision?.outcome ?? 'explained'; note.value = decision?.note ?? ''
  await run('加载审核证据…', async () => {
    releaseEvidence()
    const records = [claim.value!]
    for (const id of f.related_claims) records.push(await api.get(id))
    for (const record of records) {
      for (const p of record.pages.filter(p => f.pages.includes(p.id))) {
        const blob = await api.image(record.id, p.id)
        evidence.value.push({ label: `事项 #${record.id} · ${p.filename} · 第${p.page_number}页`, url: URL.createObjectURL(blob) })
      }
    }
  })
}
async function saveDecision(): Promise<void> {
  if (!finding.value || !note.value.trim() || !claim.value) return
  await run('记录人工处理…', async () => { accept(await api.decideAI(claim.value!.id, currentAudit.value!.id, claim.value!.version, finding.value!.key, outcome.value, note.value)); showToast('处理结论已记录') })
}
function openEvidencePage(id: number): void { const p = claim.value?.pages.find(p => p.id === id); if (p) void selectPage(p) }
function stageReviewed(kind: ReviewKind): boolean {
  const review = claim.value?.material_reviews[kind]
  return !!review && !review.stale
}
function nextBlocker(): string {
  if (selectedStage.value === 'application' && !stageReviewed('application')) return '请先完成业务招待申请单审核意见，再进入下一步'
  if (selectedStage.value === 'invoice' && !stageReviewed('invoice')) return '请先完成发票审核意见，再进入下一步'
  if (selectedStage.value === 'alcohol') {
    if (!stockAlcohol.value) return '请先选择公司酒水领用情况：有领用或未领用'
    const review = claim.value?.material_reviews.alcohol
    if (stockAlcohol.value === 'yes' && (!review || review.stale || review.skipped)) return '已选择有领用，请先完成业务用酒领料单审核意见，再进入下一步'
  }
  return ''
}
async function nextStage(): Promise<void> {
  const blocker = nextBlocker()
  if (blocker) { showToast(blocker); return }
  const index = stageKinds.indexOf(selectedStage.value as ReviewKind)
  const target = stageKinds[index + 1] ?? 'overall'
  await selectStage(target)
  if (selectedStage.value !== target) return
  await nextTick()
  pageTop.value?.scrollIntoView({ behavior: 'instant', block: 'start' })
}
function beforeUnload(event: BeforeUnloadEvent): void { if (dirty.value || busy.value) { event.preventDefault(); event.returnValue = '' } }
onBeforeRouteLeave(() => canLeave())
onMounted(() => { window.addEventListener('beforeunload', beforeUnload); void run('加载审核模块…', async () => { config.value = await api.configuration(); await load() }) })
onBeforeUnmount(() => { releaseImage(); releaseEvidence(); window.removeEventListener('beforeunload', beforeUnload) })
defineExpose({ canLeave })
</script>

<template>
  <section ref="pageTop" class="receptions ui-page">
    <header class="ui-page-header reception-header"><h2>业务招待报销审核</h2><div class="actions"><WildlifeDictionaryDialog v-if="permission.hasPermission('reception:view')" @changed="markWildlifeChanged" /><WineLibraryDialog v-if="permission.hasPermission('reception:view')" @changed="markWineChanged" /><button v-if="editable && !claim" type="button" class="ui-btn ui-btn-primary" :disabled="!!busy" @click="create">新建并上传材料</button></div></header>
    <p v-if="error" class="error" role="alert">{{ error }}</p><p v-if="busy && !(claim && config && selectedStage !== 'overall' && busy.includes('识别'))" role="status" class="busy-banner">{{ busy }}</p>
    <template v-if="!claim">
      <form class="filters panel" @submit.prevent="filters.offset = 0; run('查询…', load)">
        <input v-model="filters.keyword" class="ui-control" placeholder="流程编号／接待单位／部门／经办人" aria-label="流程编号／接待单位／部门／经办人" maxlength="100" />
        <label>接待日期从<input v-model="filters.start" type="date" class="ui-control" /></label><label>至<input v-model="filters.end" type="date" class="ui-control" /></label>
        <select v-model="filters.status" class="ui-control" aria-label="处理状态"><option value="">全部状态</option><option v-for="(label, value) in statuses" :key="value" :value="value">{{ label }}</option></select><button type="submit" class="ui-btn" :disabled="!!busy">查询</button>
      </form>
      <div class="panel table-wrap"><table><thead><tr><th class="sequence-column">序号</th><th>流程编号</th><th>部门／经办人</th><th>接待日期</th><th>接待单位</th><th>报销餐费</th><th>状态</th><th>操作</th></tr></thead><tbody><tr v-for="(row, index) in claims" :key="row.id"><td class="sequence-column">{{ filters.offset + index + 1 }}</td><td>{{ row.info.number || '待填写' }}</td><td>{{ row.info.department }} / {{ row.info.applicant }}</td><td>{{ row.info.reception_date || '待填写' }}</td><td>{{ row.info.organization }}</td><td>{{ row.info.amount ?? '待填写' }}</td><td>{{ statuses[row.status] }}</td><td><button type="button" class="ui-btn" :disabled="!!busy" @click="open(row.id)">打开</button></td></tr></tbody></table><p v-if="!claims.length">暂无报销事项，可新建后上传材料。</p><div class="actions"><span>共 {{ count }} 笔</span><button type="button" class="ui-btn" :disabled="!!busy || !filters.offset" @click="filters.offset -= 20; run('加载…', load)">上一页</button><button type="button" class="ui-btn" :disabled="!!busy || filters.offset + 20 >= count" @click="filters.offset += 20; run('加载…', load)">下一页</button></div></div>
    </template>
    <template v-else-if="config">
      <div class="toolbar panel"><button type="button" class="ui-btn" :disabled="!!busy" @click="returnToList">返回列表</button><strong>{{ claim.info.number || `报销事项 #${claim.id}` }}</strong><span>{{ statuses[claim.status] }} · 材料版本{{ claim.version }}</span><span v-if="dirty" class="error">有未保存修改</span><span v-if="claim.stale" class="error">需重新审核</span><template v-if="editable && !compactStage"><button type="button" class="ui-btn" :disabled="!!busy" @click="run('保存草稿…', saveBoth)">保存草稿</button><button type="button" class="ui-btn ui-btn-primary" :disabled="!!busy || !canAnalyze" @click="selectedStage === 'overall' ? audit() : selectStage('overall')">{{ claim.audits.length ? '重新 AI 复审' : '开始 AI 复审' }}</button><button type="button" class="ui-btn" :disabled="!!busy || aiRunning || claim.stale || dirty || !claim.audits.length" @click="complete">完成审核处理</button></template><span v-if="!editable">只读</span></div>
      <nav class="workflow stage-navigation" aria-label="材料审核"><button v-for="(kind, index) in stageKinds" :key="kind" type="button" :class="{ active: selectedStage === kind }" :disabled="!!busy" @click="selectStage(kind)"><strong>{{ index + 1 }}. {{ stageLabels[kind] }}</strong><small>{{ claim.material_reviews[kind] ? claim.material_reviews[kind]!.stale ? '需重新审核' : claim.material_reviews[kind]!.skipped ? '已确认不涉及' : '意见已保存' : '待处理' }}</small></button><button type="button" :class="{ active: selectedStage === 'overall' }" :disabled="!!busy" @click="selectStage('overall')"><strong>5. AI 复审</strong><small>{{ stageCompleteCount }}/4 类已处理</small></button></nav><details v-if="claim.pages.some(p => p.kind === 'bundle' && p.active)" class="panel"><summary>待分类的历史整包附件</summary><button v-for="p in claim.pages.filter(p => p.kind === 'bundle' && p.active)" :key="p.id" type="button" class="page-link" :disabled="!!busy" @click="selectedStage === 'overall' ? selectStage('application').then(() => selectPage(p)) : selectPage(p)">{{ p.filename }} · 第{{ p.page_number }}页（请调整分类并保存）</button></details>
      <section v-if="selectedStage !== 'overall'" id="reception-files" class="panel">
        <div class="upload-heading"><h3>{{ compactStage ? `1.上传并识别${kinds[selectedStage as ReviewKind]}` : `${stageKinds.indexOf(selectedStage) + 1}. ${kinds[selectedStage]}` }}</h3><ApplicationRulesHelp v-if="['menu', 'application', 'invoice', 'alcohol'].includes(selectedStage)" :key="selectedStage + '-recognition'" :kind="selectedStage === 'menu' ? 'menu-recognition' : selectedStage === 'invoice' ? 'invoice-recognition' : selectedStage === 'alcohol' ? 'alcohol-recognition' : 'application-recognition'" /><label v-if="editable && compactStage" class="application-file-picker ui-btn" :class="{ disabled: !!busy }"><span>选择文件</span><input :aria-label="`上传并识别${kinds[selectedStage as ReviewKind]}`" type="file" accept=".pdf,.jpg,.jpeg,.png,.webp" multiple :disabled="!!busy" @change="upload(selectedStage as ReviewKind, $event)" /></label></div>
        <label v-if="selectedStage === 'alcohol'">公司酒水领用情况<select v-model="stockAlcohol" class="ui-control" :disabled="!editable || !!busy" required><option value="" disabled>请选择</option><option value="yes">有领用</option><option value="no">未领用</option></select></label>
        <p v-if="busy && busy.includes('识别')" role="status" class="busy-banner upload-progress">{{ busy }} <button type="button" class="ui-btn" @click="stopRecognition = true">本页结束后停止</button></p>
        <label v-if="editable && !compactStage" class="file-picker"><span>上传并识别{{ kinds[selectedStage] }}</span><input :aria-label="`上传并识别${kinds[selectedStage]}`" type="file" accept=".pdf,.jpg,.jpeg,.png,.webp" multiple :disabled="!!busy" @change="upload(selectedStage, $event)" /></label>
        <div class="actions"><button v-if="editable && (!compactStage || stagePages.some(p => p.active && !p.original))" type="button" class="ui-btn" :disabled="!!busy" @click="recognize()">识别本类待处理页面</button><button v-if="editable && selectedStage === 'application' && stagePages.some(p => p.original)" type="button" class="ui-btn" :disabled="!!busy" @click="recognizeApplication">重新识别申请单</button><button v-if="editable && ['invoice', 'menu', 'alcohol'].includes(selectedStage) && page?.kind === selectedStage && page.original" type="button" class="ui-btn" :disabled="!!busy" @click="recognize(page.id)">重新识别当前{{ kinds[selectedStage as ReviewKind] }}</button><span>已复核 {{ stagePages.filter(p => p.active && p.reviewed).length }} / {{ stagePages.filter(p => p.active).length }} 页</span></div>
        <div v-for="p in stagePages" :key="p.id" class="attachment-row"><button type="button" class="page-link" :disabled="!!busy" @click="selectPage(p)">{{ ['invoice', 'menu', 'alcohol'].includes(p.kind) ? invoiceLabel(p.id) + ' · ' + p.filename : p.filename + ' · 第' + p.page_number + '页' }} · {{ !p.active ? '已停用' : p.recognition_error ? (p.reviewed ? '重新识别失败（保留上次已确认内容）' : p.original ? '重新识别失败（保留上次内容）' : '识别失败') : p.reviewed ? '已人工确认' : p.original ? '待人工复核' : '待识别' }}<span v-if="p.recognition_error" class="error"> · {{ p.recognition_error }}</span></button><button v-if="editable && stagePages.find(item => item.file_id === p.file_id)?.id === p.id" type="button" class="delete-attachment" :disabled="!!busy" :aria-label="`删除附件 ${p.filename}`" title="删除整份附件（含全部页面）" @click="deleteAttachment(p)">删除附件</button></div>
        <p v-if="!stagePages.length">尚未上传本类材料。</p>
        <div v-if="editable && selectedStage === 'alcohol' && !stagePages.some(p => p.active)" class="skip-material"><label>不涉及原因<input v-model="skipReason" class="ui-control" maxlength="2000" :disabled="!!busy" placeholder="例如：本次未领用公司酒水" /></label><button type="button" class="ui-btn" :disabled="!!busy || !skipReason.trim()" @click="reviewStage(true)">确认不涉及并保存意见</button></div>
      </section>
      <section v-if="selectedStage !== 'overall'" id="reception-review" class="panel"><h3>{{ compactStage ? `2.人工复核${kinds[selectedStage as ReviewKind]}` : `人工复核 · ${kinds[selectedStage]}` }}</h3><p v-if="!compactStage">只核对是否准确反映原件。申请和菜单人数、金额不一致时，保留各自原值，入库后由规则分析差异。</p><p v-if="!page">点击上方附件页面，查看原件与提取内容。</p><template v-else>
        <details v-if="!['application', 'invoice', 'menu', 'alcohol'].includes(page.kind)" open><summary>附件操作 · {{ page.filename }} · 第{{ page.page_number }}页</summary><div class="actions"><strong>{{ page.filename }} · 第{{ page.page_number }}页</strong><label>材料分类<select :value="page.kind" class="ui-control" :disabled="!editable || !!busy" @change="changeKind(($event.target as HTMLSelectElement).value as MaterialKind)"><option v-for="(label, kind) in classificationKinds" :key="kind" :value="kind">{{ label }}</option></select></label><label>菜单组号（同一菜单续页填相同编号）<input v-model="page.group" class="ui-control" maxlength="80" :disabled="!editable || !!busy" /></label><button v-if="editable" type="button" class="ui-btn" :disabled="!!busy" @click="recognize(page.id)">重新识别本页</button></div>
        <p>同一餐次的菜单续页、对应发票使用相同组号；不同菜单总额不要放在同组。缺失数据留空，确认无优惠或额外酒水时填0。</p></details>

        <div class="comparison" :class="{ 'menu-comparison': page.kind === 'menu' }"><div class="source"><div v-if="!['application', 'invoice', 'menu', 'alcohol'].includes(page.kind)" class="actions"><label>原图缩放 <input v-model.number="zoom" type="range" min="60" max="250" step="10" /> {{ zoom }}%</label><a v-if="imageUrl" :href="imageUrl" target="_blank" rel="noopener">打开原图</a></div><ApplicationPreview v-if="page.kind === 'application'" ref="applicationPreview" :claim-id="claim.id" :pages="applicationPages" :selected-id="page.id" :zoom="100" :busy="!!busy" @select="switchApplicationPage" /><div v-else class="image-scroll"><img v-if="imageUrl" :src="imageUrl" :style="{ width: `${['invoice', 'menu', 'alcohol'].includes(page.kind) ? 100 : zoom}%`, maxWidth: 'none' }" alt="报销附件原件页面" /></div></div><div :key="page.kind === 'application' ? 'merged-application' : page.id" class="extracted"><p v-if="page.kind === 'application'" class="current-application-page">完整申请单 · 已合并 {{ applicationDrafts.length }} 页</p><div v-if="page.kind === 'application' && mergedApplication.conflicts.length" class="error">多页内容存在不同值，请核对后填写：{{ mergedApplication.conflicts.map(key => config?.documents.application.properties?.[key]?.title ?? key).join('、') }}</div><ApplicationForm v-if="page.kind === 'application'" :model-value="mergedApplication.data" :schema="config.documents.application" :disabled="!editable || !!busy" @update:model-value="editApplication" /><template v-else><div v-if="['invoice', 'menu', 'alcohol'].includes(page.kind)" class="invoice-caption"><strong>{{ invoiceLabel(page.id) }} · {{ page.filename }}</strong><label v-if="page.kind === 'menu'">菜单组号（同一菜单续页填相同编号）<input v-model="page.group" class="ui-control" maxlength="80" :disabled="!editable || !!busy" /></label></div><SchemaFields :model-value="page.data" :schema="pageSchema" :root="config.documents[page.kind]" :disabled="!editable || !!busy" @update:model-value="page.data = $event; page.reviewed = false" /></template></div></div>
        <div class="actions"><label v-if="!['application', 'invoice', 'menu', 'alcohol'].includes(page.kind)"><input v-model="page.reviewed" type="checkbox" :disabled="!editable || !!busy || page.kind === 'bundle'" />已对照原件人工复核本页</label><label v-if="!['application', 'invoice', 'menu', 'alcohol'].includes(page.kind)"><input v-model="page.active" type="checkbox" :disabled="!editable || !!busy" />纳入本次审核（取消可停用被替换页面）</label><button v-if="editable" type="button" class="ui-btn ui-btn-primary" :disabled="!!busy" @click="saveReviewedPage">{{ ['application', 'invoice', 'menu', 'alcohol'].includes(page.kind) ? stageReview ? '保存修改并重新审核' : '确认识别内容并审核' : '人工确认并保存，自动审核' }}</button></div>
      </template></section>
      <section v-if="selectedStage !== 'overall'" class="panel material-opinion"><div class="opinion-heading"><h3>{{ kinds[selectedStage] }}审核意见</h3><ApplicationRulesHelp v-if="selectedStage === 'application' || selectedStage === 'invoice' || selectedStage === 'menu' || selectedStage === 'alcohol'" :key="selectedStage" :kind="selectedStage" /><p v-if="stageReview" class="opinion-status" :class="{ error: stageReview.stale }">{{ stageReview.stale ? '材料或依据已修改，下列为历史意见，请重新审核' : '审核意见已保存' }} · {{ stageReview.created_at }}</p></div><template v-if="!stageReview"><p>待审核 · 已复核 {{ stagePages.filter(p => p.active && p.reviewed).length }} / {{ stagePages.filter(p => p.active).length }} 页</p><label><textarea aria-label="系统审核意见" class="ui-control opinion-text" readonly :value="stagePages.some(p => p.active) ? '请逐页核对并点击“确认识别内容并审核”。本类全部有效页面确认后，系统自动生成并保存审核意见。' : '请先上传材料，识别并完成人工复核后，系统自动生成审核意见。'" /></label><details><summary>完整检查明细（待审核）</summary><p>审核完成后显示各项检查结果。</p></details></template><template v-else><label><textarea aria-label="系统审核意见" class="ui-control opinion-text" :value="displayOpinion(stageReview.opinion)" readonly /></label><details><summary>完整检查明细（{{ stageFindings.length }}项）</summary><article v-for="f in stageFindings" :key="f.key" class="material-finding"><strong>{{ f.rule }} · {{ f.title }} · {{ results[f.status] }}</strong><p>{{ f.message }}</p><template v-if="!compactStage"><small>{{ f.source }}</small><button v-for="id in f.pages" :key="id" type="button" class="ui-btn" :disabled="!!busy" @click="openEvidencePage(id)">查看原件页</button></template></article></details><template v-if="!compactStage"><label>人工补充意见<textarea v-model="materialNote" class="ui-control" maxlength="4000" :disabled="!editable || !!busy || stageReview.stale" placeholder="可填写核实说明；不会覆盖系统审核意见" /></label><button v-if="editable" type="button" class="ui-btn" :disabled="!!busy || stageReview.stale || !materialNoteDirty" @click="run('保存补充意见…', saveBoth)">保存补充意见</button></template></template><div class="actions"><button v-if="editable && !compactStage && stagePages.some(p => p.active)" type="button" class="ui-btn" :disabled="!!busy" @click="reviewStage()">{{ stageReview ? '重新审核本类并保存意见' : '审核本类并保存意见' }}</button><button type="button" class="ui-btn" :disabled="!!busy" @click="nextStage">下一步</button></div></section>
      <section v-if="selectedStage === 'overall'" id="reception-info" class="panel"><h3>5. AI 复审</h3>
        <p>综合已确认材料、四类审核结果和人工说明，补充遗漏与跨材料矛盾。材料需修正时，请返回对应单项。</p>
        <details><summary>查看已收集的信息汇总</summary><SchemaFields v-model="info" :schema="summarySchema" :root="config.info" :disabled="true" /></details>
        <details v-if="origins.length"><summary>查看汇总来源</summary><div v-for="([key, origin]) in origins" :key="key" class="origin-row"><strong>{{ config.info.properties?.[key]?.title }}</strong><p>{{ origin.note }}<br />{{ sourceLabel(origin.pages) || '暂无可用来源' }}</p></div></details>
        <ul v-if="claim.overall_issues.length"><li v-for="issue in claim.overall_issues" :key="issue">{{ issue }}</li></ul>
      </section>
      <section v-if="selectedStage === 'overall'" class="panel"><h3>单项审核汇总</h3><details v-for="kind in stageKinds" :key="kind"><summary>{{ stageLabels[kind] }} · {{ claim.material_reviews[kind]?.stale ? '需重新审核' : claim.material_reviews[kind]?.skipped ? '不涉及' : claim.material_reviews[kind] ? '意见已保存' : '未审核' }} · 发现问题 {{ claim.material_reviews[kind]?.findings.filter(f => f.status === 'issue').length ?? 0 }} 项 · 待核实 {{ claim.material_reviews[kind]?.findings.filter(f => f.status === 'review' || f.status === 'incomplete').length ?? 0 }} 项</summary><p style="white-space:pre-wrap">{{ claim.material_reviews[kind]?.opinion }}</p><button type="button" class="ui-btn" :disabled="!!busy" @click="selectStage(kind)">查看单项意见及原件</button></details></section>
      <section v-if="selectedStage === 'overall'" id="reception-results" class="panel"><h3>AI 复审意见</h3><AIReviewControls ref="aiControls" :key="claim.id" :claim="claim" :editable="editable" :disabled="!!busy || !canAnalyze" @ready="receiveAIReview" @running="aiRunning = $event" /><template v-if="currentAudit"><label>系统AI复审意见<textarea class="ui-control opinion-text" :value="displayOpinion(currentAudit.opinion)" readonly /></label><div class="actions"><label>审核记录<select v-model="selectedAudit" class="ui-control" @change="finding = null; releaseEvidence()"><option v-for="a in claim.audits" :key="a.id" :value="a.id">{{ a.created_at }} · {{ a.scope === 'ai_recheck' ? 'AI复审' : '历史整体审核' }} · 数据版本{{ a.version }}</option></select></label><span>规则版本 {{ currentAudit.rule_version }}</span><small v-if="currentAudit.ai_metadata?.model">复审模型 {{ currentAudit.ai_metadata.model }} · 提示词版本 {{ currentAudit.ai_metadata.prompt_version }}</small><span v-if="!latest || currentAudit.stale || currentAudit.scope !== 'ai_recheck'" class="error">{{ currentAudit.scope !== 'ai_recheck' ? '历史整体审核，只读' : '结果已过期；说明变化后请重新复审' }}</span><p v-if="currentAudit.limitations.length" class="error">复审未完整覆盖：{{ currentAudit.limitations.join('；') }}</p></div><div class="actions"><button type="button" class="ui-btn" @click="resultFilter = 'pending'">需处理</button><button type="button" class="ui-btn" @click="resultFilter = 'all'">全部</button><button v-for="item in totals" :key="item.status" type="button" class="ui-btn" @click="resultFilter = item.status">{{ results[item.status] }} {{ item.count }}</button><select v-model="groupFilter" class="ui-control" aria-label="规则分组"><option value="all">全部类别</option><option v-for="(label, key) in { M: '材料', A: '申请', P: '人数时间', F: '金额', I: '发票名称', C: '菜品酒烟', H: '历史', R: '期限对象' }" :key="key" :value="key">{{ label }}</option></select></div>
        <div class="result-layout"><div class="finding-list"><button v-for="f in findings" :key="f.key" type="button" class="finding" :class="[f.status, { selected: finding?.key === f.key }]" :disabled="!!busy" @click="showFinding(f)"><strong>{{ f.rule }} · {{ f.title }}</strong><span>{{ results[f.status] }}{{ f.ai_type === 'new_concern' ? ' · AI新增疑点' : f.ai_type === 'existing_supplement' ? ' · AI补充依据' : f.ai_type === 'explanation_gap' ? ' · 说明待补充' : '' }}{{ f.attention ? ' · 重点关注' : '' }}{{ currentAudit.decisions[f.key] ? ' · 已有处理记录' : '' }}</span><small>{{ f.message }}</small></button></div><article v-if="finding" class="finding-detail"><h4>{{ finding.rule }} · {{ finding.title }}</h4><p>{{ finding.message }}</p><p>依据：{{ finding.source }}</p><p>{{ finding.suggestion }}</p><p v-if="finding.requires_correction" class="error">本项涉及资料不足，请补齐或修正对应材料并重新审核；填写处理说明不能替代缺失资料。</p><div class="evidence-grid"><figure v-for="e in evidence" :key="e.url"><figcaption>{{ e.label }}</figcaption><a :href="e.url" target="_blank" rel="noopener"><img :src="e.url" alt="审核原件证据，点击放大" /></a></figure></div><p v-if="!evidence.length">本项没有可展示的原件页，或属于材料缺失／信息不足。</p><div v-if="currentAudit.decisions[finding.key]" class="decision"><strong>已记录处理：</strong>{{ outcomes[currentAudit.decisions[finding.key]!.outcome] }}<p>{{ currentAudit.decisions[finding.key]!.note }}</p></div><template v-if="editable && latest && currentAudit.can_decide"><label>人工处理<select v-model="outcome" class="ui-control" :disabled="!!busy"><option v-for="(label, key) in outcomes" v-show="key !== 'limited' || finding.limitation" :key="key" :value="key">{{ label }}</option></select></label><label>处理依据／说明<textarea v-model="note" class="ui-control" maxlength="4000" :disabled="!!busy" /></label><button type="button" class="ui-btn ui-btn-primary" :disabled="!!busy || !note.trim() || dirty" @click="saveDecision">记录处理结论</button><p>发现识别错误请先修改材料并重新审核；待补材料不算处理完成。</p></template></article></div>
      </template></section>
      <ReceptionHistory :events="claim.events" :pages="claim.pages" :config="config" />
    </template>
  </section>
</template>

<style scoped>
.reception-header { display:flex; justify-content:space-between; align-items:center; gap:16px; flex-wrap:wrap; }.reception-header h2 { margin:0; }.reception-header > button { margin-left:auto; flex-shrink:0; }.filters > input:first-child { width:320px; max-width:100%; }
.sequence-column { width:64px; text-align:center; vertical-align:middle; }
.invoice-caption { display:grid; gap:12px; margin-bottom:16px; }.invoice-caption label { display:flex; align-items:center; gap:8px; }.invoice-caption input { max-width:160px; }
.opinion-heading { display:flex; align-items:center; gap:8px; margin-bottom:16px; }.opinion-heading h3 { margin:0; }.opinion-heading { flex-wrap:wrap; }.opinion-status { margin:0 0 0 auto; text-align:right; }@media(max-width:600px) { .opinion-status { flex-basis:100%; text-align:left; margin-left:0; } }
.busy-banner { position:sticky; top:65px; z-index:5; padding:12px; border:1px solid var(--primary-600); background:var(--primary-50, #eff6ff); border-radius:8px; }
.upload-progress { position:static; margin:12px 0; }
.stage-navigation { display:grid; grid-template-columns:repeat(6,minmax(0,1fr)); gap:8px; }.stage-navigation button { display:flex; flex-direction:column; gap:8px; padding:12px 8px; border:1px solid var(--gray-200); border-radius:8px; background:white; color:var(--gray-700); cursor:pointer; text-align:left; }.stage-navigation button.active { background:var(--primary-50); border-color:var(--primary-600); color:var(--primary-700); }.opinion-text { min-height:180px; white-space:pre-wrap; }.material-finding p { white-space:pre-wrap; overflow-wrap:anywhere; } .material-finding { border-bottom:1px solid var(--gray-200); padding:12px 0; }.skip-material { display:flex; align-items:end; gap:10px; margin-top:12px; }.skip-material label { flex:1; }@media(max-width:800px) { .stage-navigation { grid-template-columns:repeat(3,minmax(0,1fr)); }.skip-material { flex-direction:column; align-items:stretch; } }

.workflow { padding:12px 0; }.workflow a { color:var(--primary-600, #2563eb); font-weight:600; }.intake-status { padding:12px; background:var(--primary-50, #eff6ff); border-radius:8px; }.origin-row { padding:8px 0; border-bottom:1px solid var(--gray-200); }
.receptions :deep(.ui-btn) { display:inline-flex; align-items:center; justify-content:center; min-height:36px; padding:7px 12px; border:1px solid var(--gray-200, #dbe3ef); border-radius:7px; background:white; color:var(--gray-700, #334155); font:inherit; font-size:13px; cursor:pointer; gap:6px; }
.receptions :deep(.ui-btn-primary) { background:var(--primary-600, #2563eb); border-color:var(--primary-600, #2563eb); color:white; }
.receptions :deep(.ui-btn:disabled) { opacity:.5; cursor:not-allowed; }
.receptions :deep(.ui-btn:focus-visible),.page-link:focus-visible,.delete-attachment:focus-visible,.finding:focus-visible { outline:2px solid #2563eb; outline-offset:3px; }
.receptions { min-width:0; width:100%; }h2 { margin:0; font-size:var(--ui-title-size); } h3 { margin:0 0 12px; } p { color:var(--gray-600); line-height:1.7; }
.panel { padding:18px; margin:14px 0; border:1px solid var(--gray-200); background:white; border-radius:var(--ui-panel-radius); min-width:0; scroll-margin-top:90px; }
.actions,.toolbar,.filters { display:flex; gap:10px; align-items:center; flex-wrap:wrap; }.toolbar { position:sticky; top:0; z-index:3; box-shadow:var(--shadow-sm); }.actions { margin:12px 0; }.filters .ui-control { width:auto; max-width:200px; }
.upload-heading { display:flex; align-items:center; flex-wrap:wrap; gap:16px; margin-bottom:12px; }.upload-heading h3 { margin:0; }.application-file-picker { position:relative; overflow:hidden; flex-shrink:0; }.application-file-picker input { position:absolute; inset:0; width:100%; height:100%; opacity:0; cursor:pointer; }.application-file-picker:focus-within { outline:2px solid #2563eb; outline-offset:2px; }.application-file-picker.disabled { opacity:.5; }.application-file-picker input:disabled { cursor:not-allowed; }
.upload-grid { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:12px; }.upload-slot { border:1px solid var(--gray-200); border-radius:6px; padding:12px; min-width:0; }.upload-slot strong { display:block; margin-bottom:8px; }.file-picker { display:block; margin:12px 0; }.file-picker input { display:block; width:100%; margin-top:8px; }
.attachment-row { display:flex; align-items:center; flex-wrap:wrap; column-gap:32px; border-bottom:1px solid var(--gray-100); }.attachment-row .page-link { flex:0 1 auto; width:auto; min-width:0; max-width:100%; border-bottom:0; }.delete-attachment { flex-shrink:0; padding:8px 0; border:0; background:none; color:var(--primary-700); font:inherit; cursor:pointer; }.delete-attachment:disabled { opacity:.5; cursor:not-allowed; }
.page-link { display:block; text-align:left; width:100%; padding:8px 0; border:0; border-bottom:1px solid var(--gray-100); background:none; color:var(--primary-700); overflow-wrap:anywhere; cursor:pointer; }
.comparison { display:grid; grid-template-columns:minmax(0,1fr) minmax(0,1fr); gap:18px; align-items:start; }.source { position:sticky; top:90px; min-width:0; }.image-scroll { max-height:72vh; overflow:auto; background:var(--gray-50); }.image-scroll img { display:block; }.extracted { min-width:0; max-height:78vh; overflow:auto; padding:4px; }
.result-layout { display:grid; grid-template-columns:minmax(240px,1fr) minmax(0,2fr); gap:16px; }.finding-list { max-height:75vh; overflow:auto; }.finding { display:flex; flex-direction:column; gap:8px; width:100%; text-align:left; border:1px solid var(--gray-200); border-left:4px solid var(--gray-300); border-radius:6px; background:white; padding:12px; margin-bottom:8px; cursor:pointer; }.finding.issue { border-left-color:var(--danger-600); }.finding.review { border-left-color:var(--warning-500, #c08020); }.finding.selected { background:var(--primary-50); }.finding small { color:var(--gray-600); line-height:1.5; }.finding-detail { min-width:0; }
.evidence-grid { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:12px; max-height:65vh; overflow:auto; }figure { margin:0; }figure img { width:100%; }figcaption { font-size:12px; overflow-wrap:anywhere; }.decision { padding:12px; background:var(--gray-50); margin:12px 0; }
textarea { width:100%; min-height:90px; }.table-wrap { overflow:auto; }table { width:100%; border-collapse:collapse; }th,td { text-align:left; padding:12px; border-bottom:1px solid var(--gray-200); white-space:nowrap; }.error { color:var(--danger-600); }.badge { color:var(--danger-600); font-size:12px; }.event { padding:12px 0; border-bottom:1px solid var(--gray-200); }pre { max-height:300px; overflow:auto; white-space:pre-wrap; overflow-wrap:anywhere; }summary { cursor:pointer; font-weight:600; margin-bottom:14px; }label { font-size:13px; }
.menu-comparison > .source { position:static; }
.menu-comparison .image-scroll { max-height:none; overflow:visible; }
.menu-comparison > .extracted { max-height:90vh; overflow:auto; }
.menu-comparison > .extracted::after { content:''; display:block; height:160px; }
.menu-comparison .invoice-caption > label { color:var(--danger-600, #dc2626); }
@media(max-width:1000px) { .upload-grid { grid-template-columns:repeat(2,minmax(0,1fr)); } .result-layout { grid-template-columns:1fr; } }
@media(max-width:640px) { .comparison,.upload-grid,.evidence-grid { grid-template-columns:1fr; }.source,.toolbar { position:static; }.extracted { max-height:none; }.panel { padding:12px; } }
</style>
