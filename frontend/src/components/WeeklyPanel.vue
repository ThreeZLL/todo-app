<script setup lang="ts">
import { ref } from 'vue'
import { useTodoStore } from '@/stores/todo'
import type { WeeklyTodoItem } from '@/types/todo'

const store = useTodoStore()
const summaryText = ref('')
const generating = ref(false)
const copied = ref(false)
const activeSubTab = ref<'detail' | 'summary'>('detail')

function escHtml(str: string): string {
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
}

function buildReportText(): string {
  if (!store.weeklyData) return ''
  const d = store.weeklyData
  let txt = `【本周时间范围】${d.week_start} 至 ${d.week_end}\n\n【已完成工作】\n`
  if (d.completed.length === 0) {
    txt += '（无）\n'
  } else {
    d.completed.forEach((t, i) => {
      txt += `${i + 1}. ${t.text}${t.week_day_label ? '（' + t.week_day_label + '）' : ''}`
      if (t.started_at) txt += `  开始：${t.started_at}`
      if (t.completed_at) txt += `  完成：${t.completed_at}`
      txt += '\n'
      t.progress_logs.forEach((log, li) => {
        txt += `   完成记录${t.progress_logs.length - li}：${log.content}（${log.created_at}）\n`
      })
    })
  }
  txt += '\n【进行中工作】\n'
  if (d.active.length === 0) {
    txt += '（无）\n'
  } else {
    d.active.forEach((t, i) => {
      txt += `${i + 1}. ${t.text}${t.week_day_label ? '（' + t.week_day_label + '）' : ''}`
      if (t.started_at) txt += `  开始：${t.started_at}`
      txt += '\n'
      t.progress_logs.forEach((log, li) => {
        txt += `   完成记录${t.progress_logs.length - li}：${log.content}（${log.created_at}）\n`
      })
    })
  }
  return txt
}

async function generateSummary() {
  const reportText = buildReportText()
  if (!reportText) return
  generating.value = true
  summaryText.value = ''
  // 生成时切到总结 tab，显示加载状态
  activeSubTab.value = 'summary'
  try {
    summaryText.value = await store.generateSummary(reportText)
  } catch (e) {
    activeSubTab.value = 'detail'
    alert('生成失败：' + (e as Error).message)
  } finally {
    generating.value = false
  }
}

async function copySummary() {
  await navigator.clipboard.writeText(summaryText.value)
  copied.value = true
  setTimeout(() => { copied.value = false }, 2000)
}

function renderTodoItem(t: WeeklyTodoItem, index: number, showCompleted: boolean): string {
  let html = `<div class="weekly-task-item">`
  html += `<div class="weekly-task-header">`
  html += `<span class="weekly-task-num">${index + 1}.</span>`
  html += `<span class="weekly-task-name">${escHtml(t.text)}</span>`
  html += `<span class="weekly-task-meta">${t.week_day_label || '未分配'}</span>`
  html += `</div>`
  if (t.started_at || (showCompleted && t.completed_at)) {
    html += `<div class="weekly-task-time">`
    if (t.started_at) html += `<span>开始：${t.started_at}</span>`
    if (showCompleted && t.completed_at) html += `<span>完成：${t.completed_at}</span>`
    html += `</div>`
  }
  if (t.progress_logs.length > 0) {
    html += `<div class="weekly-logs">`
    t.progress_logs.forEach((log, li) => {
      html += `<div class="weekly-log-item"><span class="weekly-log-num">${t.progress_logs.length - li}.</span><span class="weekly-log-content">${escHtml(log.content)}</span><span class="weekly-log-time">${log.created_at}</span></div>`
    })
    html += `</div>`
  }
  html += `</div>`
  return html
}
</script>

