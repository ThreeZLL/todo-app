<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { fetchWildlifeTerms, createWildlifeTerm, updateWildlifeTerm } from '@/api/wildlife'
import type { WildlifeLibrary, WildlifeEntry, WildlifeWrite } from '@/types/wildlife'
import { showToast } from '@/composables/useToast'
import { usePermissionStore } from '@/stores/permission'

const emit = defineEmits<{ changed: [] }>()
const permission = usePermissionStore()
const editable = computed(() => permission.hasPermission('reception:manage'))
const library = ref<WildlifeLibrary>('risk')
const tabs: { key: WildlifeLibrary; label: string }[] = [{ key: 'risk', label: '保护及禁食动物' }, { key: 'exclusion', label: '菜名误报排除' }]
const nameLabel = computed(() => library.value === 'risk' ? '标准名称' : '菜单名称')
const rows = ref<WildlifeEntry[]>([])
const loading = ref(false)
const saving = ref(false)
const error = ref('')
const query = ref('')
const page = ref(1)
const editing = ref<WildlifeEntry | null>(null)
const name = ref('')
const aliases = ref('')
const enabled = ref(true)
const filtered = computed(() => rows.value.filter(row => row.library === library.value && [row.name, ...row.aliases].join(' ').toLowerCase().includes(query.value.trim().toLowerCase())))
const pages = computed(() => Math.max(1, Math.ceil(filtered.value.length / 15)))
const visible = computed(() => filtered.value.slice((page.value - 1) * 15, page.value * 15))
function reset(): void { editing.value = null; name.value = ''; aliases.value = ''; enabled.value = true }
watch(library, () => { reset(); query.value = ''; page.value = 1 })
watch(query, () => { page.value = 1 })
const message = (e: unknown): string => e instanceof Error ? e.message : String(e)
async function load(): Promise<void> {
  loading.value = true; error.value = ''
  try { rows.value = await fetchWildlifeTerms(); page.value = Math.min(page.value, pages.value) }
  catch (e) { error.value = '词库加载失败：' + message(e) }
  finally { loading.value = false }
}
function edit(row: WildlifeEntry): void { editing.value = row; name.value = row.name; aliases.value = row.aliases.join('，'); enabled.value = row.enabled }
async function save(): Promise<void> {
  const words = [...new Set(aliases.value.split(/[\n,，;；]+/).map(v => v.trim()).filter(Boolean))]
  if (!name.value.trim() || words.length > 120 || words.some(v => v.length > 80)) { showToast('请填写名称；别名最多120个，每个最多80字'); return }
  const payload: WildlifeWrite = { library: library.value, name: name.value.trim(), aliases: words, enabled: enabled.value }
  saving.value = true
  try {
    if (editing.value) await updateWildlifeTerm({ ...editing.value, ...payload })
    else await createWildlifeTerm(payload)
    emit('changed'); reset(); await load(); showToast('已保存，请重新审核菜单')
  } catch (e) { showToast('保存失败：' + message(e)) }
  finally { saving.value = false }
}
async function toggle(row: WildlifeEntry): Promise<void> {
  if (row.enabled && !confirm(`确定停用“${row.name}”？`)) return
  saving.value = true
  try { await updateWildlifeTerm({ ...row, enabled: !row.enabled }); emit('changed'); if (editing.value?.id === row.id) reset(); await load() }
  catch (e) { showToast('状态更新失败：' + message(e)) }
  finally { saving.value = false }
}
onMounted(load)
</script>

