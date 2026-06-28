<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { useTodoStore } from '@/stores/todo'
import { useAuthStore } from '@/stores/auth'
import { usePermissionStore } from '@/stores/permission'
import { changePassword } from '@/api/auth'
import TaskList from '@/components/TaskList.vue'
import WeeklyPanel from '@/components/WeeklyPanel.vue'
import PdfConverter from '@/components/PdfConverter.vue'
import WordCompare from '@/components/WordCompare.vue'
import ExcelCompare from '@/components/ExcelCompare.vue'
import QuickLinks from '@/components/QuickLinks.vue'
import UserManagementView from '@/views/UserManagementView.vue'
import OrgManagementView from '@/views/OrgManagementView.vue'
import RoleManagementView from '@/views/RoleManagementView.vue'
import WorkTypeManagementView from '@/views/WorkTypeManagementView.vue'
import type { FilterType } from '@/types/todo'

/** 侧边栏页面类型 */
type PageType = 'todo' | 'weekly' | 'pdf' | 'pdf-to-word' | 'word-compare' | 'excel-compare' | 'quick-links' | 'user-management' | 'org-management' | 'role-management' | 'work-type-management'

const store = useTodoStore()
const router = useRouter()
const authStore = useAuthStore()
const permStore = usePermissionStore()
const taskInput = ref('')
const selectedWorkTypeId = ref<number | null>(null)

const taskSearchPlaceholder = computed(() => {
  if (store.currentFilter === 'active') return '搜索进行中任务...'
  if (store.currentFilter === 'completed') return '搜索已完成任务...'
  return '按编号/任务/创建人搜索'
})

function clearTaskKeyword(): void {
  store.advancedFilters.keyword = ''
  store.setPage(1)
}

/** 安全提取错误消息，避免 [object Object] */
function errMsg(e: unknown): string {
  if (e instanceof Error) return e.message
  if (typeof e === 'string') return e
  return JSON.stringify(e)
}

/** 菜单权限控制 */
const canViewTodo = computed(() => permStore.hasPermission('todo:view'))
const canViewWeekly = computed(() => permStore.hasPermission('weekly:view'))
const canViewPdf = computed(() => permStore.hasPermission('pdf:view'))
const canManageUser = computed(() => permStore.hasPermission('user:manage'))
const canManageOrg = computed(() => permStore.hasPermission('org:manage'))
const canManageRole = computed(() => permStore.hasPermission('role:manage'))
const canManageWorkType = computed(() => permStore.hasPermission('work_type:manage'))
const canAdjustWorkType = computed(() => permStore.isAdmin || permStore.hasPermission('todo:view_dept'))
const showTodoMenu = computed(() => canViewTodo.value || canViewWeekly.value)
const showToolsMenu = computed(() => canViewPdf.value)
const showSystemMenu = computed(() => canManageUser.value || canManageOrg.value || canManageRole.value || canManageWorkType.value)

// 当前激活页面
const activePage = ref<PageType>('todo')

// 展开的父菜单
const expandedMenus = ref<Set<string>>(new Set(['todo', 'tools', 'system']))

// 下拉菜单状态
const showDropdown = ref(false)

// 修改密码弹窗状态
const showPasswordModal = ref(false)
const oldPassword = ref('')
const newPassword = ref('')
const confirmPassword = ref('')
const passwordLoading = ref(false)
const passwordError = ref('')
const passwordSuccess = ref('')

/** 当前页面标题（顶栏动态显示） */
const pageTitle = computed<string>(() => {
  const titles: Record<PageType, string> = {
    'todo': '待办事项',
    'weekly': '周报',
    'pdf': '转换成PDF',
    'pdf-to-word': 'PDF转Word',
    'word-compare': 'Word比对',
    'excel-compare': 'Excel比对',
    'quick-links': '快捷入口',
    'user-management': '用户管理',
    'org-management': '机构管理',
    'role-management': '角色管理',
    'work-type-management': '工作类型管理',
  }
  return titles[activePage.value]
})

