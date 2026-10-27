<script setup lang="ts">
import { computed } from 'vue'
import type { FormData, JsonValue } from '@/types/reception'
const props = defineProps<{ modelValue: JsonValue | undefined; disabled: boolean }>()
const emit = defineEmits<{ 'update:modelValue': [value: FormData[]] }>()
const rows = computed(() => Array.isArray(props.modelValue) ? props.modelValue.filter((r): r is FormData => r !== null && typeof r === 'object' && !Array.isArray(r)) : [])
const columns = [
  { key: 'alcohol_type', title: '酒水类型', money: false, limit: 100 },
  { key: 'brand', title: '品牌', money: false, limit: 200 },
  { key: 'unit_price', title: '单价', money: true, limit: 30 },
  { key: 'quantity', title: '数量', money: true, limit: 30 },
  { key: 'remark', title: '备注', money: false, limit: 1000 },
  { key: 'amount', title: '合计', money: true, limit: 30 },
]
function edit(index: number, key: string, numeric: boolean, event: Event): void {
  const value = (event.target as HTMLInputElement).value
  emit('update:modelValue', rows.value.map((row, i) => i === index ? { ...row, [key]: numeric && !value ? null : value } : row))
}
function add(): void { emit('update:modelValue', [...rows.value, { alcohol_type: '', brand: '', unit_price: null, quantity: null, remark: '', amount: null, name: '', specification: '' }]) }
</script>

<template>
  <section class="alcohol-table"><header><h4>酒水明细表</h4><button type="button" class="ui-btn" :disabled="disabled || rows.length >= 100" @click="add">添加酒水</button></header>
    <div class="table-scroll" tabindex="0" aria-label="酒水明细表"><table><colgroup><col class="number-col" /><col class="type-col" /><col class="brand-col" /><col class="numeric-col" /><col class="numeric-col" /><col class="remark-col" /><col class="numeric-col" /><col class="action-col" /></colgroup><thead><tr><th>序号</th><th v-for="column in columns" :key="column.key">{{ column.title }}</th><th>操作</th></tr></thead>
      <tbody><tr v-for="(row, index) in rows" :key="index"><td>{{ index + 1 }}</td><td v-for="column in columns" :key="column.key"><input class="ui-control" :aria-label="`酒水明细第${index + 1}行${column.title}`" :value="row[column.key] ?? ''" :maxlength="column.limit" :inputmode="column.money ? 'decimal' : 'text'" :disabled="disabled" @input="edit(index, column.key, column.money, $event)" /></td><td><button type="button" class="ui-btn" :disabled="disabled" :aria-label="`移除酒水第${index + 1}行`" @click="emit('update:modelValue', rows.filter((_, i) => i !== index))">移除</button></td></tr><tr v-if="!rows.length"><td :colspan="columns.length + 2">暂无记录，可添加补充。</td></tr></tbody>
    </table></div>
  </section>
</template>

<style scoped>
.alcohol-table { margin-top:20px; min-width:0; } header { display:flex; align-items:center; justify-content:space-between; margin-bottom:10px; } h4 { margin:0; }.table-scroll { overflow-x:auto; } table { width:100%; min-width:720px; table-layout:fixed; border-collapse:collapse; font-size:13px; } th,td { border:1px solid var(--gray-200); padding:7px; text-align:left; } th { background:var(--gray-50); white-space:nowrap; } input { width:100%; min-width:0; }
.number-col { width:48px; } .type-col { width:12%; } .brand-col { width:23%; } .numeric-col { width:11%; } .remark-col { width:21%; } .action-col { width:72px; }
</style>
