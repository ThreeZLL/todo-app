import { ref } from 'vue'
import { defineStore } from 'pinia'
import * as api from '@/api/memo'
import type { Memo, MemoCreate, MemoUpdate } from '@/types/memo'

export const useMemoStore = defineStore('memo', () => {
  const items = ref<Memo[]>([])
  const loading = ref(false)
  const error = ref<string | null>(null)

  function sortItems(): void {
    items.value.sort((left, right) => {
      if (left.is_completed !== right.is_completed) return left.is_completed ? 1 : -1
      if (left.is_pinned !== right.is_pinned) return left.is_pinned ? -1 : 1
      return new Date(right.updated_at).getTime() - new Date(left.updated_at).getTime() || right.id - left.id
    })
  }

  async function load(): Promise<void> {
    loading.value = true
    error.value = null
    try {
      items.value = await api.fetchMemos()
      sortItems()
    }
    catch (errorValue) { error.value = errorValue instanceof Error ? errorValue.message : '加载备忘录失败' }
    finally { loading.value = false }
  }

  async function create(payload: MemoCreate): Promise<void> {
    items.value.unshift(await api.createMemo(payload))
    sortItems()
  }

  async function update(id: number, payload: MemoUpdate): Promise<void> {
    const item = await api.updateMemo(id, payload)
    const index = items.value.findIndex((value) => value.id === id)
    if (index !== -1) items.value[index] = item
    sortItems()
  }

  async function remove(id: number): Promise<void> {
    await api.deleteMemo(id)
    items.value = items.value.filter((item) => item.id !== id)
  }

  return { items, loading, error, load, create, update, remove }
})