/** 切换父菜单展开/折叠 */
function toggleMenu(key: string): void {
  if (expandedMenus.value.has(key)) {
    expandedMenus.value.delete(key)
  } else {
    expandedMenus.value.add(key)
  }
}

/** 选择子菜单页面 */
function selectPage(page: PageType): void {
  activePage.value = page
  if (page === 'todo') {
    store.setFilter('all')
  } else if (page === 'weekly') {
    store.setFilter('weekly')
    store.loadWeeklyReport()
  } else if (page === 'pdf') {
    store.setFilter('pdf')
  } else if (page === 'pdf-to-word') {
    store.setFilter('pdf-to-word')
  } else if (page === 'word-compare') {
    store.setFilter('word-compare')
  } else if (page === 'excel-compare') {
    store.setFilter('excel-compare')
  } else if (page === 'quick-links') {
    store.setFilter('quick-links')
  }
}

/** 切换任务子筛选（待实施/进行中/已完成） */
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

/** 切换下拉菜单 */
function toggleDropdown(): void {
  showDropdown.value = !showDropdown.value
}

/** 关闭下拉菜单 */
function closeDropdown(): void {
  showDropdown.value = false
}

/** 打开修改密码弹窗 */
function openPasswordModal(): void {
  closeDropdown()
  oldPassword.value = ''
  newPassword.value = ''
  confirmPassword.value = ''
  passwordError.value = ''
  passwordSuccess.value = ''
  showPasswordModal.value = true
}

/** 关闭修改密码弹窗 */
function closePasswordModal(): void {
  showPasswordModal.value = false
}

/** 提交修改密码 */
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

/** 退出登录 */
function handleLogout(): void {
  closeDropdown()
  authStore.logout()
  router.push({ name: 'login' })
}

