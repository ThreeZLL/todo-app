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
        >未分配</button>
        <button
          v-for="d in 7"
          :key="d"
          class="week-filter-btn"
          :class="{ active: store.currentWeek === d }"
          @click="store.setWeek(d)"
        >{{ store.WEEK_DAYS[d] }}</button>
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
