<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, defineAsyncComponent, watch } from 'vue'
import { onBeforeRouteUpdate, useRoute, useRouter } from 'vue-router'
import { pageForRouteName, pageRoutes, type PageName } from '@/router/pageRoutes'
import { addWorkspaceTab, nextTabAfterClose, restoreWorkspaceTabs } from '@/utils/workspaceTabs'
import WorkspaceTabs from '@/components/WorkspaceTabs.vue'
import { useTodoStore } from '@/stores/todo'
import { useAuthStore } from '@/stores/auth'
import { usePermissionStore } from '@/stores/permission'
import { changePassword } from '@/api/auth'
import TaskList from '@/components/TaskList.vue'
import TaskSearch from '@/components/TaskSearch.vue'
import type { TaskSearchHit } from '@/utils/taskSearch'
import WeeklyPanel from '@/components/WeeklyPanel.vue'
import PersonalPlanView from '@/views/PersonalPlanView.vue'
import MemoView from '@/views/MemoView.vue'
const ResearchPlansView = defineAsyncComponent(() => import('@/views/ResearchPlansView.vue'))
const researchPlansView = ref<{ canLeave: () => boolean } | null>(null)
const QuestionBankView = defineAsyncComponent(() => import('@/views/QuestionBankDatabaseView.vue'))
const ExpenseMenusView = defineAsyncComponent(() => import('@/views/ExpenseMenusView.vue'))
const expenseMenusView = ref<{ canLeave: () => boolean } | null>(null)
const ReceptionsView = defineAsyncComponent(() => import('@/views/ReceptionsView.vue'))
const receptionsView = ref<{ canLeave: () => boolean } | null>(null)
import PdfConverter from '@/components/PdfConverter.vue'
import WordCompare from '@/components/WordCompare.vue'
import ExcelCompare from '@/components/ExcelCompare.vue'
import QuickLinks from '@/components/QuickLinks.vue'
import DigitalProjects from '@/components/DigitalProjects.vue'
import DigitalProjectOutcomes from '@/components/DigitalProjectOutcomes.vue'
import ProjectStatistics from '@/components/ProjectStatistics.vue'
import PythonLearning from '@/components/PythonLearning.vue'
import PythonFocus from '@/components/PythonFocus.vue'
import UserManagementView from '@/views/UserManagementView.vue'
import OrgManagementView from '@/views/OrgManagementView.vue'
import RoleManagementView from '@/views/RoleManagementView.vue'
import DataDictionaryView from '@/views/DataDictionaryView.vue'
import type { FilterType } from '@/types/todo'

/** 渚ц竟鏍忛〉闈㈢被鍨?*/
type PageType = PageName

const store = useTodoStore()
const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()
const permStore = usePermissionStore()
const taskInput = ref('')
const showAdvancedFilters = ref(false)
const advancedFilterCount = computed(() => {
  const filters = store.advancedFilters
  return [filters.creatorId !== null, filters.assigneeId !== null, filters.orgId !== null,
    filters.workTypeId !== 'all', Boolean(filters.startDate), Boolean(filters.endDate)].filter(Boolean).length
})
const selectedWorkTypeId = ref<number | null>(null)

const taskList = ref<InstanceType<typeof TaskList> | null>(null)
const searchDrawerOpen = ref(false)
const taskSearchPlaceholder = computed(() => {
  if (store.currentFilter === 'active') return '搜索进行中任务...'
  if (store.currentFilter === 'completed') return '搜索已完成任务...'
  return '按编号、任务或创建人搜索'
})
function clearTaskKeyword(): void {
  store.advancedFilters.keyword = ''
  store.setPage(1)
}

function locateSearchResult(hit: TaskSearchHit): void {
  void taskList.value?.revealSearchResult(hit)
}

function previewSearchResult(hit: TaskSearchHit): void {
  if (hit.attachment && hit.logId !== null) {
    taskList.value?.openPreview(hit.taskId, hit.logId, hit.attachment.id, hit.attachment.file_name, hit.attachment.file_type)
  }
}

function downloadSearchResult(hit: TaskSearchHit): void {
  if (hit.attachment && hit.logId !== null) {
    void taskList.value?.downloadAttachment(hit.taskId, hit.logId, hit.attachment.id, hit.attachment.file_name)
  }
}

/** 瀹夊叏鎻愬彇閿欒娑堟伅锛岄伩鍏?[object Object] */
function errMsg(e: unknown): string {
  if (e instanceof Error) return e.message
  if (typeof e === 'string') return e
  return JSON.stringify(e)
}

