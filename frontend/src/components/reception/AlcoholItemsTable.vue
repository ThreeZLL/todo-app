<script setup lang="ts">
import type { FormData, JsonValue } from '@/types/reception'
const props = defineProps<{ rows: JsonValue[]; disabled?: boolean }>()
const emit = defineEmits<{ edit: [index: number, row: FormData]; remove: [index: number] }>()
const columns = [
  { key: 'name', title: '品种', numeric: false, maxlength: 200 },
  { key: 'specification', title: '规格', numeric: false, maxlength: 100 },
  { key: 'quantity', title: '领用数量', numeric: true },
  { key: 'return_quantity', title: '退回数量', numeric: true },
] as const
const numericKeys = new Set<string>(['quantity', 'return_quantity'])
function object(row: JsonValue): FormData { return row !== null && typeof row === 'object' && !Array.isArray(row) ? row : {} }
function edit(index: number, key: string, event: Event): void {
  const value = (event.target as HTMLInputElement).value
  const row = { ...object(props.rows[index] ?? null), [key]: value === '' && numericKeys.has(key) ? null : value }
  emit('edit', index, row)
}
</script>
<template>
  <div class="alcohol-items">
    <div class="table-scroll" tabindex="0" aria-label="酒水领料单明细">
      <table>
        <colgroup><col class="col-index" /><col class="col-name" /><col class="col-spec" /><col class="col-quantity" /><col class="col-quantity" /><col class="col-action" /><col class="col-evidence" /></colgroup>
        <thead><tr><th class="ordinal">序号</th><th v-for="column in columns" :key="column.key">{{ column.title }}</th><th>操作</th><th>原文位置／判断依据</th></tr></thead>
        <tbody><tr v-for="(row, index) in rows" :key="index">
          <td class="ordinal">{{ index + 1 }}</td>
          <td v-for="column in columns" :key="column.key" :class="column.key === 'name' ? 'item-name' : 'value-cell'">
            <input class="ui-control" :aria-label="`第${index + 1}项${column.title}`" :type="column.numeric ? 'number' : 'text'" :step="column.numeric ? '0.001' : undefined" :min="column.numeric ? '0' : undefined" :maxlength="column.numeric ? undefined : column.maxlength" :value="String(object(row)[column.key] ?? '')" :disabled="disabled" @input="edit(index, column.key, $event)" />
          </td>
          <td class="action"><button type="button" class="ui-btn" :disabled="disabled" @click="emit('remove', index)">移除</button></td>
          <td class="evidence"><textarea class="ui-control" :aria-label="`第${index + 1}项原文位置／判断依据`" :value="String(object(row).evidence ?? '')" maxlength="1000" :disabled="disabled" @input="edit(index, 'evidence', $event)" /></td>
        </tr></tbody>
      </table>
    </div>
  </div>
</template>
<style scoped>
.alcohol-items { min-width:0; }
.table-scroll { overflow-x:auto; } table { width:100%; table-layout:fixed; border-collapse:collapse; min-width:700px; }
.col-index { width:38px; }.col-name { width:170px; }.col-spec { width:120px; }.col-quantity { width:88px; }.col-action { width:56px; }.col-evidence { width:200px; }
th,td { padding:10px 4px; border-bottom:1px solid var(--gray-200); text-align:left; vertical-align:middle; }
th { position:sticky; top:0; background:var(--gray-50,#f8fafc); z-index:1; white-space:nowrap; }
.ordinal { text-align:center; }.action { text-align:center; }.action button { padding:7px 6px; white-space:nowrap; }
.ui-control { width:100%; min-width:0; padding:8px 6px; box-sizing:border-box; }
textarea { height:40px; min-height:40px; resize:vertical; }
input[type=number] { appearance:textfield; -moz-appearance:textfield; }
input[type=number]::-webkit-inner-spin-button,input[type=number]::-webkit-outer-spin-button { -webkit-appearance:none; margin:0; }
</style>