/** 点击外部关闭下拉菜单 */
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
    <!-- ===== 左侧菜单栏 ===== -->
    <aside class="sidebar">
      <div class="sidebar-logo">
        <div class="logo-icon">
          <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M9 11l3 3L22 4"></path><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"></path></svg>
        </div>
        <h1>待办系统</h1>
      </div>

      <nav class="sidebar-menu">
        <!-- 待办事项 -->
        <div v-if="showTodoMenu" class="menu-group">
          <div class="menu-parent" @click="toggleMenu('todo')">
            <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 11l3 3L22 4"></path><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"></path></svg>
            <span>待办事项</span>
            <svg class="menu-arrow" :class="{ expanded: expandedMenus.has('todo') }" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="9 18 15 12 9 6"></polyline></svg>
          </div>
          <div v-if="expandedMenus.has('todo')" class="menu-children">
            <button
              v-if="canViewTodo"
              class="menu-child"
              :class="{ active: activePage === 'todo' }"
              @click="selectPage('todo')"
            >待办事项</button>
            <button
              v-if="canViewWeekly"
              class="menu-child"
              :class="{ active: activePage === 'weekly' }"
              @click="selectPage('weekly')"
            >周报</button>
          </div>
        </div>

        <!-- 常用工具 -->
        <div v-if="showToolsMenu" class="menu-group">
          <div class="menu-parent" @click="toggleMenu('tools')">
            <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"></path></svg>
            <span>常用工具</span>
            <svg class="menu-arrow" :class="{ expanded: expandedMenus.has('tools') }" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="9 18 15 12 9 6"></polyline></svg>
          </div>
          <div v-if="expandedMenus.has('tools')" class="menu-children">
            <button
              v-if="canViewPdf"
              class="menu-child"
              :class="{ active: activePage === 'quick-links' }"
              @click="selectPage('quick-links')"
            >快捷入口</button>
            <button
              v-if="canViewPdf"
              class="menu-child"
              :class="{ active: activePage === 'pdf' }"
              @click="selectPage('pdf')"
            >转换成PDF</button>
            <button
              v-if="canViewPdf"
              class="menu-child"
              :class="{ active: activePage === 'pdf-to-word' }"
              @click="selectPage('pdf-to-word')"
            >PDF转Word</button>
            <button
              v-if="canViewPdf"
              class="menu-child"
              :class="{ active: activePage === 'word-compare' }"
              @click="selectPage('word-compare')"
            >Word比对</button>
            <button
              v-if="canViewPdf"
              class="menu-child"
              :class="{ active: activePage === 'excel-compare' }"
              @click="selectPage('excel-compare')"
            >Excel比对</button>
          </div>
        </div>

        <!-- 系统管理 -->
        <div v-if="showSystemMenu" class="menu-group">
          <div class="menu-parent" @click="toggleMenu('system')">
            <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"></circle><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"></path></svg>
            <span>系统管理</span>
            <svg class="menu-arrow" :class="{ expanded: expandedMenus.has('system') }" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="9 18 15 12 9 6"></polyline></svg>
          </div>
          <div v-if="expandedMenus.has('system')" class="menu-children">
            <button
              v-if="canManageUser"
              class="menu-child"
              :class="{ active: activePage === 'user-management' }"
              @click="selectPage('user-management')"
            >用户管理</button>
            <button
              v-if="canManageOrg"
              class="menu-child"
              :class="{ active: activePage === 'org-management' }"
              @click="selectPage('org-management')"
            >机构管理</button>
            <button
              v-if="canManageRole"
              class="menu-child"
              :class="{ active: activePage === 'role-management' }"
              @click="selectPage('role-management')"
            >角色管理</button>
            <button
              v-if="canManageWorkType"
              class="menu-child"
              :class="{ active: activePage === 'work-type-management' }"
              @click="selectPage('work-type-management')"
            >工作类型管理</button>
          </div>
        </div>
      </nav>
    </aside>

    <!-- ===== 主内容区 ===== -->
    <div class="main-area">
      <!-- 顶部栏 -->
      <header class="top-bar">
        <div class="top-bar-left">
          <h2>{{ pageTitle }}</h2>
        </div>
        <div class="header-right">
          <div class="user-dropdown-wrapper">
            <span
              v-if="authStore.user"
              class="user-info"
              @click="toggleDropdown"
            >
              <span class="user-avatar">{{ authStore.user.username.charAt(0).toUpperCase() }}</span>
              {{ authStore.user.username }}
              <svg class="dropdown-arrow" :class="{ rotated: showDropdown }" xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"></polyline></svg>
            </span>

            <div v-if="showDropdown" class="dropdown-menu">
              <button class="dropdown-item" @click="openPasswordModal">
                <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"></path><circle cx="12" cy="7" r="4"></circle></svg>
                个人信息
              </button>
              <button class="dropdown-item logout" @click="handleLogout">
                <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"></path><polyline points="16 17 21 12 16 7"></polyline><line x1="21" y1="12" x2="9" y2="12"></line></svg>
                退出
              </button>
            </div>
          </div>
        </div>
      </header>

      <!-- 内容区 -->
      <main class="content-area">
        <div class="content-card">
        <!-- 待办事项页面 -->
        <template v-if="activePage === 'todo'">
          <!-- 子筛选 Tab -->
          <div class="sub-tabs">
            <button class="sub-tab" :class="{ active: store.currentFilter === 'all' }" @click="handleSubFilter('all')">待实施</button>
            <button class="sub-tab" :class="{ active: store.currentFilter === 'active' }" @click="handleSubFilter('active')">进行中</button>
            <button class="sub-tab" :class="{ active: store.currentFilter === 'completed' }" @click="handleSubFilter('completed')">已完成</button>
          </div>

          <!-- 高级筛选 -->
          <div class="advanced-filter-bar">
            <div v-if="['all', 'active', 'completed'].includes(store.currentFilter)" class="active-search-bar task-keyword-search filter-field keyword">
              <span class="active-search-icon"><svg xmlns="http://www.w3.org/2000/svg" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg></span>
              <input v-model="store.advancedFilters.keyword" class="active-search-input" type="text" :placeholder="taskSearchPlaceholder" autocomplete="off" @input="store.setPage(1)" />
              <button v-if="store.advancedFilters.keyword" class="active-search-clear" type="button" @click="clearTaskKeyword"><svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg></button>
            </div>
            <select v-model="store.advancedFilters.creatorId" class="filter-field" @change="store.setPage(1)">
              <option :value="null">全部创建人</option>
              <option v-for="user in store.creatorOptions" :key="user.id" :value="user.id">{{ user.real_name || user.username }}</option>
            </select>
            <select v-model="store.advancedFilters.assigneeId" class="filter-field" @change="store.setPage(1)">
              <option :value="null">全部负责人</option>
              <option v-for="user in store.assigneeOptions" :key="user.id" :value="user.id">{{ user.real_name || user.username }}</option>
            </select>
            <select v-model="store.advancedFilters.orgId" class="filter-field" @change="store.setPage(1)">
              <option :value="null">全部部门</option>
              <option v-for="org in store.orgOptions" :key="org.id" :value="org.id">{{ org.name }}</option>
            </select>
            <select v-model="store.advancedFilters.workTypeId" class="filter-field" @change="store.setPage(1)">
              <option value="all">全部工作类型</option>
              <option value="unclassified">未分类</option>
              <option v-for="type in store.workTypes" :key="type.id" :value="type.id">{{ type.name }}</option>
            </select>            <input v-model="store.advancedFilters.startDate" class="filter-field date" type="date" title="开始日期" @change="store.setPage(1)" />
            <input v-model="store.advancedFilters.endDate" class="filter-field date" type="date" title="结束日期" @change="store.setPage(1)" />
            <button class="filter-reset-btn" type="button" @click="store.resetAdvancedFilters">重置</button>
          </div>

          <!-- 周几筛选栏 -->
          <div v-if="store.currentFilter === 'active'" class="week-filter-bar">
            <button class="week-filter-btn" :class="{ active: store.currentWeek === 0 }" @click="store.setWeek(0)">持续跟进</button>
            <button v-for="d in 7" :key="d" class="week-filter-btn" :class="{ active: store.currentWeek === d }" @click="store.setWeek(d)">{{ store.WEEK_DAYS[d] }}</button>
          </div>


          <!-- 输入区 -->
          <div v-if="store.currentFilter === 'all'" class="input-section">
            <input v-model="taskInput" type="text" placeholder="输入新任务..." autocomplete="off" @keydown.enter="handleAddTask" />
            <span v-if="authStore.user" class="new-task-creator" :title="authStore.user.username">
              创建人：{{ authStore.user.real_name || authStore.user.username }}
            </span>
            <select v-if="canAdjustWorkType" v-model="selectedWorkTypeId" class="new-task-work-type">
              <option :value="null">未分类</option>
              <option v-for="type in store.workTypes" :key="type.id" :value="type.id">{{ type.name }}</option>
            </select>
            <button type="button" @click="handleAddTask">
              <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="5" x2="12" y2="19"></line><line x1="5" y1="12" x2="19" y2="12"></line></svg>
              <span>添加</span>
            </button>
          </div>

          <!-- 任务列表 -->
          <TaskList />

          <!-- 底部统计 -->
          <footer class="app-footer">
            <div class="stats">
              <span class="stat-item"><span class="stat-dot pending"></span><span>{{ store.pendingCount }}</span> 待办</span>
              <span class="stat-item"><span class="stat-dot active"></span><span>{{ store.activeCount }}</span> 进行中</span>
              <span class="stat-item"><span class="stat-dot completed"></span><span>{{ store.completedCount }}</span> 已完成</span>
            </div>
          </footer>
        </template>

        <!-- 周报页面 -->
        <WeeklyPanel v-if="activePage === 'weekly'" />

        <!-- PDF 转换页面 -->
        <PdfConverter v-if="activePage === 'pdf'" mode="to-pdf" />

        <!-- PDF 转 Word 页面 -->
        <PdfConverter v-if="activePage === 'pdf-to-word'" mode="to-word" />

        <!-- Word 文档比对页面 -->
        <WordCompare v-if="activePage === 'word-compare'" />

        <!-- Excel 表格比对页面 -->
        <ExcelCompare v-if="activePage === 'excel-compare'" />

        <!-- 常用网站快捷入口 -->
        <QuickLinks v-if="activePage === 'quick-links'" />

        <!-- 用户管理 -->
        <UserManagementView v-if="activePage === 'user-management'" />

        <!-- 机构管理 -->
        <OrgManagementView v-if="activePage === 'org-management'" />

        <!-- 角色管理 -->
        <RoleManagementView v-if="activePage === 'role-management'" />

        <!-- 工作类型管理 -->
        <WorkTypeManagementView v-if="activePage === 'work-type-management'" />
        </div>
      </main>
    </div>

    <!-- 修改密码弹窗 -->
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
          <div class="form-field"><label>新密码</label><input v-model="newPassword" type="password" placeholder="请输入新密码（至少6位）" autocomplete="new-password" :disabled="passwordLoading" /></div>
          <div class="form-field"><label>确认密码</label><input v-model="confirmPassword" type="password" placeholder="请再次输入新密码" autocomplete="new-password" :disabled="passwordLoading" @keydown.enter="handleChangePassword" /></div>
          <button class="submit-btn" :disabled="passwordLoading" @click="handleChangePassword"><span v-if="passwordLoading" class="btn-spinner" />{{ passwordLoading ? '提交中...' : '提交' }}</button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
