<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import * as digitalProjectApi from '@/api/digitalProject'
import { showToast } from '@/composables/useToast'
import type { DigitalProjectStatisticsResponse, DigitalProjectStatisticsYear } from '@/types/digitalProject'

const currentYear = new Date().getFullYear()
const startYear = ref(2023)
const endYear = ref(currentYear)
const statistics = ref<DigitalProjectStatisticsResponse | null>(null)
const loading = ref(false)
const generating = ref(false)
const aiSummary = ref('')
const customPrompt = ref('')
const copied = ref(false)
const aiCopied = ref(false)

function errMsg(e: unknown): string {
  if (e instanceof Error) return e.message
  if (typeof e === 'string') return e
  return JSON.stringify(e)
}

function toNumber(value: string | number | null | undefined): number {
  if (value === null || value === undefined || value === '') return 0
  const parsed = Number(value)
  return Number.isFinite(parsed) ? parsed : 0
}

function formatAmount(value: string | number | null | undefined): string {
  return toNumber(value).toLocaleString(undefined, { maximumFractionDigits: 2 })
}

function formatRate(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === '') return '-'
  const parsed = Number(value)
  return Number.isFinite(parsed) ? `${parsed.toFixed(2).replace(/\.00$/, '')}%` : '-'
}

function validateYears(): boolean {
  if (!Number.isInteger(startYear.value) || !Number.isInteger(endYear.value)) {
    showToast('请输入有效年份')
    return false
  }
  if (startYear.value > endYear.value) {
    showToast('开始年份不能大于结束年份')
    return false
  }
  return true
}

async function loadStatistics(): Promise<void> {
  if (!validateYears()) return
  loading.value = true
  aiSummary.value = ''
  try {
    statistics.value = await digitalProjectApi.fetchDigitalProjectStatistics({
      start_year: startYear.value,
      end_year: endYear.value,
    })
  } catch (e) {
    showToast('加载项目统计失败：' + errMsg(e))
    statistics.value = null
  } finally {
    loading.value = false
  }
}

const total = computed(() => statistics.value?.total ?? null)
const yearRows = computed<DigitalProjectStatisticsYear[]>(() => statistics.value?.years ?? [])
const rangeLabel = computed(() => `${startYear.value}–${endYear.value}`)
const deterministicSummary = computed(() => {
  if (!total.value) return ''
  const rateText = total.value.saving_rate === null || total.value.saving_rate === undefined
    ? ''
    : `（节约率${formatRate(total.value.saving_rate)}）`
  const totalText = `${rangeLabel.value}年启动项目${total.value.started_count}个、完成项目${total.value.completed_count}个，规划投资${formatAmount(total.value.budget_amount)}万元，实际合同额${formatAmount(total.value.contract_amount)}万元，节约${formatAmount(total.value.saving_amount)}万元${rateText}。`
  const companyRows = statistics.value?.companies ?? []
  if (companyRows.length === 0) return totalText

  const companyText = companyRows.map((company) => (
    `${company.construction_unit_name}启动项目${company.started_count}个、完成项目${company.completed_count}个，规划投资${formatAmount(company.budget_amount)}万元，实际合同额${formatAmount(company.contract_amount)}万元，节约${formatAmount(company.saving_amount)}万元（节约率${formatRate(company.saving_rate)}）。`
  )).join('\n')
  return `${totalText}\n其中：\n${companyText}`
})
const hasAnyData = computed(() => {
  if (!total.value) return false
  return total.value.started_count > 0 || total.value.completed_count > 0 || toNumber(total.value.budget_amount) > 0 || toNumber(total.value.contract_amount) > 0
})

async function generateAiSummary(): Promise<void> {
  if (!statistics.value && !loading.value) await loadStatistics()
  if (!statistics.value) return
  generating.value = true
  aiSummary.value = ''
  try {
    const result = await digitalProjectApi.generateDigitalProjectStatisticsSummary({
      statistics: statistics.value,
      custom_prompt: customPrompt.value.trim() || null,
    })
    aiSummary.value = result.summary
  } catch (e) {
    showToast('AI 生成失败：' + errMsg(e))
  } finally {
    generating.value = false
  }
}

async function copyText(text: string, target: 'fixed' | 'ai'): Promise<void> {
  if (!text) return
  await navigator.clipboard.writeText(text)
  if (target === 'fixed') {
    copied.value = true
    setTimeout(() => { copied.value = false }, 1600)
  } else {
    aiCopied.value = true
    setTimeout(() => { aiCopied.value = false }, 1600)
  }
}

