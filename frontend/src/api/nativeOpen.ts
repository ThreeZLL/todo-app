import http from './http'
import type { NativeOpenTicket } from '@/types/nativeOpen'

export async function createWpsTicket(todoId: number, logId: number, attachmentId: number): Promise<NativeOpenTicket> {
  const { data } = await http.post<NativeOpenTicket>('/native-open/tickets', {
    todo_id: todoId, log_id: logId, attachment_id: attachmentId,
  })
  return data
}

/** Encode data only; neither login tokens nor executable commands enter the URI. */
export function wpsLaunchUri(ticket: NativeOpenTicket, origin: string): string {
  const bytes = new TextEncoder().encode(JSON.stringify({ ...ticket, origin }))
  const encoded = btoa(Array.from(bytes, byte => String.fromCharCode(byte)).join(''))
    .replaceAll('+', '-').replaceAll('/', '_').replace(/=+$/, '')
  return `todo-wps://open/${encoded}`
}