/** 鑿滃崟鏉冮檺鎺у埗 */
const canViewTodo = computed(() => permStore.hasPermission('todo:view'))
const canViewWeekly = computed(() => permStore.hasPermission('weekly:view'))
const canViewPersonalPlan = computed(() => permStore.hasPermission('personal_plan:view'))
const canViewMemo = computed(() => permStore.hasPermission('memo:view'))
const canViewExpenseMenus = computed(() => permStore.hasPermission('expense_menu:view'))
const canViewReceptions = computed(() => permStore.hasPermission('reception:view'))
const canViewPdf = computed(() => permStore.hasPermission('pdf:view'))
const canViewDigitalProjects = computed(() => permStore.hasPermission('digital_project:view'))
const canViewResearchPlans = computed(() => permStore.hasPermission('research_plan:view'))
const canViewDigitalProjectOutcomes = computed(() => permStore.hasPermission('digital_project_outcome:view'))
const canViewDigitalProjectStatistics = computed(() => permStore.hasPermission('digital_project:view'))
const canManageUser = computed(() => permStore.hasPermission('user:manage'))
const canManageOrg = computed(() => permStore.hasPermission('org:manage'))
const canManageRole = computed(() => permStore.hasPermission('role:manage'))
const canManageDictionary = computed(() => permStore.hasPermission('dictionary:manage') || permStore.hasPermission('work_type:manage'))
const canAdjustWorkType = computed(() => permStore.isAdmin || permStore.hasPermission('todo:view_dept'))
const canViewPythonLearning = computed(() => permStore.hasPermission('python_learning:view'))
const showLearningMenu = computed(() => canViewPythonLearning.value)
const showTodoMenu = computed(() => canViewTodo.value || canViewMemo.value || canViewPersonalPlan.value || canViewWeekly.value)
const showDigitalMenu = computed(() => canViewResearchPlans.value || canViewDigitalProjects.value || canViewDigitalProjectStatistics.value || canViewDigitalProjectOutcomes.value)
const showToolsMenu = computed(() => canViewPdf.value || canViewExpenseMenus.value || canViewReceptions.value)
const showSystemMenu = computed(() => canManageUser.value || canManageOrg.value || canManageRole.value || canManageDictionary.value)

// 褰撳墠婵€娲婚〉闈?
const activePage = computed<PageType>(() => pageForRouteName(route.name))

/** Keep the task-list subfilter while loading the weekly page on direct navigation. */
watch(activePage, (page) => {
  if (page === 'weekly') void store.loadWeeklyReport()
}, { immediate: true })

/** Also guard browser Back/Forward when an editor has unsaved changes. */
onBeforeRouteUpdate((to) => {
  if (pageForRouteName(to.name) === activePage.value) return true
  if (activePage.value === 'research-plans' && researchPlansView.value && !researchPlansView.value.canLeave()) return false
  if (activePage.value === 'receptions' && receptionsView.value && !receptionsView.value.canLeave()) return false
  if (activePage.value === 'expense-menus' && expenseMenusView.value && !expenseMenusView.value.canLeave()) return false
  return true
})

// 灞曞紑鐨勭埗鑿滃崟
const expandedMenus = ref<Set<string>>(new Set(['todo']))

// 涓嬫媺鑿滃崟鐘舵€?
const showDropdown = ref(false)

// 淇敼瀵嗙爜寮圭獥鐘舵€?
const showPasswordModal = ref(false)
const oldPassword = ref('')
const newPassword = ref('')
const confirmPassword = ref('')
const passwordLoading = ref(false)
const passwordError = ref('')
const passwordSuccess = ref('')

/** 褰撳墠椤甸潰鏍囬锛堥《鏍忓姩鎬佹樉绀猴級 */
const pageTitles: Record<PageType, string> = {
    'research-plans': '研发投入计划',
    'question-bank': '学习题库',
    'expense-menus': '菜单识别',
    'receptions': '业务招待报销审核',
    'python-learning': 'Python 学习',
    'python-focus': 'Python 专注',
    'todo': '待办事项',
    'memo': '备忘录',
    'personal-plan': '计划中心',
    'weekly': '周报',
    'digital-projects': '项目建设情况',
    'digital-project-statistics': '项目统计分析',
    'digital-project-outcomes': '项目建设成效',
    'pdf': '转换成PDF',
    'pdf-to-word': 'PDF转Word',
    'word-compare': 'Word比对',
    'excel-compare': 'Excel比对',
    'quick-links': '快捷入口',
    'user-management': '用户管理',
    'org-management': '机构管理',
    'role-management': '角色管理',
    'data-dictionary': '数据字典',
  }
const pageTitle = computed(() => pageTitles[activePage.value])

watch(pageTitle, title => { document.title = `${title} - 待办系统` }, { immediate: true })

/** 鍒囨崲鐖惰彍鍗曞睍寮€/鎶樺彔 */
function toggleMenu(key: string): void {
  if (expandedMenus.value.has(key)) {
    expandedMenus.value.delete(key)
  } else {
    expandedMenus.value.add(key)
  }
}

const tabsStorageKey = `todo.workspaceTabs.${authStore.user?.id ?? 'current'}`
function canOpenPage(page: PageType): boolean {
  const definition = pageRoutes.find(route => route.page === page)
  return !!definition && (!definition.permission || permStore.hasPermission(definition.permission)) &&
    (!('permissionsAny' in definition) || permStore.hasAnyPermission([...definition.permissionsAny]))
}
function readTabs(): string | null {
  try { return sessionStorage.getItem(tabsStorageKey) } catch { return null }
}
const openTabs = ref<PageType[]>(restoreWorkspaceTabs(readTabs(), activePage.value, canOpenPage))
watch(openTabs, tabs => {
  try { sessionStorage.setItem(tabsStorageKey, JSON.stringify(tabs)) } catch { /* Session storage may be unavailable. */ }
}, { deep: true })
watch(activePage, page => { openTabs.value = addWorkspaceTab(openTabs.value, page) })

function pageHref(page: PageType): string {
  return router.resolve({ name: page === 'todo' ? 'home' : page }).href
}

function activatePage(page: PageType): void {
  if (page !== activePage.value) void router.push(pageHref(page))
}