/* ===== 整体布局 ===== */
.app-layout {
  display: flex;
  min-height: 100vh;
}

/* ===== 左侧菜单栏 ===== */
.sidebar {
  width: 230px;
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
  gap: 10px;
  padding: 20px 20px;
  border-bottom: 1px solid var(--gray-100);
}

.logo-icon {
  width: 36px;
  height: 36px;
  border-radius: 10px;
  background: linear-gradient(135deg, var(--primary-500), var(--primary-700));
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  flex-shrink: 0;
  box-shadow: 0 4px 12px rgba(59, 130, 246, 0.3);
}

.sidebar-logo h1 {
  font-size: 17px;
  color: var(--gray-700);
  margin: 0;
  font-weight: 700;
  letter-spacing: -0.02em;
}

.sidebar-menu {
  flex: 1;
  padding: 12px 10px;
}

.menu-group {
  margin-bottom: 4px;
}

.menu-parent {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  color: var(--gray-600);
  cursor: pointer;
  font-size: 14px;
  font-weight: 500;
  transition: var(--transition-fast);
  user-select: none;
  border-radius: 10px;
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
  padding-left: 20px;
}

.menu-child {
  padding: 8px 12px;
  border: none;
  background: none;
  color: var(--gray-500);
  font-size: 13px;
  font-family: inherit;
  cursor: pointer;
  text-align: left;
  transition: var(--transition-fast);
  border-radius: 8px;
}