<template>
  <div class="weekly-panel">
    <div v-if="store.loading && !generating" class="weekly-loading">加载中...</div>
    <div v-else-if="store.error" class="weekly-loading">加载失败：{{ store.error }}</div>
    <template v-else-if="store.weeklyData">
      <!-- 顶部：时间范围 + AI 生成按钮 -->
      <div class="weekly-header">
        <span class="weekly-range">{{ store.weeklyData.week_start }} 至 {{ store.weeklyData.week_end }}</span>
        <button class="summary-btn" type="button" :disabled="generating" @click="generateSummary">
          {{ generating ? '生成中...' : '✨ AI 生成总结' }}
        </button>
      </div>

      <!-- 子 Tab 切换栏 -->
      <div class="weekly-sub-tabs">
        <button
          class="weekly-sub-tab"
          :class="{ active: activeSubTab === 'detail' }"
          type="button"
          @click="activeSubTab = 'detail'"
        >本周详情</button>
        <button
          class="weekly-sub-tab"
          :class="{ active: activeSubTab === 'summary' }"
          type="button"
          @click="activeSubTab = 'summary'"
        >
          AI 总结
          <span v-if="summaryText" class="weekly-sub-tab-dot"></span>
        </button>
      </div>

      <!-- 本周详情 -->
      <div v-show="activeSubTab === 'detail'" class="weekly-content">
        <!-- 已完成 -->
        <div class="weekly-section">
          <div class="weekly-section-title completed-title">
            已完成工作（{{ store.weeklyData.completed.length }} 项）
          </div>
          <div v-if="store.weeklyData.completed.length === 0" class="weekly-empty">本周暂无已完成任务</div>
          <div
            v-for="(t, i) in store.weeklyData.completed"
            :key="t.id"
            class="weekly-task-item"
          >
            <div class="weekly-task-header">
              <span class="weekly-task-num">{{ i + 1 }}.</span>
              <span class="weekly-task-name">{{ t.text }}</span>
              <span class="weekly-task-meta">{{ t.week_day_label || '未分配' }}</span>
            </div>
            <div v-if="t.started_at || t.completed_at" class="weekly-task-time">
              <span v-if="t.started_at">开始：{{ t.started_at }}</span>
              <span v-if="t.completed_at">完成：{{ t.completed_at }}</span>
            </div>
            <div v-if="t.progress_logs.length > 0" class="weekly-logs">
              <div v-for="(log, li) in t.progress_logs" :key="log.id" class="weekly-log-item">
                <span class="weekly-log-num">{{ t.progress_logs.length - li }}.</span>
                <span class="weekly-log-content">{{ log.content }}</span>
                <span class="weekly-log-time">{{ log.created_at }}</span>
              </div>
            </div>
          </div>
        </div>

        <!-- 进行中 -->
        <div class="weekly-section">
          <div class="weekly-section-title active-title">
            进行中工作（{{ store.weeklyData.active.length }} 项）
          </div>
          <div v-if="store.weeklyData.active.length === 0" class="weekly-empty">暂无进行中任务</div>
          <div
            v-for="(t, i) in store.weeklyData.active"
            :key="t.id"
            class="weekly-task-item"
          >
            <div class="weekly-task-header">
              <span class="weekly-task-num">{{ i + 1 }}.</span>
              <span class="weekly-task-name">{{ t.text }}</span>
              <span class="weekly-task-meta">{{ t.week_day_label || '未分配' }}</span>
            </div>
            <div v-if="t.started_at" class="weekly-task-time">
              <span>开始：{{ t.started_at }}</span>
            </div>
            <div v-if="t.progress_logs.length > 0" class="weekly-logs">
              <div v-for="(log, li) in t.progress_logs" :key="log.id" class="weekly-log-item">
                <span class="weekly-log-num">{{ t.progress_logs.length - li }}.</span>
                <span class="weekly-log-content">{{ log.content }}</span>
                <span class="weekly-log-time">{{ log.created_at }}</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- AI 总结 Tab -->
      <div v-show="activeSubTab === 'summary'" class="summary-area">
        <!-- 生成中占位 -->
        <div v-if="generating" class="summary-generating">
          <svg class="summary-spinner" xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a9 9 0 1 1-6.219-8.56"/></svg>
          <span>AI 正在生成周报总结，请稍候...</span>
        </div>
        <template v-else-if="summaryText">
          <div class="summary-title">AI 周工作总结</div>
          <div class="summary-text">{{ summaryText }}</div>
          <button class="copy-btn" type="button" @click="copySummary">
            {{ copied ? '已复制！' : '复制总结' }}
          </button>
        </template>
        <div v-else class="summary-empty">
          <svg xmlns="http://www.w3.org/2000/svg" width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2a10 10 0 1 0 10 10"/><path d="M12 6v6l4 2"/></svg>
          <p>点击上方「✨ AI 生成总结」按钮，自动生成本周工作总结</p>
        </div>
      </div>
    </template>
  </div>
</template>
