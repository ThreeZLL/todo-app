import { ref } from 'vue'
import { defineStore } from 'pinia'
import * as api from '@/api/personalPlan'
import type { PersonalPlanItem, PersonalPlanItemCreate, PersonalPlanItemUpdate, PersonalPlanReorderItem } from '@/types/personalPlan'

export const usePersonalPlanStore = defineStore('personalPlan', () => {
  const items = ref<PersonalPlanItem[]>([])
  const loading = ref(false)
  const error = ref<string | null>(null)

  async function load(startDate: string, endDate: string): Promise<void> {
    loading.value = true
    error.value = null
    try { items.value = await api.fetchPersonalPlanItems(startDate, endDate) }
    catch (e) { error.value = e instanceof Error ? e.message : '加载计划失败' }
    finally { loading.value = false }
  }

  async function create(payload: PersonalPlanItemCreate): Promise<PersonalPlanItem> {
    const item = await api.createPersonalPlanItem(payload)
    items.value.push(item)
    return item
  }

  async function update(id: number, payload: PersonalPlanItemUpdate): Promise<void> {
    const item = await api.updatePersonalPlanItem(id, payload)
    const index = items.value.findIndex((value) => value.id === id)
    if (index !== -1) items.value[index] = item
  }

  async function remove(id: number): Promise<void> {
    await api.deletePersonalPlanItem(id)
    items.value = items.value.filter((item) => item.id !== id)
  }

  async function reorder(values: PersonalPlanReorderItem[]): Promise<void> {
    await api.reorderPersonalPlanItems(values)
    const byId = new Map(values.map((value) => [value.id, value]))
    items.value.forEach((item) => {
      const value = byId.get(item.id)
      if (value) Object.assign(item, value)
    })
  }

  return { items, loading, error, load, create, update, remove, reorder }
})
