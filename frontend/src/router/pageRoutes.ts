/** Sidebar destinations share the same authenticated shell, but each has its own URL. */
export const pageRoutes = [
  { path: '/', name: 'home', page: 'todo', permission: 'todo:view' },
  { path: '/personal-plan', name: 'personal-plan', page: 'personal-plan', permission: 'personal_plan:view' },
  { path: '/memo', name: 'memo', page: 'memo', permission: 'memo:view' },
  { path: '/weekly', name: 'weekly', page: 'weekly', permission: 'weekly:view' },
  { path: '/python-learning', name: 'python-learning', page: 'python-learning', permission: 'python_learning:view' },
  { path: '/python-focus', name: 'python-focus', page: 'python-focus', permission: 'python_learning:view' },
  { path: '/question-bank', name: 'question-bank', page: 'question-bank', permission: 'python_learning:view' },
  { path: '/research-plans', name: 'research-plans', page: 'research-plans', permission: 'research_plan:view' },
  { path: '/digital-projects', name: 'digital-projects', page: 'digital-projects', permission: 'digital_project:view' },
  { path: '/digital-project-statistics', name: 'digital-project-statistics', page: 'digital-project-statistics', permission: 'digital_project:view' },
  { path: '/digital-project-outcomes', name: 'digital-project-outcomes', page: 'digital-project-outcomes', permission: 'digital_project_outcome:view' },
  { path: '/quick-links', name: 'quick-links', page: 'quick-links', permission: 'pdf:view' },
  { path: '/pdf', name: 'pdf', page: 'pdf', permission: 'pdf:view' },
  { path: '/pdf-to-word', name: 'pdf-to-word', page: 'pdf-to-word', permission: 'pdf:view' },
  { path: '/word-compare', name: 'word-compare', page: 'word-compare', permission: 'pdf:view' },
  { path: '/excel-compare', name: 'excel-compare', page: 'excel-compare', permission: 'pdf:view' },
  { path: '/expense-menus', name: 'expense-menus', page: 'expense-menus', permission: 'expense_menu:view' },
  { path: '/receptions', name: 'receptions', page: 'receptions', permission: 'reception:view' },
  { path: '/user-management', name: 'user-management', page: 'user-management', permission: 'user:manage' },
  { path: '/org-management', name: 'org-management', page: 'org-management', permission: 'org:manage' },
  { path: '/role-management', name: 'role-management', page: 'role-management', permission: 'role:manage' },
  { path: '/data-dictionary', name: 'data-dictionary', page: 'data-dictionary', permission: null,
    permissionsAny: ['dictionary:manage', 'work_type:manage'] },
] as const

export type PageName = (typeof pageRoutes)[number]['page']

export function pageForRouteName(name: string | symbol | null | undefined): PageName {
  return pageRoutes.find(page => page.name === name)?.page ?? 'todo'
}
