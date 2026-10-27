import http from './http'
import type { ExpenseMenu, MenuContent, MenuRevision, MenuSummary } from '@/types/expenseMenu'

export async function listMenus(offset = 0): Promise<{ items: MenuSummary[]; total: number }> {
  return (await http.get('/expense-menus', { params: { offset, limit: 20 } })).data
}
export async function getMenu(id: number): Promise<ExpenseMenu> {
  return (await http.get(`/expense-menus/${id}`)).data
}
export async function uploadMenu(file: File): Promise<ExpenseMenu> {
  const form = new FormData()
  form.append('file', file)
  return (await http.post('/expense-menus', form)).data
}
export async function recognizeMenu(id: number, version: number): Promise<ExpenseMenu> {
  return (await http.post(`/expense-menus/${id}/recognitions`, { version }, { timeout: 150000 })).data
}
export async function saveMenu(id: number, version: number, content: MenuContent, confirm: boolean): Promise<ExpenseMenu> {
  return (await http.put(`/expense-menus/${id}`, { version, content, confirm })).data
}
export async function getMenuImage(id: number): Promise<Blob> {
  return (await http.get(`/expense-menus/${id}/source`, { responseType: 'blob' })).data
}
export async function getMenuRevisions(id: number, offset = 0): Promise<MenuRevision[]> {
  return (await http.get(`/expense-menus/${id}/revisions`, { params: { offset, limit: 20 } })).data
}
