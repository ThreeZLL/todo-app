import { pageRoutes, type PageName } from '@/router/pageRoutes'

const validPages = new Set<PageName>(pageRoutes.map(route => route.page))

/** Ignore stale or malformed session data and keep every page at most once. */
export function restoreWorkspaceTabs(raw: string | null, active: PageName, allowed: (page: PageName) => boolean): PageName[] {
  let saved: unknown = []
  try { saved = raw ? JSON.parse(raw) : [] } catch { saved = [] }
  const tabs: PageName[] = allowed('todo') ? ['todo'] : []
  if (Array.isArray(saved)) {
    for (const page of saved) {
      if (typeof page === 'string' && validPages.has(page as PageName) &&
          allowed(page as PageName) && !tabs.includes(page as PageName)) tabs.push(page as PageName)
    }
  }
  if (!tabs.includes(active)) tabs.push(active)
  return tabs
}

export function addWorkspaceTab(tabs: PageName[], page: PageName): PageName[] {
  return tabs.includes(page) ? tabs : [...tabs, page]
}

/** Closing the active tab selects its left neighbour, or the next tab if first. */
export function nextTabAfterClose(tabs: PageName[], page: PageName): PageName | null {
  const index = tabs.indexOf(page)
  if (index < 0 || tabs.length < 2) return null
  return tabs[index > 0 ? index - 1 : 1] ?? null
}