/** Menu clicks activate an existing internal tab; modifier clicks retain normal link behavior. */
function openMenuPage(event: MouseEvent, page: PageType): void {
  if (event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return
  event.preventDefault()
  activatePage(page)
}

async function closePageTab(page: PageType): Promise<void> {
  if (page === 'todo' || openTabs.value.length < 2) return
  if (page === activePage.value) {
    const next = nextTabAfterClose(openTabs.value, page)
    if (!next) return
    await router.push(pageHref(next))
    // A navigation guard may cancel the close when an editor has unsaved work.
    if (activePage.value !== next) return
  }
  openTabs.value = openTabs.value.filter(item => item !== page)
}

/** 鍒囨崲浠诲姟瀛愮瓫閫夛紙寰呭疄鏂?杩涜涓?宸插畬鎴愶級 */
function handleSubFilter(filter: FilterType): void {
  store.setFilter(filter)
}

async function handleAddTask() {
  const text = taskInput.value.trim()
  if (!text) return
  try {
    await store.addTask(text, selectedWorkTypeId.value)
    taskInput.value = ''
  } catch (e) {
    alert('添加失败：' + errMsg(e))
  }
}

/** 鍒囨崲涓嬫媺鑿滃崟 */
function toggleDropdown(): void {
  showDropdown.value = !showDropdown.value
}

/** 鍏抽棴涓嬫媺鑿滃崟 */
function closeDropdown(): void {
  showDropdown.value = false
}

/** 鎵撳紑淇敼瀵嗙爜寮圭獥 */
function openPasswordModal(): void {
  closeDropdown()
  oldPassword.value = ''
  newPassword.value = ''
  confirmPassword.value = ''
  passwordError.value = ''
  passwordSuccess.value = ''
  showPasswordModal.value = true
}

/** 鍏抽棴淇敼瀵嗙爜寮圭獥 */
function closePasswordModal(): void {
  showPasswordModal.value = false
}

/** 提交淇敼瀵嗙爜 */
async function handleChangePassword(): Promise<void> {
  passwordError.value = ''
  passwordSuccess.value = ''

  if (!oldPassword.value || !newPassword.value || !confirmPassword.value) {
    passwordError.value = '请填写所有字段'
    return
  }
  if (newPassword.value !== confirmPassword.value) {
    passwordError.value = '新密码与确认密码不一致'
    return
  }
  if (newPassword.value.length < 6) {
    passwordError.value = '新密码至少 6 个字符'
    return
  }

  passwordLoading.value = true
  try {
    await changePassword(oldPassword.value, newPassword.value)
    passwordSuccess.value = '密码修改成功'
    setTimeout(() => { closePasswordModal() }, 1500)
  } catch (e) {
    passwordError.value = errMsg(e) || '密码修改失败'
  } finally {
    passwordLoading.value = false
  }
}

/** 閫€鍑虹櫥褰?*/
function handleLogout(): void {
  closeDropdown()
  authStore.logout()
  router.push({ name: 'login' })
}

/** 鐐瑰嚮澶栭儴鍏抽棴涓嬫媺鑿滃崟 */
function handleClickOutside(event: MouseEvent): void {
  const target = event.target as HTMLElement
  if (!target.closest('.user-dropdown-wrapper')) {
    closeDropdown()
  }
}

onMounted(() => {
  store.loadTasks()
  document.addEventListener('click', handleClickOutside)
})

onUnmounted(() => {
  document.removeEventListener('click', handleClickOutside)
})
</script>

<template>
  <div class="app-layout">
    <!-- ===== 宸︿晶鑿滃崟鏍?===== -->
    <aside class="sidebar">
      <div class="sidebar-logo">
        <div class="logo-icon">
          <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M9 11l3 3L22 4"></path><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"></path></svg>
        </div>
        <h1>待办系统</h1>
      </div>

      <nav class="sidebar-menu">
        <div v-if="showLearningMenu" class="menu-group">
          <div class="menu-parent" @click="toggleMenu('learning')">
            <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4Z"/></svg>
            <span>学习</span>
            <svg class="menu-arrow" :class="{ expanded: expandedMenus.has('learning') }" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="9 18 15 12 9 6"></polyline></svg>
          </div>
          <div v-if="expandedMenus.has('learning')" class="menu-children">
            <a class="menu-child" :class="{ active: activePage === 'python-learning' }" :href="pageHref('python-learning')" @click="openMenuPage($event, 'python-learning')">Python 闯关</a>
            <a class="menu-child" :class="{ active: activePage === 'python-focus' }" :href="pageHref('python-focus')" @click="openMenuPage($event, 'python-focus')">Python 专注</a>
            <a v-if="canViewPythonLearning" class="menu-child" :class="{ active: activePage === 'question-bank' }" :href="pageHref('question-bank')" @click="openMenuPage($event, 'question-bank')">学习题库</a>
          </div>
        </div>
        <!-- 待办浜嬮」 -->
        <div v-if="showTodoMenu" class="menu-group">
          <div class="menu-parent" @click="toggleMenu('todo')">
            <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 11l3 3L22 4"></path><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"></path></svg>
            <span>待办事项</span>
            <svg class="menu-arrow" :class="{ expanded: expandedMenus.has('todo') }" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="9 18 15 12 9 6"></polyline></svg>
          </div>
          <div v-if="expandedMenus.has('todo')" class="menu-children">
            <a
              v-if="canViewTodo"
              class="menu-child"
              :class="{ active: activePage === 'todo' }" :href="pageHref('todo')" @click="openMenuPage($event, 'todo')">待办事项</a>
            <a
              v-if="canViewPersonalPlan"
              class="menu-child"
              :class="{ active: activePage === 'personal-plan' }" :href="pageHref('personal-plan')" @click="openMenuPage($event, 'personal-plan')">计划中心</a>
            <a
              v-if="canViewMemo"
              class="menu-child"
              :class="{ active: activePage === 'memo' }" :href="pageHref('memo')" @click="openMenuPage($event, 'memo')">备忘录</a>
            <a
              v-if="canViewWeekly"
              class="menu-child"
              :class="{ active: activePage === 'weekly' }" :href="pageHref('weekly')" @click="openMenuPage($event, 'weekly')">周报</a>
          </div>
        </div>

        <!-- 鏁板瓧鍖栬浆鍨嬪伐浣?-->
        <div v-if="showDigitalMenu" class="menu-group">
          <div class="menu-parent" @click="toggleMenu('digital')">
            <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/></svg>
            <span>数字化转型工作</span>
            <svg class="menu-arrow" :class="{ expanded: expandedMenus.has('digital') }" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="9 18 15 12 9 6"></polyline></svg>
          </div>
          <div v-if="expandedMenus.has('digital')" class="menu-children">
            <a v-if="canViewResearchPlans" class="menu-child" :class="{ active: activePage === 'research-plans' }" :href="pageHref('research-plans')" @click="openMenuPage($event, 'research-plans')">研发投入计划</a>
            <a
              v-if="canViewDigitalProjects"
              class="menu-child"
              :class="{ active: activePage === 'digital-projects' }" :href="pageHref('digital-projects')" @click="openMenuPage($event, 'digital-projects')">项目建设情况</a>
            <a
              v-if="canViewDigitalProjectStatistics"
              class="menu-child"
              :class="{ active: activePage === 'digital-project-statistics' }" :href="pageHref('digital-project-statistics')" @click="openMenuPage($event, 'digital-project-statistics')">项目统计分析</a>
            <a
              v-if="canViewDigitalProjectOutcomes"
              class="menu-child"
              :class="{ active: activePage === 'digital-project-outcomes' }" :href="pageHref('digital-project-outcomes')" @click="openMenuPage($event, 'digital-project-outcomes')">项目建设成效</a>
          </div>
        </div>

        <!-- 甯哥敤宸ュ叿 -->
        <div v-if="showToolsMenu" class="menu-group">
          <div class="menu-parent" @click="toggleMenu('tools')">
            <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"></path></svg>
            <span>常用工具</span>
            <svg class="menu-arrow" :class="{ expanded: expandedMenus.has('tools') }" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="9 18 15 12 9 6"></polyline></svg>
          </div>
          <div v-if="expandedMenus.has('tools')" class="menu-children">
            <a
              v-if="canViewPdf"
              class="menu-child"
              :class="{ active: activePage === 'quick-links' }" :href="pageHref('quick-links')" @click="openMenuPage($event, 'quick-links')">快捷入口</a>
            <a
              v-if="canViewPdf"
              class="menu-child"
              :class="{ active: activePage === 'pdf' }" :href="pageHref('pdf')" @click="openMenuPage($event, 'pdf')">转换成PDF</a>
            <a
              v-if="canViewPdf"
              class="menu-child"
              :class="{ active: activePage === 'pdf-to-word' }" :href="pageHref('pdf-to-word')" @click="openMenuPage($event, 'pdf-to-word')">PDF转Word</a>
            <a
              v-if="canViewPdf"
              class="menu-child"
              :class="{ active: activePage === 'word-compare' }" :href="pageHref('word-compare')" @click="openMenuPage($event, 'word-compare')">Word比对</a>
            <a
              v-if="canViewPdf"
              class="menu-child"
              :class="{ active: activePage === 'excel-compare' }" :href="pageHref('excel-compare')" @click="openMenuPage($event, 'excel-compare')">Excel比对</a>
            <a v-if="canViewExpenseMenus" class="menu-child" :class="{ active: activePage === 'expense-menus' }" :href="pageHref('expense-menus')" @click="openMenuPage($event, 'expense-menus')">菜单识别</a>
            <a v-if="canViewReceptions" class="menu-child" :class="{ active: activePage === 'receptions' }" :href="pageHref('receptions')" @click="openMenuPage($event, 'receptions')">业务招待报销审核</a>
          </div>
        </div>

        <!-- 绯荤粺绠＄悊 -->
        <div v-if="showSystemMenu" class="menu-group">
          <div class="menu-parent" @click="toggleMenu('system')">
            <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"></circle><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"></path></svg>
            <span>系统管理</span>
            <svg class="menu-arrow" :class="{ expanded: expandedMenus.has('system') }" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="9 18 15 12 9 6"></polyline></svg>
          </div>
          <div v-if="expandedMenus.has('system')" class="menu-children">
            <a
              v-if="canManageUser"
              class="menu-child"
              :class="{ active: activePage === 'user-management' }" :href="pageHref('user-management')" @click="openMenuPage($event, 'user-management')">用户管理</a>
            <a
              v-if="canManageOrg"
              class="menu-child"
              :class="{ active: activePage === 'org-management' }" :href="pageHref('org-management')" @click="openMenuPage($event, 'org-management')">机构管理</a>
            <a
              v-if="canManageRole"
              class="menu-child"
              :class="{ active: activePage === 'role-management' }" :href="pageHref('role-management')" @click="openMenuPage($event, 'role-management')">角色管理</a>
            <a
              v-if="canManageDictionary"
              class="menu-child"
              :class="{ active: activePage === 'data-dictionary' }" :href="pageHref('data-dictionary')" @click="openMenuPage($event, 'data-dictionary')">数据字典</a>
          </div>
        </div>
      </nav>
      <div class="sidebar-account">
          <div class="user-dropdown-wrapper">
            <button
              type="button"
              :aria-expanded="showDropdown"
              aria-controls="account-menu"
              @keydown.esc="showDropdown = false"
              v-if="authStore.user"
              class="user-info"
              @click="toggleDropdown"
            >
              <span class="user-avatar">{{ authStore.user.username.charAt(0).toUpperCase() }}</span>
              <span class="user-name">{{ authStore.user.username }}</span>
              <svg class="dropdown-arrow" :class="{ rotated: showDropdown }" xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"></polyline></svg>
            </button>

            <div v-if="showDropdown" id="account-menu" class="dropdown-menu" @keydown.esc="showDropdown = false">
              <button type="button" class="dropdown-item" @click="openPasswordModal">
                <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"></path><circle cx="12" cy="7" r="4"></circle></svg>
                个人信息
              </button>
              <button type="button" class="dropdown-item logout" @click="handleLogout">
                <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"></path><polyline points="16 17 21 12 16 7"></polyline><line x1="21" y1="12" x2="9" y2="12"></line></svg>
                退出
              </button>
            </div>
          </div>
      </div>
    </aside>

    <!-- ===== 涓诲唴瀹瑰尯 ===== -->
    <div class="main-area">
      <WorkspaceTabs :tabs="openTabs" :active="activePage" :labels="pageTitles"
        @activate="activatePage" @close="closePageTab" />
      <!-- 椤堕儴鏍?-->


      <!-- 鍐呭鍖?-->
      <main class="content-area" :class="{ 'search-drawer-open': searchDrawerOpen && activePage === 'todo' }" :aria-label="pageTitle">
        <div class="content-card" :class="{ 'todo-workspace': activePage === 'todo' }">
        <PythonLearning v-if="activePage === 'python-learning'" />
        <QuestionBankView v-if="activePage === 'question-bank' && canViewPythonLearning" />
        <PythonFocus v-if="activePage === 'python-focus'" />
        <!-- 待办浜嬮」椤甸潰 -->
        <template v-if="activePage === 'todo'">
          <!-- 瀛愮瓫閫?Tab -->
          <div class="sub-tabs">
            <button type="button" class="sub-tab" :class="{ active: store.currentFilter === 'all' }" @click="handleSubFilter('all')">待实施</button>
            <button type="button" class="sub-tab" :class="{ active: store.currentFilter === 'active' }" @click="handleSubFilter('active')">进行中</button>
            <button type="button" class="sub-tab" :class="{ active: store.currentFilter === 'completed' }" @click="handleSubFilter('completed')">已完成</button>
            <TaskSearch @locate="locateSearchResult" @preview="previewSearchResult" @download="downloadSearchResult" @open-change="searchDrawerOpen = $event" />
          </div>

          <!-- 楂樼骇绛涢€?-->
          <div class="advanced-filter-bar" :class="{ 'filters-expanded': showAdvancedFilters }">
            <div v-if="['all', 'active', 'completed'].includes(store.currentFilter)" class="active-search-bar task-keyword-search filter-field keyword">
              <span class="active-search-icon" aria-hidden="true"><svg xmlns="http://www.w3.org/2000/svg" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.35-4.35"/></svg></span>
              <input v-model="store.advancedFilters.keyword" aria-label="搜索当前列表任务" class="active-search-input" type="search" :placeholder="taskSearchPlaceholder" autocomplete="off" @input="store.setPage(1)" />
              <button v-if="store.advancedFilters.keyword" class="active-search-clear" type="button" aria-label="清除列表搜索" @click="clearTaskKeyword">×</button>
            </div>

            <button class="filter-toggle" type="button" :aria-expanded="showAdvancedFilters" aria-controls="advanced-filter-fields" @click="showAdvancedFilters = !showAdvancedFilters">{{ showAdvancedFilters ? '收起筛选' : '更多筛选' }}<span v-if="advancedFilterCount" class="filter-count">{{ advancedFilterCount }}</span><span aria-hidden="true">{{ showAdvancedFilters ? '−' : '+' }}</span></button>
            <button v-if="advancedFilterCount || store.advancedFilters.keyword" class="filter-reset-btn" type="button" @click="store.resetAdvancedFilters">清除条件</button>
            <div v-show="showAdvancedFilters" id="advanced-filter-fields" class="advanced-filter-fields">
            <select v-model="store.advancedFilters.creatorId" aria-label="创建人" class="filter-field" @change="store.setPage(1)">
              <option :value="null">全部创建人</option>
              <option v-for="user in store.creatorOptions" :key="user.id" :value="user.id">{{ user.real_name || user.username }}</option>
            </select>
            <select v-model="store.advancedFilters.assigneeId" aria-label="负责人" class="filter-field" @change="store.setPage(1)">
              <option :value="null">全部负责人</option>
              <option v-for="user in store.assigneeOptions" :key="user.id" :value="user.id">{{ user.real_name || user.username }}</option>
            </select>
            <select v-model="store.advancedFilters.orgId" aria-label="部门" class="filter-field" @change="store.setPage(1)">
              <option :value="null">全部部门</option>
              <option v-for="org in store.orgOptions" :key="org.id" :value="org.id">{{ org.name }}</option>
            </select>
            <select v-model="store.advancedFilters.workTypeId" aria-label="工作类型" class="filter-field" @change="store.setPage(1)">
              <option value="all">全部工作类型</option>
              <option value="unclassified">未分类</option>
              <option v-for="type in store.workTypes" :key="type.id" :value="type.id">{{ type.name }}</option>
            </select>            <input v-model="store.advancedFilters.startDate" class="filter-field date" type="date" title="开始日期" @change="store.setPage(1)" />
            <input v-model="store.advancedFilters.endDate" class="filter-field date" type="date" title="结束日期" @change="store.setPage(1)" />
            </div>
          </div>

          <!-- 鍛ㄥ嚑绛涢€夋爮 -->
          <div v-if="store.currentFilter === 'active'" class="week-filter-bar">
            <button class="week-filter-btn" :class="{ active: store.currentWeek === 0 }" @click="store.setWeek(0)">持续跟进</button>
            <button v-for="d in store.WEEK_FILTER_CATEGORY_IDS" :key="d" class="week-filter-btn" :class="{ active: store.currentWeek === d }" @click="store.setWeek(d)">{{ store.WEEK_DAYS[d] }}</button>
          </div>


          <!-- 杈撳叆鍖?-->
          <div v-if="store.currentFilter === 'all'" class="input-section">
            <input v-model="taskInput" type="text" aria-label="新任务内容" placeholder="添加一项待办，按 Enter 快速创建…" autocomplete="off" @keydown.enter="handleAddTask" />
            <span v-if="authStore.user" class="new-task-creator" :title="authStore.user.username">
              创建人：{{ authStore.user.real_name || authStore.user.username }}
            </span>
            <select v-if="canAdjustWorkType" v-model.number="selectedWorkTypeId" class="new-task-work-type">
              <option :value="null">未分类</option>
              <option v-for="type in store.workTypes" :key="type.id" :value="type.id">{{ type.name }}</option>
            </select>
            <button type="button" @click="handleAddTask">
              <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="5" x2="12" y2="19"></line><line x1="5" y1="12" x2="19" y2="12"></line></svg>
              <span>新建待办</span>
            </button>
          </div>

          <!-- 浠诲姟鍒楄〃 -->
          <TaskList ref="taskList" />

          <!-- 搴曢儴缁熻 -->
          <footer class="app-footer">
            <div class="stats">
              <span class="stat-item"><span class="stat-dot pending"></span><span>{{ store.pendingCount }}</span> 待办</span>
              <span class="stat-item"><span class="stat-dot active"></span><span>{{ store.activeCount }}</span> 进行中</span>
              <span class="stat-item"><span class="stat-dot completed"></span><span>{{ store.completedCount }}</span> 已完成</span>
            </div>
          </footer>
        </template>

        <!-- 鍛ㄦ姤椤甸潰 -->
        <MemoView v-if="activePage === 'memo'" />
        <ExpenseMenusView v-if="activePage === 'expense-menus' && canViewExpenseMenus" ref="expenseMenusView" />
        <ReceptionsView v-if="activePage === 'receptions' && canViewReceptions" ref="receptionsView" />
        <PersonalPlanView v-if="activePage === 'personal-plan'" />
        <ResearchPlansView v-if="activePage === 'research-plans' && canViewResearchPlans" ref="researchPlansView" />
        <WeeklyPanel v-if="activePage === 'weekly'" />
        <!-- 椤圭洰寤鸿鎯呭喌 -->
        <DigitalProjects v-if="activePage === 'digital-projects'" />

        <!-- 椤圭洰缁熻鍒嗘瀽 -->
        <ProjectStatistics v-if="activePage === 'digital-project-statistics'" />

        <!-- 椤圭洰寤鸿鎴愭晥 -->
        <DigitalProjectOutcomes v-if="activePage === 'digital-project-outcomes'" />

        <!-- PDF 杞崲椤甸潰 -->
        <PdfConverter v-if="activePage === 'pdf'" mode="to-pdf" />

        <!-- PDF 杞?Word 椤甸潰 -->
        <PdfConverter v-if="activePage === 'pdf-to-word'" mode="to-word" />

        <!-- Word 鏂囨。姣斿椤甸潰 -->
        <WordCompare v-if="activePage === 'word-compare'" />

        <!-- Excel 琛ㄦ牸姣斿椤甸潰 -->
        <ExcelCompare v-if="activePage === 'excel-compare'" />

        <!-- 甯哥敤缃戠珯蹇嵎鍏ュ彛 -->
        <QuickLinks v-if="activePage === 'quick-links'" />

        <!-- 鐢ㄦ埛绠＄悊 -->
        <UserManagementView v-if="activePage === 'user-management'" />

        <!-- 鏈烘瀯绠＄悊 -->
        <OrgManagementView v-if="activePage === 'org-management'" />

        <!-- 瑙掕壊绠＄悊 -->
        <RoleManagementView v-if="activePage === 'role-management'" />

        <!-- 鏁版嵁瀛楀吀 -->
        <DataDictionaryView v-if="activePage === 'data-dictionary'" />
        </div>
      </main>
    </div>

    <!-- 淇敼瀵嗙爜寮圭獥 -->
    <div v-if="showPasswordModal" class="modal-overlay" @mousedown.self="closePasswordModal">
      <div class="modal-card">
        <div class="modal-header">
          <h2>个人信息</h2>
          <button class="modal-close" @click="closePasswordModal"><svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"></line><line x1="6" y1="6" x2="18" y2="18"></line></svg></button>
        </div>
        <div class="modal-body">
          <div v-if="passwordSuccess" class="success-banner">{{ passwordSuccess }}</div>
          <div v-if="passwordError" class="error-banner-modal">{{ passwordError }}</div>
          <div class="form-field"><label>用户名</label><input :value="authStore.user?.username || ''" type="text" disabled class="readonly-input" /></div>
          <div class="form-field"><label>原密码</label><input v-model="oldPassword" type="password" placeholder="请输入原密码" autocomplete="current-password" :disabled="passwordLoading" /></div>
          <div class="form-field"><label>新密码</label><input v-model="newPassword" type="password" placeholder="请输入新密码（至少 6 位）" autocomplete="new-password" :disabled="passwordLoading" /></div>
          <div class="form-field"><label>确认密码</label><input v-model="confirmPassword" type="password" placeholder="请再次输入新密码" autocomplete="new-password" :disabled="passwordLoading" @keydown.enter="handleChangePassword" /></div>
          <button class="submit-btn" :disabled="passwordLoading" @click="handleChangePassword"><span v-if="passwordLoading" class="btn-spinner" />{{ passwordLoading ? '提交中...' : '提交' }}</button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
/* ===== 鏁翠綋甯冨眬 ===== */
.app-layout {
  display: flex;
  min-height: 100vh;
}

/* ===== 宸︿晶鑿滃崟鏍?===== */
.sidebar {
  width: 220px;
  background: #fff;
  display: flex;
  flex-direction: column;
  flex-shrink: 0;
  position: sticky;
  top: 0;
  height: 100vh;
  overflow-y: auto;
  border-right: 1px solid var(--gray-100);
}

.sidebar-logo {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 16px 18px;
  border-bottom: 1px solid var(--gray-100);
}

.logo-icon {
  width: 36px;
  height: 36px;
  border-radius: var(--radius-md);
  background: var(--primary-600);
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  flex-shrink: 0;
  box-shadow: 0 2px 8px rgba(31, 99, 214, 0.18);
}

.sidebar-logo h1 {
  font-size: 17px;
  color: var(--gray-700);
  margin: 0;
  font-weight: 700;
  letter-spacing: 0;
}

.sidebar-menu {
  flex: 1;
  padding: 10px 8px;
}

.menu-group {
  margin-bottom: 4px;
}

.menu-parent {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 9px 10px;
  color: var(--gray-600);
  cursor: pointer;
  font-size: 14px;
  font-weight: 500;
  transition: var(--transition-fast);
  user-select: none;
  border-radius: var(--radius-md);
}

.menu-parent:hover {
  color: var(--primary-600);
  background: var(--primary-50);
}

.menu-parent svg {
  flex-shrink: 0;
}

.menu-parent span {
  flex: 1;
}

.menu-arrow {
  transition: transform 0.2s;
  transform: rotate(-90deg);
  opacity: 0.4;
}

.menu-arrow.expanded {
  transform: rotate(0deg);
}

.menu-children {
  display: flex;
  flex-direction: column;
  gap: 2px;
  margin-top: 2px;
  padding-left: 16px;
}

.menu-child {
  padding: 7px 10px;
  border: none;
  background: none;
  color: var(--gray-500);
  font-size: 13px;
  font-family: inherit;
  cursor: pointer;
  text-align: left;
  text-decoration: none;
  transition: var(--transition-fast);
  border-radius: 8px;
}

.menu-child:hover {
  color: var(--primary-600);
  background: var(--primary-50);
}

.menu-child.active {
  color: #fff;
  background: var(--primary-600);
  font-weight: 600;
  box-shadow: 0 2px 8px rgba(31, 99, 214, 0.18);
}

/* ===== 涓诲唴瀹瑰尯 ===== */
.main-area {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
  background: #f5f7fb;
}

/* ===== 椤堕儴鏍?===== */



.user-dropdown-wrapper {
  position: relative;
}

.user-info {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 14px;
  color: var(--gray-600);
  font-weight: 500;
  cursor: pointer;
  padding: 6px 10px 6px 6px;
  border-radius: 999px;
  transition: var(--transition-fast);
}

.user-info:hover {
  background: var(--gray-100);
}

.user-avatar {
  width: 30px;
  height: 30px;
  border-radius: 50%;
  background: var(--primary-600);
  color: #fff;
  font-size: 13px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.dropdown-arrow {
  transition: transform 0.2s;
}

.dropdown-arrow.rotated {
  transform: rotate(180deg);
}

.dropdown-menu {
  position: absolute;
  top: calc(100% + 8px);
  right: 0;
  background: #fff;
  border: 1px solid var(--gray-100);
  border-radius: var(--radius-md);
  box-shadow: var(--shadow-lg);
  min-width: 150px;
  overflow: hidden;
  z-index: 100;
  padding: 4px;
}

.dropdown-item {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 9px 10px;
  border: none;
  background: none;
  color: var(--gray-600);
  font-size: 14px;
  font-family: inherit;
  cursor: pointer;
  transition: var(--transition-fast);
  text-align: left;
  border-radius: 8px;
}

.dropdown-item:hover {
  background: var(--primary-50);
  color: var(--primary-600);
}

.dropdown-item.logout {
  color: var(--danger-600);
}

.dropdown-item.logout:hover {
  background: var(--danger-50);
}

/* ===== 鍐呭鍖?===== */
.content-area {
  flex: 1;
  padding: 18px 22px;
  overflow-y: auto;
}

@media (min-width: 1100px) {
  .content-area.search-drawer-open { margin-right: 25vw; min-width: 0; }
  .search-drawer-open .content-card { padding: 16px; min-width: 0; }
}

.content-card {
  background: #fff;
  border-radius: var(--radius-lg);
  padding: 24px;
  border: 1px solid var(--gray-100);
  box-shadow: none;
}

/* ===== 瀛愮瓫閫?Tab ===== */
.sub-tabs {
  display: flex;
  gap: 8px;
  margin-bottom: 20px;
}

.sub-tab {
  padding: 6px 12px;
  font-size: 13px;
  font-weight: 500;
  font-family: inherit;
  color: var(--gray-500);
  background: #f5f7fb;
  border: none;
  border-radius: var(--radius-md);
  cursor: pointer;
  transition: var(--transition-fast);
}

.sub-tab:hover {
  color: var(--primary-600);
  background: var(--primary-50);
}

.sub-tab.active {
  color: #fff;
  background: var(--primary-600);
  box-shadow: 0 2px 8px rgba(31, 99, 214, 0.18);
}

/* ===== 淇敼瀵嗙爜寮圭獥 ===== */
.modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
 
}

.modal-card {
  background: #fff;
  border-radius: var(--radius-md);
  width: 90%;
  max-width: 400px;
  box-shadow: var(--shadow-xl);
}

.modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 24px;
  border-bottom: 1px solid var(--gray-100);
}

