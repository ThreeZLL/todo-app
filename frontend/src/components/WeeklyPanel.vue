<script setup lang="ts">
import { ref, computed, watch, nextTick } from 'vue'
import { useTodoStore } from '@/stores/todo'
import { saveAISummary, fetchAISummaries, getAISummaryDetail, deleteAISummary } from '@/api/todo'
import type { ProgressLog, WeeklyTodoItem, AIWeeklySummaryBrief, AIWeeklySummaryResponse } from '@/types/todo'

const store = useTodoStore()

/** 安全提取错误消息，避免 [object Object] */
function errMsg(e: unknown): string {
  if (e instanceof Error) return e.message
  if (typeof e === 'string') return e
  return JSON.stringify(e)
}

const summaryText = ref('')
const generating = ref(false)
const copied = ref(false)
const activeSubTab = ref<'detail' | 'input' | 'prompt' | 'summary' | 'history'>('detail')

// ===== AI 周报历史 =====
const historyLoading = ref(false)
const historyError = ref('')
const historyList = ref<AIWeeklySummaryBrief[]>([])
const historyPage = ref(1)
const historyTotalPages = ref(0)
const historyTotal = ref(0)
const historyPageSize = 20
const deleteConfirmId = ref<number | null>(null)
const historyLoaded = ref(false)

/** 详情弹窗 */
const detailVisible = ref(false)
const detailLoading = ref(false)
const detailData = ref<AIWeeklySummaryResponse | null>(null)
const detailCopied = ref(false)

/** 加载历史列表 */
async function loadHistory() {
  historyLoading.value = true
  historyError.value = ''
  try {
    const res = await fetchAISummaries(historyPage.value, historyPageSize)
    historyList.value = res.items
    historyTotal.value = res.total
    historyTotalPages.value = res.pages
    historyLoaded.value = true
  } catch (e) {
    historyError.value = errMsg(e)
  } finally {
    historyLoading.value = false
  }
}

/** 查看详情 */
async function viewDetail(id: number) {
  detailVisible.value = true
  detailLoading.value = true
  detailData.value = null
  try {
    detailData.value = await getAISummaryDetail(id)
  } catch (e) {
    alert('加载失败：' + errMsg(e))
    detailVisible.value = false
  } finally {
    detailLoading.value = false
  }
}

/** 删除 - 打开确认弹窗 */
function handleDeleteHistory(id: number) {
  deleteConfirmId.value = id
}

/** 确认删除 */
async function confirmDelete() {
  if (!deleteConfirmId.value) return
  const id = deleteConfirmId.value
  deleteConfirmId.value = null
  try {
    await deleteAISummary(id)
    await loadHistory()
  } catch (e) {
    alert('删除失败：' + errMsg(e))
  }
}

/** 取消删除 */
function cancelDelete() {
  deleteConfirmId.value = null
}

/** 复制详情内容 */
async function copyDetail() {
  if (!detailData.value) return
  await navigator.clipboard.writeText(detailData.value.summary)
  detailCopied.value = true
  setTimeout(() => { detailCopied.value = false }, 2000)
}

/** 翻页 */
function changeHistoryPage(page: number) {
  if (page < 1 || page > historyTotalPages.value) return
  historyPage.value = page
  loadHistory()
}

/** 格式化日期时间 */
function formatDateTime(dt: string): string {
  return dt.replace('T', ' ').slice(0, 19)
}

/** 切换到历史 Tab 时加载列表（已加载过则刷新） */
watch(activeSubTab, (val) => {
  if (val === 'history') {
    loadHistory()
  }
})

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

