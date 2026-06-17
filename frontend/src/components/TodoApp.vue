<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useTodoStore } from '@/stores/todo'
import TaskList from '@/components/TaskList.vue'
import WeeklyPanel from '@/components/WeeklyPanel.vue'
import type { FilterType } from '@/types/todo'

const store = useTodoStore()
const taskInput = ref('')

const filterLabels: Record<FilterType, string> = {
  all: '代办事项',
  active: '进行中',
  completed: '已完成',
  weekly: '周报',
}

async function handleAddTask() {
  const text = taskInput.value.trim()
  if (!text) return
  try {
    await store.addTask(text)
    taskInput.value = ''
  } catch (e) {
    alert('添加失败：' + (e as Error).message)
  }
}

function handleFilterChange(filter: FilterType) {
  store.setFilter(filter)
  if (filter === 'weekly') {
    store.loadWeeklyReport()
  }
}

onMounted(() => {
  store.loadTasks()
})
</script>

<template>
  <div class="app-wrapper">
    <header class="app-header">
      <div class="header-content">
        <h1>待办事项</h1>
        <p class="subtitle">高效管理每一天</p>
      </div>
      <div class="header-image">
        <img src="/images/todo-hero.png" alt="待办事项插图" />
      </div>
    </header>

    <main class="todo-container">
      <!-- 输入区 -->
      <div v-if="store.currentFilter !== 'weekly'" class="input-section">
        <input
          v-model="taskInput"
          type="text"
          placeholder="输入新任务..."
          autocomplete="off"
          @keydown.enter="handleAddTask"
        />
        <button type="button" @click="handleAddTask">
          <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
            <line x1="12" y1="5" x2="12" y2="19"></line>
            <line x1="5" y1="12" x2="19" y2="12"></line>
          </svg>
          <span>添加</span>
        </button>
      </div>

      <!-- 筛选 Tab -->
      <div class="filter-tabs">
        <button
          v-for="(label, key) in filterLabels"
          :key="key"
          class="filter-tab"
          :class="{ active: store.currentFilter === key }"
          @click="handleFilterChange(key as FilterType)"
        >
          {{ label }}
        </button>
      </div>

      <!-- 周几筛选栏 -->
      <div v-if="store.currentFilter === 'active'" class="week-filter-bar">
        <button
          class="week-filter-btn"
          :class="{ active: store.currentWeek === 0 }"
          @click="store.setWeek(0)"
        >持续跟进</button>
        <button
          v-for="d in 7"
          :key="d"
          class="week-filter-btn"
          :class="{ active: store.currentWeek === d }"
          @click="store.setWeek(d)"
        >{{ store.WEEK_DAYS[d] }}</button>
      </div>

      <!-- 进行中模糊搜索框 -->
      <div v-if="store.currentFilter === 'active'" class="active-search-bar">
        <span class="active-search-icon">
          <svg xmlns="http://www.w3.org/2000/svg" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
        </span>
        <input
          v-model="store.activeSearchKeyword"
          class="active-search-input"
          type="text"
          placeholder="搜索任务..."
          autocomplete="off"
          @input="store.setPage(1)"
        />
        <button
          v-if="store.activeSearchKeyword"
          class="active-search-clear"
          type="button"
          @click="store.activeSearchKeyword = ''; store.setPage(1)"
        >
          <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
        </button>
      </div>

      <!-- 已完成模糊搜索框 -->
      <div v-if="store.currentFilter === 'completed'" class="active-search-bar">
        <span class="active-search-icon">
          <svg xmlns="http://www.w3.org/2000/svg" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
        </span>
        <input
          v-model="store.completedSearchKeyword"
          class="active-search-input"
          type="text"
          placeholder="搜索已完成任务..."
          autocomplete="off"
          @input="store.setPage(1)"
        />
        <button
          v-if="store.completedSearchKeyword"
          class="active-search-clear"
          type="button"
          @click="store.completedSearchKeyword = ''; store.setPage(1)"
        >
          <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
        </button>
      </div>

      <!-- 任务列表 -->
      <TaskList v-if="store.currentFilter !== 'weekly'" />

      <!-- 周报面板 -->
      <WeeklyPanel v-if="store.currentFilter === 'weekly'" />

      <!-- 底部统计 -->
      <footer v-if="store.currentFilter !== 'weekly'" class="app-footer">
        <div class="stats">
          <span class="stat-item">
            <span class="stat-dot pending"></span>
            <span>{{ store.pendingCount }}</span> 待办
          </span>
          <span class="stat-item">
            <span class="stat-dot active"></span>
            <span>{{ store.activeCount }}</span> 进行中
          </span>
          <span class="stat-item">
            <span class="stat-dot completed"></span>
            <span>{{ store.completedCount }}</span> 已完成
          </span>
        </div>
      </footer>
    </main>
  </div>
</template>
