import http from './http'
import type { Memo, MemoCreate, MemoUpdate } from '@/types/memo'

export async function fetchMemos(): Promise<Memo[]> {
  const { data } = await http.get<Memo[]>('/memos')
  return data
}

export async function createMemo(payload: MemoCreate): Promise<Memo> {
  const { data } = await http.post<Memo>('/memos', payload)
  return data
}

export async function updateMemo(id: number, payload: MemoUpdate): Promise<Memo> {
  const { data } = await http.patch<Memo>(`/memos/${id}`, payload)
  return data
}

export async function deleteMemo(id: number): Promise<void> {
  await http.delete(`/memos/${id}`)
}