.menu-child:hover {
  color: var(--primary-600);
  background: var(--primary-50);
}

.menu-child.active {
  color: #fff;
  background: linear-gradient(135deg, var(--primary-500), var(--primary-600));
  font-weight: 600;
  box-shadow: 0 2px 8px rgba(59, 130, 246, 0.3);
}

/* ===== 主内容区 ===== */
.main-area {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
  background: var(--gray-50);
}

/* ===== 顶部栏 ===== */
.top-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 28px;
  height: 60px;
  background: #fff;
  border-bottom: 1px solid var(--gray-100);
  flex-shrink: 0;
}

.top-bar-left h2 {
  font-size: 18px;
  color: var(--gray-800);
  margin: 0;
  font-weight: 700;
  letter-spacing: -0.02em;
}

.header-right {
  display: flex;
  align-items: center;
}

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
  border-radius: 30px;
  transition: var(--transition-fast);
}

.user-info:hover {
  background: var(--gray-100);
}

.user-avatar {
  width: 30px;
  height: 30px;
  border-radius: 50%;
  background: linear-gradient(135deg, var(--primary-400), var(--primary-600));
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
  border-radius: 12px;
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.12);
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
  padding: 10px 12px;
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

/* ===== 内容区 ===== */
.content-area {
  flex: 1;
  padding: 24px 28px;
  overflow-y: auto;
}

