<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { fetchSalaryEstimates, saveSalaryEstimates } from '@/api/researchPlan'
import type { SalaryEstimate } from '@/types/researchPlan'
import { usePermissionStore } from '@/stores/permission'
import { showToast } from '@/composables/useToast'
import WorkspaceState from '@/components/ui/WorkspaceState.vue'
const permissions = usePermissionStore()
const dialog = ref<HTMLDialogElement | null>(null)
const rows = ref<SalaryEstimate[]>([])
const original = ref<SalaryEstimate[]>([])
const loading = ref(false)
const saving = ref(false)
const error = ref('')
const feedback = ref('')
const visible = ref(false)
const editable = computed(() => permissions.hasPermission('research_plan:manage'))
const changes = computed(() => rows.value.filter(row => row.is_active && row.amount !== original.value.find(o => o.unit_id === row.unit_id)?.amount))
const dirty = computed(() => changes.value.length > 0)
function message(e: unknown): string { return e instanceof Error ? e.message : '工资预估操作失败' }
async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  feedback.value = ''
  try { rows.value = await fetchSalaryEstimates(); original.value = rows.value.map(row => ({ ...row })) }
  catch (e) { error.value = message(e); showToast(error.value) }
  finally { loading.value = false }
}
async function open(): Promise<void> {
  visible.value = true
  dialog.value?.showModal()
  await load()
}
function canLeave(): boolean {
  return !visible.value || (!saving.value && !loading.value && (!dirty.value || window.confirm('工资预估尚未保存，确定放弃修改吗？')))
}
function close(): void {
  if (!canLeave()) return
  visible.value = false
  rows.value = []
  original.value = []
  dialog.value?.close()
}
async function save(): Promise<void> {
  if (!editable.value || saving.value || !dirty.value) return
  if (changes.value.some(row => row.amount !== null && row.amount !== '' && !/^\d{1,12}(\.\d{1,2})?$/.test(row.amount))) {
    feedback.value = '工资预估须为非负金额，最多保留两位小数；留空表示未填写'
    return
  }
  saving.value = true
  feedback.value = ''
  try {
    rows.value = await saveSalaryEstimates(changes.value.map(row => ({ unit_id: row.unit_id, amount: row.amount === '' ? null : row.amount, version: row.version })))
    original.value = rows.value.map(row => ({ ...row }))
    feedback.value = '工资预估已保存'
  } catch (e) { feedback.value = message(e); showToast(feedback.value) }
  finally { saving.value = false }
}
function beforeUnload(event: BeforeUnloadEvent): void {
  if (visible.value && (dirty.value || saving.value)) { event.preventDefault(); event.returnValue = '' }
}
defineExpose({ open, canLeave })
onMounted(() => window.addEventListener('beforeunload', beforeUnload))
onUnmounted(() => window.removeEventListener('beforeunload', beforeUnload))
</script>
<template>
  <dialog ref="dialog" class="salary-dialog ui-page ui-rollout" aria-labelledby="salary-title" @cancel.prevent="close">
    <form @submit.prevent="save">
      <header><h2 id="salary-title" class="ui-inline-title">建设单位人员工资预估</h2><button type="button" class="ui-button" :disabled="saving || loading" @click="close">关闭</button></header>
      <p class="ui-meta">单位：万元/月。留空表示未填写，0表示预估为零。</p>
      <WorkspaceState v-if="loading" kind="loading" message="正在加载工资预估…" />
      <WorkspaceState v-else-if="error" kind="error" :message="error" retry @retry="load" />
      <WorkspaceState v-else-if="!rows.length" message="暂无建设单位，请先在数据字典中维护建设单位。" />
      <div v-else class="ui-table-scroll"><table class="ui-data-table"><thead><tr><th>序号</th><th>建设单位</th><th>人员工资预估（每月）（万元）</th></tr></thead><tbody>
        <tr v-for="(row, index) in rows" :key="row.unit_id"><td>{{ index + 1 }}</td><td>{{ row.unit_name }}{{ row.is_active ? '' : '（已停用）' }}</td><td><input v-model="row.amount" class="ui-field" type="text" inputmode="decimal" pattern="[0-9]{1,12}(\.[0-9]{1,2})?" :aria-label="`${row.unit_name}人员工资预估（万元/月）`" placeholder="未填写" :disabled="!editable || !row.is_active || saving" /></td></tr>
      </tbody></table></div>
      <p v-if="feedback" role="status">{{ feedback }}</p>
      <footer><span v-if="dirty" class="ui-meta">有未保存修改</span><button v-if="editable" type="submit" class="ui-button ui-button-primary" :disabled="loading || saving || !!error || !dirty">{{ saving ? '保存中…' : '保存' }}</button></footer>
    </form>
  </dialog>
</template>
<style scoped>
.salary-dialog { width: min(720px, calc(100vw - 32px)); max-height: 85vh; margin: auto !important; padding: 20px !important; border: 1px solid var(--gray-200); border-radius: var(--radius-md); color: var(--gray-800); overflow: auto; }
.salary-dialog::backdrop { background: rgb(0 0 0 / 35%); }
header, footer { display: flex; justify-content: space-between; align-items: center; gap: 12px; }
footer { margin-top: 16px; justify-content: flex-end; }
.salary-dialog.ui-page.ui-rollout .ui-data-table { width: 100%; min-width: 0; table-layout: fixed; }
.salary-dialog.ui-page.ui-rollout .ui-data-table th, .salary-dialog.ui-page.ui-rollout .ui-data-table td { padding: 10px; white-space: normal; overflow-wrap: anywhere; }
.salary-dialog th:first-child { width: 50px; }
input { width: 100%; min-width: 100px; }
@media (max-width: 600px) { .salary-dialog { padding: 12px !important; } th, td { padding: 6px; } }
</style>