onMounted(() => {
  loadStatistics()
})
</script>

<template>
  <section class="ui-page ui-rollout project-statistics">
    <div class="statistics-toolbar ui-toolbar"><h2 class="ui-inline-title">项目统计分析</h2>
      <div class="year-controls">
        <label>
          <span>开始年份</span>
          <input class="ui-field" v-model.number="startYear" type="number" min="1900" max="2100" />
        </label>
        <label>
          <span>结束年份</span>
          <input class="ui-field" v-model.number="endYear" type="number" min="1900" max="2100" />
        </label>
        <button class="filter-btn ui-button" type="button" :disabled="loading" @click="loadStatistics">
          {{ loading ? '统计中...' : '统计' }}
        </button>
      </div>
      <button class="primary-btn ui-button ui-button-primary" type="button" :disabled="generating || loading" @click="generateAiSummary">
        {{ generating ? '生成中...' : 'AI 生成文案' }}
      </button>
    </div>

    <div v-if="loading" class="statistics-state">加载中...</div>
    <template v-else-if="statistics && total">
      <div class="metric-grid">
        <div class="metric-card">
          <span>启动项目</span>
          <strong>{{ total.started_count }}</strong>
          <em>个</em>
        </div>
        <div class="metric-card">
          <span>完成项目</span>
          <strong>{{ total.completed_count }}</strong>
          <em>个</em>
        </div>
        <div class="metric-card">
          <span>规划投资</span>
          <strong>{{ formatAmount(total.budget_amount) }}</strong>
          <em>万元</em>
        </div>
        <div class="metric-card">
          <span>实际合同额</span>
          <strong>{{ formatAmount(total.contract_amount) }}</strong>
          <em>万元</em>
        </div>
        <div class="metric-card">
          <span>节约金额</span>
          <strong>{{ formatAmount(total.saving_amount) }}</strong>
          <em>万元</em>
        </div>
        <div class="metric-card">
          <span>节约率</span>
          <strong>{{ formatRate(total.saving_rate) }}</strong>
        </div>
      </div>

      <div v-if="!hasAnyData" class="statistics-state">当前年份区间暂无可统计项目数据</div>

      <div class="statistics-table-wrap ui-table-scroll">
        <table class="statistics-table ui-data-table">
          <thead>
            <tr>
              <th>年份</th>
              <th>启动项目</th>
              <th>完成项目</th>
              <th>规划投资（万元）</th>
              <th>合同金额（万元）</th>
              <th>节约金额（万元）</th>
              <th>节约率</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in yearRows" :key="row.year">
              <td>{{ row.year }}</td>
              <td>{{ row.started_count }}</td>
              <td>{{ row.completed_count }}</td>
              <td class="number-cell">{{ formatAmount(row.budget_amount) }}</td>
              <td class="number-cell">{{ formatAmount(row.contract_amount) }}</td>
              <td class="number-cell">{{ formatAmount(row.saving_amount) }}</td>
              <td>{{ formatRate(row.saving_rate) }}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="summary-layout">
        <section class="summary-panel">
          <div class="summary-head">
            <h3>统计文案</h3>
            <button class="text-btn" type="button" @click="copyText(deterministicSummary, 'fixed')">
              {{ copied ? '已复制' : '复制' }}
            </button>
          </div>
          <p class="summary-text">{{ deterministicSummary }}</p>
        </section>

        <section class="summary-panel ai-panel">
          <div class="summary-head">
            <h3>AI 汇报文案</h3>
            <button class="text-btn" type="button" :disabled="!aiSummary" @click="copyText(aiSummary, 'ai')">
              {{ aiCopied ? '已复制' : '复制' }}
            </button>
          </div>
          <textarea v-model="customPrompt" class="ui-field prompt-input" rows="4" maxlength="2000" placeholder="可选：输入自定义 AI 提示词，留空使用默认政企汇报风格" />
          <div v-if="generating" class="ai-state">AI 正在生成项目统计汇报文案...</div>
          <p v-else-if="aiSummary" class="summary-text ai-summary">{{ aiSummary }}</p>
          <p v-else class="summary-empty">点击“AI 生成文案”后，将基于上方统计结果生成汇报表述。</p>
        </section>
      </div>
    </template>
    <div v-else class="statistics-state">暂无统计数据</div>
  </section>
</template>