.modal-header h2 {
  font-size: 18px;
  color: var(--gray-800);
  margin: 0;
  font-weight: 700;
}

.modal-close {
  display: flex;
  align-items: center;
  justify-content: center;
  border: none;
  background: none;
  cursor: pointer;
  color: var(--gray-400);
  padding: 6px;
  border-radius: 8px;
  transition: var(--transition-fast);
}

.modal-close:hover {
  background: var(--gray-100);
  color: var(--gray-700);
}

.modal-body {
  padding: 24px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.success-banner {
  background: var(--success-50);
  border: 1px solid #bbf7d0;
  border-radius: var(--radius-md);
  padding: 10px 14px;
  color: var(--success-600);
  font-size: 14px;
}

.error-banner-modal {
  background: var(--danger-50);
  border: 1px solid #fecaca;
  border-radius: var(--radius-md);
  padding: 10px 14px;
  color: var(--danger-600);
  font-size: 14px;
}

.form-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.form-field label {
  font-size: 14px;
  color: var(--gray-600);
  font-weight: 500;
}

.form-field input {
  padding: 12px 16px;
  border: 2px solid var(--gray-200);
  border-radius: var(--radius-md);
  font-size: 15px;
  font-family: inherit;
  color: var(--gray-700);
  background: #f5f7fb;
  outline: none;
  transition: var(--transition-base);
}

.form-field input:focus {
  border-color: var(--primary-400);
  background: #fff;
  box-shadow: 0 0 0 4px rgba(59, 130, 246, 0.1);
}

.new-task-work-type {
  height: 42px;
  min-width: 130px;
  border: 2px solid var(--gray-200);
  border-radius: var(--radius-md);
  padding: 0 10px;
  color: var(--gray-700);
  background: #fff;
}
.readonly-input {
  background: var(--gray-100);
  color: var(--gray-400);
  cursor: not-allowed;
}

.submit-btn {
  width: 100%;
  padding: 13px;
  background: var(--primary-600);
  color: #fff;
  border: none;
  border-radius: var(--radius-md);
  font-size: 16px;
  font-weight: 600;
  font-family: inherit;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  box-shadow: 0 2px 8px rgba(31, 99, 214, 0.18);
  transition: var(--transition-base);
  margin-top: 4px;
}

.submit-btn:hover:not(:disabled) {
  background: var(--primary-700);
  box-shadow: 0 4px 12px rgba(31, 99, 214, 0.24);
  transform: translateY(-1px);
}

.submit-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.btn-spinner {
  width: 18px;
  height: 18px;
  border: 2px solid rgba(255, 255, 255, 0.3);
  border-top-color: #fff;
  border-radius: 50%;
  animation: btn-spin 0.6s linear infinite;
}

@keyframes btn-spin {
  to {
    transform: rotate(360deg);
  }
}
</style>

<style scoped>
.advanced-filter-bar { display: flex; flex-wrap: wrap; gap: 8px; margin: -4px 0 14px; align-items: center; padding: 10px; border: 1px solid var(--gray-100); border-radius: var(--radius-md); background: #f8fafc; }
.filter-field { height: 32px; border: 1px solid var(--gray-200); border-radius: var(--radius-md); background: #fff; padding: 0 10px; font-size: 13px; color: var(--gray-700); }
.filter-field.keyword { min-width: 220px; flex: 1; }
.task-keyword-search { margin: 0; box-sizing: border-box; }
.task-keyword-search .active-search-input { padding: 0; font-size: 13px; }
.filter-field.date { width: 138px; }
.filter-reset-btn { height: 32px; padding: 0 12px; border: 1px solid var(--gray-200); border-radius: var(--radius-md); background: var(--gray-50); color: var(--gray-600); cursor: pointer; }
.tab-count { display: inline-flex; margin-left: 6px; min-width: 18px; height: 18px; align-items: center; justify-content: center; border-radius: 999px; background: #fee2e2; color: #dc2626; font-size: 11px; }
</style>












<style scoped src="../assets/ui-refresh.css"></style>
