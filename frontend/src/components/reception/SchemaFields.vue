<script setup lang="ts">
import { computed, toRaw } from 'vue'
import MenuItemsTable from './MenuItemsTable.vue'
import AlcoholItemsTable from './AlcoholItemsTable.vue'
import type { FormSchema, JsonValue, FormData } from '@/types/reception'
import { resolveSchema, emptyValue, valueLabels } from '@/utils/receptionForm'
defineOptions({ name: 'SchemaFields' })
const props = defineProps<{ schema: FormSchema; root: FormSchema; modelValue: FormData; disabled?: boolean; singleLineFields?: string[]; fullWidthFields?: string[] }>()
const emit = defineEmits<{ 'update:modelValue': [value: FormData] }>()
const fields = computed(() => Object.entries(props.schema.properties ?? {}).sort(([a], [b]) => Number(a === 'raw_text') - Number(b === 'raw_text')))
const keys = new WeakMap<object, string>()
let sequence = 0
function rowKey(row: JsonValue): string {
  if (row === null || typeof row !== 'object') return String(row)
  const raw = toRaw(row)
  if (!keys.has(raw)) keys.set(raw, `row-${++sequence}`)
  return keys.get(raw)!
}
function schemaOf(schema: FormSchema): FormSchema { return resolveSchema(schema, props.root) }
function shownValue(key: string): JsonValue { return props.modelValue[key] ?? (props.schema.properties?.[key]?.menuSummary ? 0 : '') }
function update(key: string, value: JsonValue): void { emit('update:modelValue', { ...props.modelValue, [key]: value }) }
function array(key: string): JsonValue[] { return Array.isArray(props.modelValue[key]) ? props.modelValue[key] as JsonValue[] : [] }
function object(value: JsonValue): FormData { return value !== null && typeof value === 'object' && !Array.isArray(value) ? value : {} }
function add(key: string, schema: FormSchema): void { update(key, [...array(key), emptyValue(schema.items ?? {}, props.root)]) }
function editRow(key: string, index: number, value: FormData): void { const rows = [...array(key)]; keys.set(toRaw(value), rowKey(rows[index] ?? null)); rows[index] = value; update(key, rows) }
function remove(key: string, index: number): void { if (window.confirm('移除此项？保存后仍保留历史修改记录。')) update(key, array(key).filter((_, i) => i !== index)) }
function input(key: string, field: FormSchema, event: Event): void {
  const value = (event.target as HTMLInputElement).value
  const type = schemaOf(field).type
  update(key, value === '' ? (field.anyOf?.some(s => s.type === 'null') ? null : '') : type === 'integer' ? Number(value) : value)
}
const totals = computed(() => {
  let cents = 0n, missing = 0
  for (const row of array('items')) {
    const value = String(object(row).amount ?? '')
    if (!/^\d+(\.\d{1,2})?$/.test(value)) { missing++; continue }
    const [whole, fraction = ''] = value.split('.')
    cents += BigInt(whole! + fraction.padEnd(2, '0'))
  }
  return { amount: `${cents / 100n}.${String(cents % 100n).padStart(2, '0')}`, missing }
})
</script>
<template>
  <div class="schema-fields">
    <template v-for="([key, field]) in fields" :key="key">
      <p v-if="field.menuSummary" class="wide menu-totals">共 {{ array('items').length }} 项；行金额{{ totals.missing ? '已填写部分' : '' }}合计：{{ totals.amount }} 元<span v-if="totals.missing">（{{ totals.missing }} 项金额未填写）</span></p>
      <section v-if="schemaOf(field).type === 'array'" class="wide array-field">
        <header><strong>{{ field.title }}</strong><button type="button" class="ui-btn" :disabled="disabled || array(key).length >= (field.maxItems ?? 300)" @click="add(key, schemaOf(field))">{{ field.menuTable ? '添加一行' : '添加' }}</button></header>
        <p v-if="!array(key).length" class="muted">暂无记录，可人工补充。</p>
        <AlcoholItemsTable v-if="field.alcoholTable" :rows="array(key)" :disabled="disabled" @edit="(index, row) => editRow(key, index, row)" @remove="index => remove(key, index)" />
        <MenuItemsTable v-else-if="field.menuTable" :rows="array(key)" :disabled="disabled" @edit="(index, row) => editRow(key, index, row)" @remove="index => remove(key, index)" />
        <template v-else><details v-for="(row, index) in array(key)" :key="rowKey(row)" class="row-editor">
          <summary>第 {{ index + 1 }} 项 · {{ object(row).name || object(row).node || '未命名' }} <span v-if="object(row).amount != null && object(row).amount !== ''"> · 金额 {{ object(row).amount }}</span></summary>
          <SchemaFields :schema="schemaOf(schemaOf(field).items ?? {})" :root="root" :model-value="object(row)" :disabled="disabled" @update:model-value="editRow(key, index, $event)" />
          <button type="button" class="ui-btn" :disabled="disabled" @click="remove(key, index)">移除此项</button>
        </details></template>
      </section>
      <label v-else-if="schemaOf(field).type === 'boolean'" class="checkbox"><input type="checkbox" :checked="modelValue[key] === true" :disabled="disabled" @change="update(key, ($event.target as HTMLInputElement).checked)" />{{ field.title }}</label>
      <label v-else-if="schemaOf(field).enum">{{ field.title }}<select class="ui-control" :value="modelValue[key] ?? 'unknown'" :disabled="disabled" @change="input(key, field, $event)"><option v-for="value in schemaOf(field).enum" :key="value" :value="value">{{ valueLabels[value] ?? value }}</option></select></label>
      <details v-else-if="key === 'raw_text'" class="wide"><summary>{{ field.title }}</summary><textarea class="ui-control" :value="String(modelValue[key] ?? '')" :maxlength="field.maxLength" :disabled="disabled" :aria-label="field.title" @input="input(key, field, $event)" /></details>
      <label v-else-if="(field.maxLength ?? 0) >= 500 && !singleLineFields?.includes(key)" class="wide">{{ field.title }}<textarea class="ui-control" :value="String(modelValue[key] ?? '')" :maxlength="field.maxLength" :disabled="disabled" @input="input(key, field, $event)" /></label>
      <label v-else :class="{ wide: fullWidthFields?.includes(key) }">{{ field.title }}<input class="ui-control" :type="schemaOf(field).format === 'date-time' ? 'datetime-local' : schemaOf(field).format === 'date' ? 'date' : schemaOf(field).format === 'time' ? 'time' : schemaOf(field).type === 'integer' || schemaOf(field).type === 'number' ? 'number' : 'text'" :step="schemaOf(field).type === 'integer' ? '1' : 'any'" :min="schemaOf(field).minimum" :max="schemaOf(field).maximum" :maxlength="field.maxLength" :value="shownValue(key)" :readonly="field.readOnly" :disabled="disabled" @input="input(key, field, $event)" /><small v-if="field.description">{{ field.description }}</small></label>
    </template>
  </div>
</template>
<style scoped>
.menu-totals { margin:8px 0 0; white-space:nowrap; overflow-x:auto; color:var(--gray-600); }
.schema-fields { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:12px; min-width:0; }
label { display:flex; flex-direction:column; gap:5px; font-size:13px; color:var(--gray-700); min-width:0; }
.wide { grid-column:1 / -1; min-width:0; }.checkbox { flex-direction:row; align-items:center; }
.ui-control { width:100%; min-width:0; } textarea { min-height:85px; resize:vertical; }
details textarea { min-height:180px; } header { display:flex; align-items:center; justify-content:space-between; margin:10px 0; }
.row-editor { border:1px solid var(--gray-200); border-radius:6px; padding:10px; margin:8px 0; }
summary { cursor:pointer; color:var(--gray-800); overflow-wrap:anywhere; }.row-editor[open] summary { margin-bottom:14px; }
.muted,small { color:var(--gray-500); } @media(max-width:640px) { .menu-totals { margin:8px 0 0; white-space:nowrap; overflow-x:auto; color:var(--gray-600); }
.schema-fields { grid-template-columns:1fr; } }
</style>
