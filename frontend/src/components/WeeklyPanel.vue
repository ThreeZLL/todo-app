<script setup lang="ts">
import { ref, computed, watch, nextTick } from 'vue'
import { useTodoStore } from '@/stores/todo'
import type { WeeklyTodoItem } from '@/types/todo'

const store = useTodoStore()
const summaryText = ref('')
const generating = ref(false)
const copied = ref(false)
const activeSubTab = ref<'detail' | 'prompt' | 'summary'>('detail')

/** 默认 AI 提示词 */
const DEFAULT_PROMPT = `以下是本周的工作任务情况，请帮我生成一份专业的周工作总结报告。

要求：
1. 语言简洁专业，使用中文
2. 分"已完成工作"和"进行中工作"两个部分
3. 对每项工作的完成情况做简要概括
4. 最后给出本周工作总体评价和下周建议`

/** 用户自定义提示词（存 localStorage，为空则用默认） */
const customPrompt = ref(localStorage.getItem('ai_custom_prompt') || '')
/** 编辑中的提示词（缓冲区，取消时不影响已保存的值） */
const editingPrompt = ref('')
/** 是否处于编辑模式 */
const isEditingPrompt = ref(false)

/** 进入编辑模式 */
function editPrompt() {
  editingPrompt.value = customPrompt.value
  isEditingPrompt.value = true
}

/** 保存编辑 */
function savePrompt() {
  customPrompt.value = editingPrompt.value
  localStorage.setItem('ai_custom_prompt', customPrompt.value)
  isEditingPrompt.value = false
}

/** 取消编辑 */
function cancelEditPrompt() {
  isEditingPrompt.value = false
}

/** 恢复默认提示词 */
function resetPrompt() {
  customPrompt.value = ''
  editingPrompt.value = ''
  localStorage.removeItem('ai_custom_prompt')
}

// ===== textarea 自动撑高 =====
function resizeTextarea(el: HTMLTextAreaElement) {
  // 保存页面滚动位置，防止 height:1px 短暂塌缩导致页面跳动
  const scrollY = window.scrollY
  el.style.height = '1px'
  el.style.height = el.scrollHeight + 'px'
  window.scrollTo(0, scrollY)
}

function onPromptInput(e: Event) {
  resizeTextarea(e.target as HTMLTextAreaElement)
}

/** 编辑提示词弹框出现时自动撑高 */
watch(isEditingPrompt, (val) => {
  if (val) {
    nextTick(() => {
      const el = document.querySelector<HTMLTextAreaElement>('.prompt-textarea')
      if (el) resizeTextarea(el)
    })
  }
})

/** 进行中工作按周一～周日排序，持续跟进（null/8）排最后 */
const sortedActive = computed<WeeklyTodoItem[]>(() => {
  if (!store.weeklyData) return []
  return [...store.weeklyData.active].sort((a, b) => {
    // null 和 8 都当作持续跟进，排到最后
    const da = (!a.week_day || a.week_day === 8) ? 9 : a.week_day
    const db = (!b.week_day || b.week_day === 8) ? 9 : b.week_day
    return da - db
  })
})

function escHtml(str: string): string {
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
}

