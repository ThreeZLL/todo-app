import type { Attachment, ProgressLog, Todo } from '../types/todo'

export interface TaskSearchHit {
  key: string
  taskId: number
  taskTitle: string
  status: 'pending' | 'active' | 'completed'
  kind: 'task' | 'log' | 'attachment'
  logId: number | null
  ancestorIds: number[]
  path: string
  text: string
  attachment?: Attachment
}

/** Search only the permission-filtered tasks already returned by the API. */
export function searchTasks(tasks: Todo[], keyword: string, attachmentsOnly = false): TaskSearchHit[] {
  const needle = keyword.trim().toLowerCase()
  if (!needle) return []
  const hits: TaskSearchHit[] = []
  const matches = (value: string) => value.toLowerCase().includes(needle)
  for (const task of tasks) {
    if (task.hidden) continue
    const base = {
      taskId: task.id,
      taskTitle: [task.task_no, task.text].filter(Boolean).join(' · '),
      status: task.completed ? 'completed' as const : task.status,
    }
    const metadata = [task.task_no, task.text, task.creator?.real_name, task.creator?.username,
      task.org_name, ...task.assignees.flatMap(user => [user.real_name, user.username])]
      .filter(Boolean).join(' · ')
    if (!attachmentsOnly && matches(metadata)) {
      hits.push({ ...base, key: `task-${task.id}`, kind: 'task', logId: null,
        ancestorIds: [], path: '任务', text: metadata })
    }
    function visit(logs: ProgressLog[], ancestors: number[], parentPath: string): void {
      const ordered = [...logs].sort((a, b) => a.created_at.localeCompare(b.created_at) || a.id - b.id)
      ordered.forEach((log, index) => {
        const path = `${parentPath}${ancestors.length ? ' → 子日志' : '进度日志'} ${index + 1}`
        const location = { ...base, logId: log.id, ancestorIds: ancestors, path }
        if (!attachmentsOnly && matches(log.content)) {
          hits.push({ ...location, key: `log-${log.id}`, kind: 'log', text: log.content })
        }
        for (const attachment of log.attachments) {
          if (matches(attachment.file_name)) {
            hits.push({ ...location, key: `attachment-${attachment.id}`, kind: 'attachment',
              text: attachment.file_name, attachment })
          }
        }
        visit(log.children ?? [], [...ancestors, log.id], path)
      })
    }
    visit(task.progress_logs, [], '')
  }
  return hits
}

/** Keep a short context around the first match; render as text, never HTML. */
export function searchExcerpt(text: string, keyword: string): { before: string; match: string; after: string } {
  const needle = keyword.trim()
  const index = text.toLowerCase().indexOf(needle.toLowerCase())
  if (index < 0 || !needle) return { before: text.slice(0, 120), match: '', after: '' }
  const start = Math.max(0, index - 45)
  const end = Math.min(text.length, index + needle.length + 75)
  return {
    before: (start ? '…' : '') + text.slice(start, index),
    match: text.slice(index, index + needle.length),
    after: text.slice(index + needle.length, end) + (end < text.length ? '…' : ''),
  }
}
