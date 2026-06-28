<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { fetchAISummaries, getAISummaryDetail, deleteAISummary } from '@/api/todo'
import type { AIWeeklySummaryBrief, AIWeeklySummaryResponse } from '@/types/todo'

const loading = ref(false)
const error = ref('')
const summaries = ref<AIWeeklySummaryBrief[]>([])
const currentPage = ref(1)
const totalPages = ref(0)
const total = ref(0)
const pageSize = 20

/** 安全提取错误消息，避免 [object Object] */
function errMsg(e: unknown): string {
  if (e instanceof Error) return e.message
  if (typeof e === 'string') return e
  return JSON.stringify(e)
}

/** 详情弹窗状态 */
const detailVisible = ref(false)
const detailLoading = ref(false)
const detailData = ref<AIWeeklySummaryResponse | null>(null)
const copied = ref(false)

/** 加载列表 */
async function loadList() {
  loading.value = true
  error.value = ''
  try {
    const res = await fetchAISummaries(currentPage.value, pageSize)
    summaries.value = res.items
    total.value = res.total
    totalPages.value = res.pages
  } catch (e) {
    error.value = errMsg(e)
  } finally {
    loading.value = false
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

/** 删除 */
async function handleDelete(id: number) {
  if (!confirm('确定要删除这条 AI 周报总结吗？')) return
  try {
    await deleteAISummary(id)
    await loadList()
  } catch (e) {
    alert('删除失败：' + errMsg(e))
  }
}

/** 复制内容 */
async function copyContent() {
  if (!detailData.value) return
  await navigator.clipboard.writeText(detailData.value.summary)
  copied.value = true
  setTimeout(() => { copied.value = false }, 2000)
}

/** 翻页 */
function changePage(page: number) {
  if (page < 1 || page > totalPages.value) return
  currentPage.value = page
  loadList()
}

/** 格式化日期时间 */
function formatDateTime(dt: string): string {
  return dt.replace('T', ' ').slice(0, 19)
}

onMounted(() => {
  loadList()
})
</script>

<template>
  <div class="ai-weekly-view">
    <div class="ai-weekly-header">
      <h2 class="ai-weekly-title">AI 周报总结</h2>
      <button class="refresh-btn" @click="loadList">刷新</button>
    </div>

    <!-- 加载中 -->
    <div v-if="loading" class="ai-weekly-loading">加载中...</div>

    <!-- 错误 -->
    <div v-else-if="error" class="ai-weekly-error">加载失败：{{ error }}</div>

    <!-- 空列表 -->
    <div v-else-if="summaries.length === 0" class="ai-weekly-empty">
      <svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/><polyline points="10 9 9 9 8 9"/></svg>
      <p>暂无保存的 AI 周报总结</p>
      <p class="empty-hint">在周报页面生成 AI 总结后，点击「保存总结」即可保存到此处</p>
    </div>

    <!-- 列表 -->
    <template v-else>
      <div class="ai-weekly-list">
        <div
          v-for="item in summaries"
          :key="item.id"
          class="ai-weekly-card"
          @click="viewDetail(item.id)"
        >
          <div class="card-header">
            <span class="card-title">{{ item.title }}</span>
            <span class="card-date">{{ formatDateTime(item.created_at) }}</span>
          </div>
          <div class="card-range">
            <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg>
            {{ item.week_start }} 至 {{ item.week_end }}
          </div>
          <div class="card-actions">
            <button class="card-btn view" @click.stop="viewDetail(item.id)">查看</button>
            <button class="card-btn delete" @click.stop="handleDelete(item.id)">删除</button>
          </div>
        </div>
      </div>

      <!-- 分页 -->
      <div v-if="totalPages > 1" class="ai-weekly-pagination">
        <button
          class="page-btn"
          :disabled="currentPage <= 1"
          @click="changePage(currentPage - 1)"
        >上一页</button>
        <span class="page-info">{{ currentPage }} / {{ totalPages }}（共 {{ total }} 条）</span>
        <button
          class="page-btn"
          :disabled="currentPage >= totalPages"
          @click="changePage(currentPage + 1)"
        >下一页</button>
      </div>
    </template>

    <!-- 详情弹窗 -->
    <div v-if="detailVisible" class="modal-backdrop" @mousedown.self="detailVisible = false">
      <div class="modal-content detail-modal">
        <div class="detail-header">
          <h3>{{ detailData?.title || '加载中...' }}</h3>
          <button class="detail-close" @click="detailVisible = false">✕</button>
        </div>

        <div v-if="detailLoading" class="detail-loading">加载中...</div>
        <template v-else-if="detailData">
          <div class="detail-meta">
            <span>{{ detailData.week_start }} 至 {{ detailData.week_end }}</span>
            <span>{{ formatDateTime(detailData.created_at) }}</span>
          </div>
          <div class="detail-summary">{{ detailData.summary }}</div>
          <div class="detail-actions">
            <button class="copy-btn" @click="copyContent">
              {{ copied ? '已复制！' : '复制内容' }}
            </button>
          </div>
        </template>
      </div>
    </div>
  </div>
</template>

<style scoped>
.ai-weekly-view {
  padding: 0;
}

.ai-weekly-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 20px;
}

.ai-weekly-title {
  font-size: 18px;
  font-weight: 600;
  color: var(--gray-800);
  margin: 0;
}

.refresh-btn {
  padding: 6px 16px;
  font-size: 13px;
  font-family: inherit;
  font-weight: 500;
  color: var(--primary-600);
  background: white;
  border: 1px solid var(--primary-300);
  border-radius: var(--radius-sm);
  cursor: pointer;
  transition: var(--transition-fast);
}

.refresh-btn:hover {
  background: var(--primary-50);
}

.ai-weekly-loading,
.ai-weekly-error {
  text-align: center;
  padding: 40px;
  color: var(--gray-500);
  font-size: 14px;
}

.ai-weekly-error {
  color: var(--red-500);
}

.ai-weekly-empty {
  text-align: center;
  padding: 60px 20px;
  color: var(--gray-400);
}

.ai-weekly-empty p {
  margin: 12px 0 4px;
  font-size: 14px;
}

.ai-weekly-empty .empty-hint {
  font-size: 12px;
  color: var(--gray-400);
}

.ai-weekly-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.ai-weekly-card {
  background: white;
  border: 1px solid var(--gray-200);
  border-radius: var(--radius-md);
  padding: 16px 20px;
  cursor: pointer;
  transition: var(--transition-fast);
}

.ai-weekly-card:hover {
  border-color: var(--primary-300);
  box-shadow: var(--shadow-sm);
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.card-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--gray-800);
}