<style scoped>
.project-statistics { display: flex; flex-direction: column; gap: 14px; }
.statistics-toolbar { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 10px; border: 1px solid var(--gray-100); border-radius: var(--radius-md); background: #f8fafc; }
.year-controls { display: flex; flex-wrap: wrap; align-items: end; gap: 10px; }
.year-controls label { display: flex; flex-direction: column; gap: 5px; color: var(--gray-600); font-size: 12px; font-weight: 650; }
.year-controls input { width: 120px; height: 32px; border: 1px solid var(--gray-200); border-radius: var(--radius-md); padding: 0 10px; color: var(--gray-700); font: inherit; font-size: 13px; outline: none; }
.year-controls input:focus, .prompt-input:focus { border-color: var(--primary-400); box-shadow: 0 0 0 3px rgba(47, 125, 246, .12); }
.filter-btn, .primary-btn, .text-btn { height: 32px; border: 1px solid var(--gray-200); border-radius: var(--radius-sm); padding: 0 12px; background: #fff; color: var(--gray-700); cursor: pointer; font: inherit; font-size: 13px; transition: var(--transition-fast); }
.filter-btn:hover:not(:disabled), .text-btn:hover:not(:disabled) { border-color: var(--primary-200); background: var(--primary-50); color: var(--primary-600); }
.primary-btn { border-color: var(--primary-600); background: var(--primary-600); color: #fff; font-weight: 650; }
.primary-btn:hover:not(:disabled) { background: var(--primary-700); }
.filter-btn:disabled, .primary-btn:disabled, .text-btn:disabled { opacity: .55; cursor: not-allowed; }
.statistics-state { padding: 28px; text-align: center; color: var(--gray-500); background: var(--gray-50); border: 1px dashed var(--gray-200); border-radius: var(--radius-md); }
.metric-grid { display: grid; grid-template-columns: repeat(6, minmax(120px, 1fr)); gap: 10px; }
.metric-card { min-height: 92px; display: flex; flex-direction: column; justify-content: center; gap: 5px; padding: 14px; border: 1px solid var(--gray-100); border-radius: var(--radius-md); background: #fff; }
.metric-card span { color: var(--gray-500); font-size: 13px; }
.metric-card strong { color: var(--gray-800); font-size: 24px; line-height: 1.1; font-weight: 750; font-variant-numeric: tabular-nums; }
.metric-card em { color: var(--gray-400); font-size: 12px; font-style: normal; }
.statistics-table-wrap { overflow: auto; border: 1px solid var(--gray-200); border-radius: var(--radius-md); background: #fff; }
.statistics-table { width: 100%; min-width: 880px; border-collapse: separate; border-spacing: 0; font-size: 13px; }
.statistics-table th, .statistics-table td { padding: 10px 12px; border-bottom: 1px solid var(--gray-100); text-align: left; color: var(--gray-700); }
.statistics-table th { background: #f3f6fb; color: var(--gray-600); font-weight: 650; white-space: nowrap; }
.statistics-table tbody tr:last-child td { border-bottom: none; }
.number-cell { text-align: right; font-variant-numeric: tabular-nums; }
.summary-layout { display: grid; grid-template-columns: minmax(0, .95fr) minmax(0, 1.2fr); gap: 12px; }
.summary-panel { display: flex; flex-direction: column; gap: 10px; min-width: 0; padding: 14px; border: 1px solid var(--gray-100); border-radius: var(--radius-md); background: #fff; }
.summary-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.summary-head h3 { margin: 0; color: var(--gray-800); font-size: 15px; font-weight: 700; }
.summary-text { margin: 0; white-space: pre-wrap; color: var(--gray-700); font-size: 14px; line-height: 1.7; }
.prompt-input { width: 100%; border: 1px solid var(--gray-200); border-radius: var(--radius-sm); padding: 9px 10px; color: var(--gray-700); font: inherit; font-size: 13px; line-height: 1.5; resize: vertical; box-sizing: border-box; outline: none; }
.ai-state, .summary-empty { margin: 0; padding: 14px; color: var(--gray-500); background: var(--gray-50); border-radius: var(--radius-sm); font-size: 13px; line-height: 1.6; }
.ai-summary { padding: 12px; background: var(--gray-50); border-radius: var(--radius-sm); }
@media (max-width: 1180px) {
  .metric-grid { grid-template-columns: repeat(3, minmax(120px, 1fr)); }
  .summary-layout { grid-template-columns: 1fr; }
}
@media (max-width: 720px) {
  .statistics-toolbar { align-items: stretch; flex-direction: column; }
  .year-controls { display: grid; grid-template-columns: 1fr; }
  .year-controls input, .filter-btn, .primary-btn { width: 100%; }
  .metric-grid { grid-template-columns: 1fr; }
}
</style>