<template>
  <section class="wildlife-dictionary">
    <nav class="actions" aria-label="词库分类"><button v-for="tab in tabs" :key="tab.key" type="button" :class="{ active: library === tab.key }" :aria-pressed="library === tab.key" :disabled="saving" @click="library = tab.key">{{ tab.label }}</button></nav>
    <p class="hint">先排除菜单名称或别名对应的文字，再匹配动物标准名称或别名；仅启用词条生效，命中后提示核实。</p>
    <form v-if="editable" class="editor" @submit.prevent="save">
      <label>{{ nameLabel }}<input v-model="name" required maxlength="80" :disabled="saving" /></label>
      <label>别名（逗号分隔）<input v-model="aliases" :disabled="saving" /></label>
      <label>状态<select v-model="enabled" :disabled="saving"><option :value="true">启用</option><option :value="false">停用</option></select></label>
      <div class="actions"><button type="submit" class="active" :disabled="saving || loading">{{ saving ? '保存中…' : editing ? '保存修改' : '新增' }}</button><button type="button" :disabled="saving" @click="reset">{{ editing ? '取消' : '清空' }}</button></div>
    </form>
    <div class="actions"><label class="search">搜索<input v-model="query" placeholder="名称或别名" /></label><button type="button" :disabled="loading || saving" @click="load">刷新</button></div>
    <p v-if="loading" role="status">加载中…</p><p v-else-if="error" role="alert">{{ error }}</p>
    <template v-else>
      <div class="table-wrap"><table><thead><tr><th>{{ nameLabel }}</th><th>别名</th><th>状态</th><th>操作</th></tr></thead><tbody>
        <tr v-for="row in visible" :key="row.id"><td>{{ row.name }}</td><td>{{ row.aliases.join('、') || '—' }}</td><td>{{ row.enabled ? '启用' : '停用' }}</td><td><div v-if="editable" class="actions"><button type="button" :disabled="saving" @click="edit(row)">编辑</button><button type="button" :disabled="saving" @click="toggle(row)">{{ row.enabled ? '停用' : '启用' }}</button></div><span v-else>只读</span></td></tr>
        <tr v-if="!visible.length"><td colspan="4">暂无匹配词条</td></tr>
      </tbody></table></div>
      <div class="actions"><span>共 {{ filtered.length }} 条，第 {{ page }} / {{ pages }} 页</span><button type="button" :disabled="page <= 1" @click="page--">上一页</button><button type="button" :disabled="page >= pages" @click="page++">下一页</button></div>
    </template>
  </section>
</template>

<style scoped>
.wildlife-dictionary { display:grid; gap:16px; min-width:0; color:var(--gray-800, #1e293b); font-size:14px; }
.actions { display:flex; gap:8px; align-items:center; flex-wrap:wrap; }
.editor { display:grid; grid-template-columns:minmax(160px, 1fr) minmax(220px, 2fr) 100px auto; align-items:end; gap:12px; padding:16px; background:var(--gray-50, #f8fafc); border-radius:8px; }
label { display:grid; gap:6px; min-width:0; }
input, select { box-sizing:border-box; width:100%; min-height:36px; border:1px solid var(--gray-200, #e2e8f0); border-radius:6px; padding:6px 10px; color:inherit; background:white; font:inherit; }
button { min-height:34px; padding:6px 12px; border:1px solid var(--gray-200, #e2e8f0); border-radius:6px; background:white; color:inherit; cursor:pointer; font:inherit; }
button.active { background:var(--primary-600, #2563eb); border-color:var(--primary-600, #2563eb); color:white; }
button:disabled { opacity:.5; cursor:default; }
button:focus-visible, input:focus-visible, select:focus-visible { outline:2px solid var(--primary-600, #2563eb); outline-offset:2px; }
.hint { margin:0; color:var(--gray-600, #475569); }
.search { flex:1; max-width:420px; }
.table-wrap { overflow-x:auto; }
table { width:100%; min-width:560px; border-collapse:collapse; table-layout:fixed; }
th, td { padding:12px; border-bottom:1px solid var(--gray-200, #e2e8f0); text-align:left; overflow-wrap:anywhere; }
th { background:var(--gray-50, #f8fafc); } th:nth-child(1) { width:25%; } th:nth-child(2) { width:40%; } th:nth-child(3) { width:10%; } th:nth-child(4) { width:25%; }
@media(max-width:800px) { .editor { grid-template-columns:1fr; } }
</style>
