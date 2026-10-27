<script setup lang="ts">
import type { FormData, FormSchema } from '@/types/reception'
import SchemaFields from './SchemaFields.vue'
import ApplicationTable from './ApplicationTable.vue'
import ApplicationAlcoholTable from './ApplicationAlcoholTable.vue'

const props = defineProps<{ modelValue: FormData; schema: FormSchema; disabled: boolean }>()
const emit = defineEmits<{ 'update:modelValue': [value: FormData] }>()
const basic = ['reception_location', 'related_process', 'department', 'applicant', 'application_date', 'number', 'reason', 'organization', 'reception_contact', 'customer_contact']
const labels: Record<string, string> = { department: '申办部门', applicant: '申办人', number: '编号', reason: '招待事由', organization: '招待单位', guests: '招待人数', hosts: '陪餐人数', uses_alcohol: '酒水使用', reception_date: '就餐日期', dining_time: '就餐时间' }
const sections = [
  { title: '住宿', fields: ['accommodation', 'accommodation_location', 'accommodation_count', 'accommodation_budget'] },
  { title: '车辆', fields: ['transfer_location', 'car_rental', 'car_rental_budget'] },
  { title: '纪念品', fields: ['souvenir_name', 'souvenir_count', 'souvenir_budget'] },
  { title: '接待要求', fields: ['level', 'welcome_location'] },
  { title: '就餐需求', fields: ['reception_date', 'dining_time', 'meal', 'estimated_meal_amount', 'guests', 'hosts', 'uses_alcohol', 'estimated_alcohol_amount'] },
  { title: '预估费用汇总', fields: ['estimated_total_amount', 'settlement_department'] },
]
function subset(fields: string[]): FormSchema {
  return { ...props.schema, properties: Object.fromEntries(fields.flatMap(key => props.schema.properties?.[key] ? [[key, { ...props.schema.properties[key]!, title: labels[key] ?? props.schema.properties[key]!.title }]] : [])) }
}
function update(data: FormData): void {
  // 餐费原始字段明确修改时同步旧审核字段；原表总费用始终独立保存。
  if (data.estimated_meal_amount !== props.modelValue.estimated_meal_amount) data = { ...data, budget: data.estimated_meal_amount ?? null, budget_scope: 'meal' }
  emit('update:modelValue', data)
}
</script>

<template>
  <div class="application-form">
    <SchemaFields :model-value="modelValue" :schema="subset(basic)" :single-line-fields="['related_process']" :full-width-fields="['organization']" :root="schema" :disabled="disabled" @update:model-value="update" />
    <SchemaFields v-if="modelValue.related_process" :model-value="modelValue" :schema="subset(['related_process_verified', 'filing_evidence'])" :root="schema" :disabled="disabled" @update:model-value="update" />
    <ApplicationTable title="招待人员" original-layout :model-value="modelValue.guest_list" :default-company="String(modelValue.organization ?? '')" :disabled="disabled" @update:model-value="update({ ...modelValue, guest_list: $event })" />
    <ApplicationTable title="陪同人员" original-layout :model-value="modelValue.host_list" :disabled="disabled" @update:model-value="update({ ...modelValue, host_list: $event })" />
    <section v-for="section in sections" :key="section.title" class="form-section">
      <h4>{{ section.title }}</h4>
      <SchemaFields :model-value="modelValue" :schema="subset(section.fields)" :root="schema" :disabled="disabled" @update:model-value="update" />
    </section>
    <ApplicationAlcoholTable :model-value="modelValue.alcohol_items" :disabled="disabled" @update:model-value="update({ ...modelValue, alcohol_items: $event })" />
    <section class="form-section">
      <h4>实际用餐情况</h4>
      <SchemaFields :model-value="modelValue" :schema="subset(['actual_meal_amount', 'alcohol_return', 'alcohol_return_quantity'])" :root="schema" :disabled="disabled" @update:model-value="update" />
    </section>
    <ApplicationTable title="拟办意见/领导批示" approval :model-value="modelValue.approvals" :secondary-model-value="modelValue.filing_records" :disabled="disabled" @update:model-value="update({ ...modelValue, approvals: $event })" @update:secondary-model-value="update({ ...modelValue, filing_records: $event })" />
  </div>
</template>

<style scoped>
h4 { margin:0 0 12px; } .form-section { border-top:1px solid var(--gray-200); margin-top:20px; padding-top:16px; }
</style>
