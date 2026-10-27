<script setup lang="ts">
import { computed, toRaw } from 'vue'
import type { FormData, JsonValue } from '@/types/reception'

const props = defineProps<{ modelValue: JsonValue | undefined; secondaryModelValue?: JsonValue; title: string; disabled: boolean; approval?: boolean; originalLayout?: boolean; defaultCompany?: string }>()
const emit = defineEmits<{ 'update:modelValue': [value: FormData[]]; 'update:secondaryModelValue': [value: FormData[]] }>()
function records(value: JsonValue | undefined): FormData[] {
  return Array.isArray(value) ? value.filter((r): r is FormData => r !== null && typeof r === 'object' && !Array.isArray(r)) : []
}
const primaryRows = computed(() => records(props.modelValue))
const secondaryRows = computed(() => records(props.secondaryModelValue))
const rows = computed(() => [...primaryRows.value, ...secondaryRows.value])
const keys = new WeakMap<object, number>()
let sequence = 0
function rowKey(row: FormData): number {
  const raw = toRaw(row)
  if (!keys.has(raw)) keys.set(raw, ++sequence)
  return keys.get(raw)!
}
function edit(index: number, key: string, value: JsonValue): void {
  const updated = rows.value.map((row, i) => {
    if (i !== index) return row
    const next = { ...row, [key]: value }
    if (!props.approval && !row.organization && props.defaultCompany && key !== 'organization') next.organization = props.defaultCompany
    keys.set(next, rowKey(row))
    return next
  })
  // 同表展示，编辑仍写回原字段，保留历史记录的审核语义。
  if (index < primaryRows.value.length) emit('update:modelValue', updated.slice(0, primaryRows.value.length))
  else emit('update:secondaryModelValue', updated.slice(primaryRows.value.length))
}
function add(): void {
  emit('update:modelValue', [...primaryRows.value, props.approval
    ? { person: '', at: null, opinion: '', node: '', approved: 'unknown', required: false }
    : { name: '', position: '', organization: props.defaultCompany ?? '', identity: '' }])
}
function remove(index: number): void {
  if (index < primaryRows.value.length) emit('update:modelValue', primaryRows.value.filter((_, i) => i !== index))
  else emit('update:secondaryModelValue', secondaryRows.value.filter((_, i) => i !== index - primaryRows.value.length))
}
function input(index: number, key: string, event: Event): void {
  const value = (event.target as HTMLInputElement).value
  edit(index, key, key === 'at' && !value ? null : value)
}
</script>

<template>
  <section class="application-table">
    <header><h4>{{ title }}</h4><button type="button" class="ui-btn" :disabled="disabled || primaryRows.length >= (approval ? 100 : 200)" @click="add">添加{{ approval ? '审批记录' : '人员' }}</button></header>
    <div class="table-scroll" tabindex="0" :aria-label="title">
      <table>
        <thead><tr><th v-if="!approval" class="sequence-cell" scope="col">序号</th><th scope="col">人员姓名</th><th scope="col">{{ approval ? '时间' : '职务' }}</th><th v-if="approval || !originalLayout" scope="col">{{ approval ? '审批意见' : '公司' }}</th><th scope="col">操作</th></tr></thead>
        <tbody>
          <tr v-for="(row, index) in rows" :key="rowKey(row)">
            <td v-if="!approval" class="sequence-cell">{{ index + 1 }}</td>
            <td><input class="ui-control" :aria-label="`${title}第${index + 1}行人员姓名`" :value="row[approval ? 'person' : 'name'] ?? ''" maxlength="100" :disabled="disabled" @input="input(index, approval ? 'person' : 'name', $event)" /></td>
            <template v-if="approval">
              <td><input class="ui-control time" type="datetime-local" step="1" :aria-label="`${title}第${index + 1}行时间`" :value="row.at ?? ''" :disabled="disabled" @input="input(index, 'at', $event)" /></td>
              <td><textarea class="ui-control" :aria-label="`${title}第${index + 1}行审批意见`" :value="String(row.opinion ?? '')" maxlength="500" :disabled="disabled" @input="input(index, 'opinion', $event)" /></td>
            </template>
            <template v-else>
              <td><input class="ui-control" :aria-label="`${title}第${index + 1}行职务`" :value="row.position ?? ''" maxlength="100" :disabled="disabled" @input="input(index, 'position', $event)" /></td>
              <td v-if="!originalLayout"><input class="ui-control company" :aria-label="`${title}第${index + 1}行公司`" :value="row.organization || defaultCompany || ''" maxlength="200" :disabled="disabled" @input="input(index, 'organization', $event)" /></td>
            </template>
            <td><button type="button" class="ui-btn" :aria-label="`移除${title}第${index + 1}行`" :disabled="disabled" @click="remove(index)">移除</button></td>
          </tr>
          <tr v-if="!rows.length"><td :colspan="approval || originalLayout ? 4 : 5">暂无记录，可添加补充。</td></tr>
        </tbody>
      </table>
    </div>
    <details v-if="rows.length && !approval && !originalLayout"><summary>人员标识（同名核实时填写）</summary>
      <div v-for="(row, index) in rows" :key="rowKey(row)" class="extra-row">
        <strong>{{ index + 1 }}. {{ row.name || '未填写姓名' }}</strong>
        <label>人员标识<input class="ui-control" :value="row.identity ?? ''" maxlength="100" :disabled="disabled" @input="input(index, 'identity', $event)" /></label>
      </div>
    </details>
  </section>
</template>

<style scoped>
.application-table { margin-top:20px; min-width:0; } header { display:flex; align-items:center; justify-content:space-between; gap:8px; margin-bottom:10px; } h4 { margin:0; }
.table-scroll { overflow-x:auto; } table { width:100%; border-collapse:collapse; font-size:13px; } th,td { padding:7px; text-align:left; border:1px solid var(--gray-200); vertical-align:top; } th { background:var(--gray-50); white-space:nowrap; }
.application-table .sequence-cell { text-align:center; vertical-align:middle; }
.ui-control { width:100%; min-width:90px; } .company { min-width:130px; } .time { min-width:190px; } textarea { min-width:150px; min-height:64px; resize:vertical; }
details { margin-top:10px; } summary { cursor:pointer; font-size:13px; color:var(--gray-600); } .extra-row { display:flex; flex-wrap:wrap; align-items:center; gap:10px; padding:10px 0; } label { font-size:13px; }
</style>