/** 进行中工作按排期分类顺序排序，持续跟进（null/8）排最后。 */
const sortedActive = computed<WeeklyTodoItem[]>(() => {
  if (!store.weeklyData) return []
  return [...store.weeklyData.active].sort((a, b) => {
    // null、8 为持续跟进，排在所有具体分类之后。
    const da = (!a.week_day || a.week_day === 8) ? 13 : a.week_day
    const db = (!b.week_day || b.week_day === 8) ? 13 : b.week_day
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
  const weekStart = new Date(`${d.week_start}T00:00:00`)
  const weekEnd = new Date(d.week_end + 'T23:59:59')

  /** 创建或完成时间在本周的主/子进度日志，均属于本周进度。 */
  function isLogInWeek(log: Pick<ProgressLog, 'created_at' | 'completed_at'>): boolean {
    return [log.created_at, log.completed_at]
      .filter((time): time is string => Boolean(time))
      .some((time) => {
        const logTime = new Date(time)
        return logTime >= weekStart && logTime <= weekEnd
      })
  }

  /** 仅保留本周已完成的主日志，以及本周已完成子日志所在的父级结构。 */
  function filterWeekLogs(logs: ProgressLog[]): ProgressLog[] {
    return logs.reduce<ProgressLog[]>((result, log) => {
      const children = log.children.filter((child) => child.is_completed && isLogInWeek(child))
      if ((log.is_completed && isLogInWeek(log)) || children.length > 0) {
        result.push({ ...log, children })
      }
      return result
    }, [])
  }

  function logEventDate(log: Pick<ProgressLog, 'created_at' | 'completed_at'>): string {
    return (log.completed_at || log.created_at).slice(0, 10)
  }

  function appendWeekLogs(logs: ProgressLog[]): string {
    let text = ''
    logs.forEach((log) => {
      if (log.is_completed && isLogInWeek(log)) {
        text += `   ${logEventDate(log)} 进度：${log.content}（完成）\n`
      }
      log.children.forEach((child) => {
        text += `   ${logEventDate(child)} 子进度：${child.content}（完成）\n`
      })
    })
    return text
  }

  function taskMetaText(t: WeeklyTodoItem): string {
    const parts: string[] = []
    if (t.week_day_label) parts.push(t.week_day_label)
    parts.push(`工作类型：${t.work_type_name || '未分类'}`)
    return parts.length > 0 ? `（${parts.join('，')}）` : ''
  }

  let txt = `【本周时间范围】${d.week_start} 至 ${d.week_end}\n\n【已完成工作】\n`
  if (d.completed.length === 0) {
    txt += '（无）\n'
  } else {
    d.completed.forEach((t, i) => {
      const weekLogs = filterWeekLogs(t.progress_logs)
      txt += `${i + 1}. ${t.text}${taskMetaText(t)}`
      if (t.started_at) txt += `  开始：${t.started_at}`
      if (t.completed_at) txt += `  完成：${t.completed_at}`
      txt += '\n'
      txt += appendWeekLogs(weekLogs)
    })
  }
  txt += '\n【进行中工作】\n'
  if (d.active.length === 0) {
    txt += '（无）\n'
  } else {
    sortedActive.value.forEach((t, i) => {
      const weekLogs = filterWeekLogs(t.progress_logs)
      // 只输出本周有进度记录，或本周完成的任务
      txt += `${i + 1}. ${t.text}${taskMetaText(t)}`
      if (t.started_at) txt += `  开始：${t.started_at}`
      txt += '\n'
      if (weekLogs.length > 0) {
        txt += appendWeekLogs(weekLogs)
      } else {
        txt += '   （本周暂无进度更新）\n'
      }
    })
  }
  return txt
}

/** 生成前先展示将发给 AI 的周报数据，避免用户在未核对内容时直接调用模型。 */
function previewAIInput() {
  activeSubTab.value = 'input'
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
    // 生成成功后自动保存（每次都新增一条记录）
    if (summaryText.value && store.weeklyData) {
      const d = store.weeklyData
      try {
        await saveAISummary({
          week_start: d.week_start,
          week_end: d.week_end,
          title: `AI周报总结（${d.week_start} 至 ${d.week_end}）`,
          summary: summaryText.value,
        })
        // 刷新历史列表（后台静默刷新）
        loadHistory()
      } catch {
        // 自动保存失败不阻断流程，用户仍可复制
      }
    }
  } catch (e) {
    activeSubTab.value = 'detail'
    alert('生成失败：' + errMsg(e))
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
  <div class="ui-page ui-rollout weekly-panel">
    <div v-if="store.loading && !generating" class="weekly-loading">加载中...</div>
    <div v-else-if="store.error" class="weekly-loading">加载失败：{{ store.error }}</div>
    <template v-else-if="store.weeklyData">
      <!-- 顶部：时间范围 + AI 输入预览入口 -->
      <div class="weekly-header ui-page-header">
        <span class="weekly-range">{{ store.weeklyData.week_start }} 至 {{ store.weeklyData.week_end }}</span>
        <button class="summary-btn ui-button ui-button-primary" type="button" :disabled="generating" @click="previewAIInput">
          {{ generating ? '生成中...' : '查看 AI 输入' }}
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
          :class="{ active: activeSubTab === 'input' }"
          type="button"
          @click="activeSubTab = 'input'"
        >AI 输入文本</button>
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
        <button
          class="weekly-sub-tab"
          :class="{ active: activeSubTab === 'history' }"
          type="button"
          @click="activeSubTab = 'history'"
        >AI周报历史</button>
      </div>

      <!-- AI 输入文本：仅预览，未调用模型 -->
      <div v-show="activeSubTab === 'input'" class="ai-input-area">
        <div class="ai-input-hint">
          以下内容将连同当前 AI 提示词发送给模型。请核对任务名称、主进度和子进度后再生成。
        </div>
        <pre class="ai-input-text">{{ buildReportText() }}</pre>
        <div class="summary-actions">
          <button class="summary-btn ui-button ui-button-primary" type="button" :disabled="generating" @click="generateSummary">
            {{ generating ? '生成中...' : '确认并生成 AI 总结' }}
          </button>
        </div>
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
            <button class="prompt-edit-btn ui-button" type="button" @click="editPrompt">
              <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>
              编辑
            </button>
            <button v-if="customPrompt" class="prompt-reset-btn ui-button" type="button" @click="resetPrompt">恢复默认</button>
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
            class="ui-field prompt-textarea"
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
          <div class="summary-actions">
            <button class="copy-btn" type="button" @click="copySummary">
              {{ copied ? '已复制！' : '复制总结' }}
            </button>
          </div>
        </template>
        <div v-else class="summary-empty">
          <svg xmlns="http://www.w3.org/2000/svg" width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2a10 10 0 1 0 10 10"/><path d="M12 6v6l4 2"/></svg>
          <p>请先在「AI 输入文本」中核对数据，再生成本周工作总结</p>
        </div>
      </div>

      <!-- AI周报历史 Tab -->
      <div v-show="activeSubTab === 'history'" class="history-area">
        <!-- 加载中 -->
        <div v-if="historyLoading" class="history-loading">
          <svg class="history-spinner" xmlns="http://www.w3.org/2000/svg" width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a9 9 0 1 1-6.219-8.56"/></svg>
          <span>加载中...</span>
        </div>

        <!-- 错误 -->
        <div v-else-if="historyError" class="history-error">
          <svg xmlns="http://www.w3.org/2000/svg" width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>
          <p>加载失败：{{ historyError }}</p>
        </div>

        <!-- 空列表 -->
        <div v-else-if="historyList.length === 0" class="history-empty">
          <div class="history-empty-icon">
            <svg xmlns="http://www.w3.org/2000/svg" width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/><polyline points="10 9 9 9 8 9"/></svg>
          </div>
          <p class="history-empty-title">暂无保存的 AI 周报总结</p>
          <p class="history-empty-hint">在「AI 总结」Tab 生成总结后将自动保存</p>
        </div>

        <!-- 列表 -->
        <template v-else>
          <div class="history-list">
            <div
              v-for="item in historyList"
              :key="item.id"
              class="history-card"
            >
              <div class="history-card-accent"></div>
              <div class="history-card-body">
                <div class="history-card-header">
                  <div class="history-card-icon">
                    <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2a10 10 0 1 0 10 10"/><path d="M12 6v6l4 2"/></svg>
                  </div>
                  <span class="history-card-title">{{ item.title }}</span>
                  <span class="history-card-date">{{ formatDateTime(item.created_at) }}</span>
                </div>
                <div class="history-card-actions">
                  <button type="button" class="history-btn view" @click="viewDetail(item.id)">
                    <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>
                    查看
                  </button>
                  <button type="button" class="history-btn delete" @click="handleDeleteHistory(item.id)">
                    <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>
                    删除
                  </button>
                </div>
              </div>
            </div>
          </div>

          <!-- 分页 -->
          <div v-if="historyTotalPages > 1" class="history-pagination">
            <button type="button" class="page-btn ui-button" :disabled="historyPage <= 1" @click="changeHistoryPage(historyPage - 1)">
              <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="15 18 9 12 15 6"/></svg>
              上一页
            </button>
            <span class="page-info">第 {{ historyPage }} / {{ historyTotalPages }} 页 · 共 {{ historyTotal }} 条</span>
            <button type="button" class="page-btn ui-button" :disabled="historyPage >= historyTotalPages" @click="changeHistoryPage(historyPage + 1)">
              下一页
              <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="9 18 15 12 9 6"/></svg>
            </button>
          </div>
        </template>
      </div>
    </template>

    <!-- 详情弹窗 -->
    <div v-if="detailVisible" class="history-modal-backdrop" @mousedown.self="detailVisible = false">
      <div class="history-detail-modal">
        <!-- 弹窗头部 -->
        <div class="history-detail-header">
          <div class="history-detail-header-left">
            <div class="history-detail-icon">
              <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2a10 10 0 1 0 10 10"/><path d="M12 6v6l4 2"/></svg>
            </div>
            <h3>{{ detailData?.title || '加载中...' }}</h3>
          </div>
          <button type="button" class="history-detail-close" @click="detailVisible = false">
            <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
          </button>
        </div>

        <!-- 加载中 -->
        <div v-if="detailLoading" class="history-detail-loading">
          <svg class="history-spinner" xmlns="http://www.w3.org/2000/svg" width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a9 9 0 1 1-6.219-8.56"/></svg>
          <span>加载中...</span>
        </div>

        <template v-else-if="detailData">
          <!-- 总结内容 -->
          <div class="history-detail-summary">{{ detailData.summary }}</div>

          <!-- 操作栏 -->
          <div class="history-detail-actions">
            <button type="button" class="history-detail-copy" @click="copyDetail">
              <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>
              {{ detailCopied ? '已复制！' : '复制内容' }}
            </button>
          </div>
        </template>
      </div>
    </div>

    <!-- 删除确认弹窗 -->
    <div v-if="deleteConfirmId" class="history-modal-backdrop" @mousedown.self="cancelDelete">
      <div class="delete-confirm-modal">
        <div class="delete-confirm-icon">
          <svg xmlns="http://www.w3.org/2000/svg" width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>
        </div>
        <p class="delete-confirm-text">确定要删除这条 AI 周报总结吗？</p>
        <p class="delete-confirm-hint">删除后不可恢复</p>
        <div class="delete-confirm-actions">
          <button type="button" class="delete-cancel-btn" @click="cancelDelete">取消</button>
          <button type="button" class="delete-confirm-btn" @click="confirmDelete">确认删除</button>
        </div>
      </div>
    </div>
  </div>
</template>