.card-date {
  font-size: 12px;
  color: var(--gray-400);
}

.card-range {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  color: var(--gray-500);
  margin-bottom: 12px;
}

.card-actions {
  display: flex;
  gap: 8px;
}

.card-btn {
  padding: 4px 12px;
  font-size: 12px;
  font-family: inherit;
  font-weight: 500;
  border-radius: var(--radius-sm);
  cursor: pointer;
  transition: var(--transition-fast);
  border: 1px solid transparent;
}

.card-btn.view {
  color: var(--primary-600);
  background: white;
  border-color: var(--primary-300);
}

.card-btn.view:hover {
  background: var(--primary-50);
}

.card-btn.delete {
  color: var(--red-500);
  background: white;
  border-color: var(--red-300);
}

.card-btn.delete:hover {
  background: var(--red-50);
}

/* 分页 */
.ai-weekly-pagination {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 16px;
  margin-top: 24px;
}

.page-btn {
  padding: 6px 16px;
  font-size: 13px;
  font-family: inherit;
  font-weight: 500;
  color: var(--primary-600);
  background: white;
  border: 1px solid var(--primary-300);
  border-radius: var(--radius-sm);
  cursor: pointer;
  transition: var(--transition-fast);
}

.page-btn:hover:not(:disabled) {
  background: var(--primary-50);
}

.page-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.page-info {
  font-size: 13px;
  color: var(--gray-500);
}

/* 详情弹窗 */
.modal-backdrop {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.4);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
}

.detail-modal {
  width: 700px;
  max-width: 90vw;
  max-height: 80vh;
  display: flex;
  flex-direction: column;
}

.detail-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-bottom: 16px;
  border-bottom: 1px solid var(--gray-200);
  margin-bottom: 16px;
}

.detail-header h3 {
  font-size: 16px;
  font-weight: 600;
  color: var(--gray-800);
  margin: 0;
}

.detail-close {
  background: none;
  border: none;
  font-size: 18px;
  color: var(--gray-400);
  cursor: pointer;
  padding: 4px;
  line-height: 1;
}

.detail-close:hover {
  color: var(--gray-600);
}

.detail-loading {
  text-align: center;
  padding: 40px;
  color: var(--gray-400);
}

.detail-meta {
  display: flex;
  gap: 16px;
  font-size: 13px;
  color: var(--gray-500);
  margin-bottom: 16px;
}

.detail-summary {
  white-space: pre-wrap;
  font-size: 14px;
  line-height: 1.8;
  color: var(--gray-700);
  flex: 1;
  overflow-y: auto;
  padding: 16px;
  background: var(--gray-50);
  border-radius: var(--radius-md);
}

.detail-actions {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
  padding-top: 16px;
  border-top: 1px solid var(--gray-200);
}

.detail-actions .copy-btn {
  padding: 6px 18px;
  font-size: 13px;
  font-family: inherit;
  font-weight: 500;
  color: var(--primary-600);
  background: white;
  border: 1px solid var(--primary-300);
  border-radius: var(--radius-sm);
  cursor: pointer;
  transition: var(--transition-fast);
}

.detail-actions .copy-btn:hover {
  background: var(--primary-50);
}
</style>
