<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { fetchWines, createWine, updateWine } from '@/api/reception'
import type { WineEntry, WineKind, WineWrite } from '@/types/reception'
import { showToast } from '@/composables/useToast'
import { usePermissionStore } from '@/stores/permission'

const emit = defineEmits<{ changed: [] }>()
const permission = usePermissionStore()
const editable = computed(() => permission.hasPermission('reception:manage'))
const kinds: Record<WineKind, string> = { white: '白酒', red: '红酒', other: '其他酒类' }
const rows = ref<WineEntry[]>([])
const loading = ref(false)
const saving = ref(false)
const error = ref('')
const editing = ref<WineEntry | null>(null)
const form = ref<WineWrite>({ name: '', specification: '', kind: 'white', bottle_ml: null, bottle_price: null, enabled: true, notes: '' })
const message = (e: unknown): string => e instanceof Error ? e.message : String(e)
function numeric(value: number | string | null): number | null { return value === '' || value == null ? null : Number(value) }
function reset(): void { editing.value = null; form.value = { name: '', specification: '', kind: 'white', bottle_ml: null, bottle_price: null, enabled: true, notes: '' } }
async function load(): Promise<void> {
  loading.value = true; error.value = ''
  try { rows.value = await fetchWines() }
  catch (e) { error.value = '酒水库加载失败：' + message(e) }
  finally { loading.value = false }
}
function edit(row: WineEntry): void {
  editing.value = row
  form.value = { name: row.name, specification: row.specification, kind: row.kind, bottle_ml: row.bottle_ml, bottle_price: row.bottle_price, enabled: row.enabled, notes: row.notes }
}
async function save(): Promise<void> {
  if (!form.value.name.trim()) { showToast('请填写品种'); return }
  const payload: WineWrite = { ...form.value, name: form.value.name.trim(), bottle_ml: numeric(form.value.bottle_ml), bottle_price: numeric(form.value.bottle_price) }
  saving.value = true
  try {
    if (editing.value) await updateWine({ ...editing.value, ...payload })
    else await createWine(payload)
    emit('changed'); reset(); await load(); showToast('已保存酒水库，请重新审核酒水')
  } catch (e) { showToast('保存失败：' + message(e)) }
  finally { saving.value = false }
}
async function toggle(row: WineEntry): Promise<void> {
  if (row.enabled && !confirm(`确定停用“${row.name}”？停用后不参与酒水匹配。`)) return
  saving.value = true
  try { await updateWine({ ...row, enabled: !row.enabled }); emit('changed'); if (editing.value?.id === row.id) reset(); await load() }
  catch (e) { showToast('状态更新失败：' + message(e)) }
  finally { saving.value = false }
}
onMounted(load)
</script>

<template>
  <section class="wine-library">
    <p class="hint">维护公司可领用酒水的品种、规格、容量与售价。审核按「品种＋规格」唯一匹配，酒水库是白酒、红酒限价折算的唯一价格依据；停用记录不参与匹配。</p>
    <form v-if="editable" class="editor" @submit.prevent="save">
      <label>品种<input v-model="form.name" required maxlength="200" :disabled="saving" /></label>
      <label>规格<input v-model="form.specification" maxlength="100" placeholder="如 52°500ml" :disabled="saving" /></label>
      <label>酒水类型<select v-model="form.kind" :disabled="saving"><option v-for="(label, value) in kinds" :key="value" :value="value">{{ label }}</option></select></label>
      <label>单瓶容量（毫升）<input v-model="form.bottle_ml" type="number" min="1" step="any" :disabled="saving" /></label>
      <label>单瓶售价（元）<input v-model="form.bottle_price" type="number" min="0" step="any" :disabled="saving" /></label>
      <label>状态<select v-model="form.enabled" :disabled="saving"><option :value="true">启用</option><option :value="false">停用</option></select></label>
      <label class="wide">备注<input v-model="form.notes" maxlength="1000" :disabled="saving" /></label>
      <div class="actions"><button type="submit" class="active" :disabled="saving || loading">{{ saving ? '保存中…' : editing ? '保存修改' : '新增' }}</button><button type="button" :disabled="saving" @click="reset">{{ editing ? '取消' : '清空' }}</button></div>
    </form>
    <div class="actions"><span>共 {{ rows.length }} 条</span><button type="button" :disabled="loading || saving" @click="load">刷新</button></div>
    <p v-if="loading" role="status">加载中…</p><p v-else-if="error" role="alert">{{ error }}</p>
    <div v-else class="table-wrap"><table><thead><tr><th>品种</th><th>规格</th><th>类型</th><th>单瓶容量（ml）</th><th>单瓶售价（元）</th><th>状态</th><th>备注</th><th>操作</th></tr></thead><tbody>
      <tr v-for="row in rows" :key="row.id"><td>{{ row.name }}</td><td>{{ row.specification || '—' }}</td><td>{{ kinds[row.kind] }}</td><td>{{ row.bottle_ml ?? '—' }}</td><td>{{ row.bottle_price ?? '—' }}</td><td>{{ row.enabled ? '启用' : '停用' }}</td><td>{{ row.notes || '—' }}</td><td><div v-if="editable" class="actions"><button type="button" :disabled="saving" @click="edit(row)">编辑</button><button type="button" :disabled="saving" @click="toggle(row)">{{ row.enabled ? '停用' : '启用' }}</button></div><span v-else>只读</span></td></tr>
      <tr v-if="!rows.length"><td colspan="8">暂无酒水库记录，请先新增品种与售价。</td></tr>
    </tbody></table></div>
  </section>
</template>

<style scoped>
.wine-library { display:grid; gap:16px; min-width:0; color:var(--gray-800, #1e293b); font-size:14px; }
.actions { display:flex; gap:8px; align-items:center; flex-wrap:wrap; }
.editor { display:grid; grid-template-columns:repeat(3, minmax(160px, 1fr)); align-items:end; gap:12px; padding:16px; background:var(--gray-50, #f8fafc); border-radius:8px; }
.editor .wide { grid-column:1 / -1; }
label { display:grid; gap:6px; min-width:0; }
input, select { box-sizing:border-box; width:100%; min-height:36px; border:1px solid var(--gray-200, #e2e8f0); border-radius:6px; padding:6px 10px; color:inherit; background:white; font:inherit; }
button { min-height:34px; padding:6px 12px; border:1px solid var(--gray-200, #e2e8f0); border-radius:6px; background:white; color:inherit; cursor:pointer; font:inherit; }
button.active { background:var(--primary-600, #2563eb); border-color:var(--primary-600, #2563eb); color:white; }
button:disabled { opacity:.5; cursor:default; }
button:focus-visible, input:focus-visible, select:focus-visible { outline:2px solid var(--primary-600, #2563eb); outline-offset:2px; }
.hint { margin:0; color:var(--gray-600, #475569); }
.table-wrap { overflow-x:auto; }
table { width:100%; min-width:900px; border-collapse:collapse; }
th, td { padding:10px 12px; border-bottom:1px solid var(--gray-200, #e2e8f0); text-align:left; overflow-wrap:anywhere; }
th { background:var(--gray-50, #f8fafc); }
@media(max-width:800px) { .editor { grid-template-columns:1fr; } }
</style>