.content-card {
  background: #fff;
  border-radius: 16px;
  padding: 24px;
  border: 1px solid var(--gray-100);
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04);
}

/* ===== 子筛选 Tab ===== */
.sub-tabs {
  display: flex;
  gap: 8px;
  margin-bottom: 20px;
}

.sub-tab {
  padding: 7px 18px;
  font-size: 13px;
  font-weight: 500;
  font-family: inherit;
  color: var(--gray-500);
  background: var(--gray-50);
  border: none;
  border-radius: 20px;
  cursor: pointer;
  transition: var(--transition-fast);
}

.sub-tab:hover {
  color: var(--primary-600);
  background: var(--primary-50);
}

.sub-tab.active {
  color: #fff;
  background: linear-gradient(135deg, var(--primary-500), var(--primary-600));
  box-shadow: 0 2px 8px rgba(59, 130, 246, 0.3);
}

/* ===== 修改密码弹窗 ===== */
.modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.4);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
  backdrop-filter: blur(4px);
}

.modal-card {
  background: #fff;
  border-radius: 20px;
  width: 90%;
  max-width: 400px;
  box-shadow: 0 24px 64px rgba(0, 0, 0, 0.2);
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
  border-radius: 10px;
  padding: 10px 14px;
  color: var(--success-600);
  font-size: 14px;
}

.error-banner-modal {
  background: var(--danger-50);
  border: 1px solid #fecaca;
  border-radius: 10px;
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
  border-radius: 12px;
  font-size: 15px;
  font-family: inherit;
  color: var(--gray-700);
  background: var(--gray-50);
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
  border-radius: 12px;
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
  background: linear-gradient(135deg, var(--primary-500), var(--primary-600));
  color: #fff;
  border: none;
  border-radius: 12px;
  font-size: 16px;
  font-weight: 600;
  font-family: inherit;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  box-shadow: 0 4px 12px rgba(59, 130, 246, 0.3);
  transition: var(--transition-base);
  margin-top: 4px;
}

.submit-btn:hover:not(:disabled) {
  background: linear-gradient(135deg, var(--primary-600), var(--primary-700));
  box-shadow: 0 6px 20px rgba(59, 130, 246, 0.4);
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
.advanced-filter-bar { display: flex; flex-wrap: wrap; gap: 8px; margin: -8px 0 16px; align-items: center; }
.filter-field { height: 34px; border: 1px solid var(--gray-200); border-radius: var(--radius-md); background: #fff; padding: 0 10px; font-size: 13px; color: var(--gray-700); }
.filter-field.keyword { min-width: 220px; flex: 1; }
.task-keyword-search { margin: 0; box-sizing: border-box; }
.task-keyword-search .active-search-input { padding: 0; font-size: 13px; }
.filter-field.date { width: 138px; }
.filter-reset-btn { height: 34px; padding: 0 12px; border: 1px solid var(--gray-200); border-radius: var(--radius-md); background: var(--gray-50); color: var(--gray-600); cursor: pointer; }
.tab-count { display: inline-flex; margin-left: 6px; min-width: 18px; height: 18px; align-items: center; justify-content: center; border-radius: 999px; background: #fee2e2; color: #dc2626; font-size: 11px; }
</style>