function buildReportText(): string {
  if (!store.weeklyData) return ''
  const d = store.weeklyData
  // 解析本周起止日期（精确到天）
  const weekStart = new Date(d.week_start)
  const weekEnd = new Date(d.week_end + 'T23:59:59')

  /** 判断进度日志是否在本周范围内（取 updated_at 或 created_at 中较新的） */
  function isLogInWeek(log: { created_at: string; updated_at: string | null }): boolean {
    const logTime = new Date(log.updated_at || log.created_at)
    return logTime >= weekStart && logTime <= weekEnd
  }

  /** 过滤出本周范围内的进度日志 */
  function filterWeekLogs(logs: { created_at: string; updated_at: string | null; content: string }[]) {
    return logs.filter(isLogInWeek)
  }

  let txt = `【本周时间范围】${d.week_start} 至 ${d.week_end}\n\n【已完成工作】\n`
  if (d.completed.length === 0) {
    txt += '（无）\n'
  } else {
    d.completed.forEach((t, i) => {
      const weekLogs = filterWeekLogs(t.progress_logs)
      txt += `${i + 1}. ${t.text}${t.week_day_label ? '（' + t.week_day_label + '）' : ''}`
      if (t.started_at) txt += `  开始：${t.started_at}`
      if (t.completed_at) txt += `  完成：${t.completed_at}`
      txt += '\n'
      weekLogs.forEach((log, li) => {
        const logDate = (log.updated_at || log.created_at).slice(0, 10)
        txt += `   ${logDate} 进度：${log.content}\n`
      })
    })
  }
  txt += '\n【进行中工作】\n'
  if (d.active.length === 0) {
    txt += '（无）\n'
  } else {
    sortedActive.value.forEach((t, i) => {
      const weekLogs = filterWeekLogs(t.progress_logs)
      // 只输出本周有进度记录，或本周完成的任务
      txt += `${i + 1}. ${t.text}${t.week_day_label ? '（' + t.week_day_label + '）' : ''}`
      if (t.started_at) txt += `  开始：${t.started_at}`
      txt += '\n'
      if (weekLogs.length > 0) {
        weekLogs.forEach((log) => {
          const logDate = (log.updated_at || log.created_at).slice(0, 10)
          txt += `   ${logDate} 进度：${log.content}\n`
        })
      } else {
        txt += '   （本周暂无进度更新）\n'
      }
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
    summaryText.value = await store.generateSummary(reportText, customPrompt.value || undefined)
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
  html += `<span class="weekly-task-meta">${t.week_day_label || '持续跟进'}</span>`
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
          :class="{ active: activeSubTab === 'prompt' }"
          type="button"
          @click="activeSubTab = 'prompt'"
        >AI 提示词</button>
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
              <span class="weekly-task-meta">{{ t.week_day_label || '持续跟进' }}</span>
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
            v-for="(t, i) in sortedActive"
            :key="t.id"
            class="weekly-task-item"
          >
            <div class="weekly-task-header">
              <span class="weekly-task-num">{{ i + 1 }}.</span>
              <span class="weekly-task-name">{{ t.text }}</span>
              <span class="weekly-task-meta">{{ t.week_day_label || '持续跟进' }}</span>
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

      <!-- AI 提示词 Tab -->
      <div v-show="activeSubTab === 'prompt'" class="prompt-area">
        <div class="prompt-hint">
          <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/></svg>
          <span>自定义 AI 提示词，留空则使用默认提示词。修改后需重新生成总结才会生效。</span>
        </div>

        <!-- 查看模式：显示已保存的提示词 -->
        <template v-if="!isEditingPrompt">
          <div class="prompt-current-section">
            <strong>当前提示词：</strong>
            <pre class="prompt-current-text">{{ customPrompt || DEFAULT_PROMPT }}</pre>
            <span v-if="!customPrompt" class="prompt-is-default-tag">默认</span>
          </div>
          <div class="prompt-actions">
            <button class="prompt-edit-btn" type="button" @click="editPrompt">
              <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>
              编辑
            </button>
            <button v-if="customPrompt" class="prompt-reset-btn" type="button" @click="resetPrompt">恢复默认</button>
          </div>
        </template>

        <!-- 编辑模式 -->
        <template v-else>
          <div class="prompt-default-hint">
            <strong>默认提示词（参考）：</strong>
            <pre class="prompt-default-text">{{ DEFAULT_PROMPT }}</pre>
          </div>
          <textarea
            v-model="editingPrompt"
            class="prompt-textarea"
            placeholder="输入自定义提示词，留空使用默认..."
            @input="onPromptInput"
          ></textarea>
          <div class="prompt-actions">
            <button class="prompt-save-btn" type="button" @click="savePrompt">
              <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M19 21H5a2 2 0 01-2-2V5a2 2 0 012-2h11l5 5v11a2 2 0 01-2 2z"/><polyline points="17 21 17 13 7 13 7 21"/><polyline points="7 3 7 8 15 8"/></svg>
              保存
            </button>
            <button class="prompt-cancel-btn" type="button" @click="cancelEditPrompt">取消</button>
          </div>
        </template>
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
