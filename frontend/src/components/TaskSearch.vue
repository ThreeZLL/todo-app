<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { useTodoStore } from '@/stores/todo'
import WpsOpenButton from '@/components/WpsOpenButton.vue'
import { searchExcerpt, searchTasks, type TaskSearchHit } from '@/utils/taskSearch'

const emit = defineEmits<{
  locate: [hit: TaskSearchHit]
  preview: [hit: TaskSearchHit]
  download: [hit: TaskSearchHit]
  openChange: [open: boolean]
}>()
const store = useTodoStore()
const isOpen = ref(false)
const searchInput = ref<HTMLInputElement | null>(null)
const searchTrigger = ref<HTMLButtonElement | null>(null)
const keyword = ref('')
const attachmentsOnly = ref(false)
const page = ref(1)
const pageSize = 10
const results = computed(() => searchTasks(store.tasks, keyword.value, attachmentsOnly.value))
const pages = computed(() => Math.max(1, Math.ceil(results.value.length / pageSize)))
const rows = computed(() => results.value.slice((page.value - 1) * pageSize, page.value * pageSize)
  .map(hit => ({ hit, excerpt: searchExcerpt(hit.text, keyword.value) })))
const statusLabels = { pending: '待办', active: '进行中', completed: '已完成' }
watch([keyword, attachmentsOnly], () => { page.value = 1 })
watch(pages, value => { page.value = Math.min(page.value, value) })

async function openSearch(): Promise<void> {
  isOpen.value = true
  emit('openChange', true)
  await nextTick()
  searchInput.value?.focus()
}

function closeSearch(restoreFocus = true): void {
  isOpen.value = false
  emit('openChange', false)
  if (restoreFocus) searchTrigger.value?.focus()
}

function locateResult(hit: TaskSearchHit): void {
  // On small screens the drawer covers the task; reveal it after navigation.
  if (window.matchMedia('(max-width: 1099px)').matches) closeSearch(false)
  emit('locate', hit)
}

function onKeydown(event: KeyboardEvent): void {
  if (event.key !== 'Escape' || !isOpen.value || event.defaultPrevented) return
  if (document.querySelector('.attachment-preview-overlay, .wps-backdrop')) return
  event.preventDefault()
  closeSearch()
}

onMounted(() => document.addEventListener('keydown', onKeydown))
onUnmounted(() => {
  document.removeEventListener('keydown', onKeydown)
  emit('openChange', false)
})
function canPreview(hit: TaskSearchHit): boolean {
  return ['pdf', 'png', 'jpg', 'jpeg', 'gif', 'webp', 'txt', 'doc', 'docx', 'xlsx', 'xls', 'csv']
    .includes(hit.attachment?.file_type.toLowerCase() ?? '')
}
</script>

<template>
  <button ref="searchTrigger" type="button" class="search-trigger" :class="{ active: isOpen }" aria-haspopup="dialog"
    :aria-expanded="isOpen" aria-controls="task-search-drawer" @click="openSearch">
    <svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="10.5" cy="10.5" r="7"/><path d="m16 16 5 5"/></svg>
    <span>全文搜索</span>
  </button>
  <Teleport to="body">
  <section v-if="isOpen" id="task-search-drawer" class="task-search" role="dialog"
    aria-labelledby="task-search-title">
    <header class="search-header">
      <div><span class="search-eyebrow">任务与资料</span><h2 id="task-search-title">全文搜索</h2></div>
      <button type="button" class="search-close" aria-label="关闭搜索" title="关闭搜索（Esc）" @click="closeSearch()">×</button>
    </header>
    <div class="search-toolbar">
    <div class="search-controls">
      <input ref="searchInput" v-model="keyword" class="ui-field" type="search" aria-label="全文搜索任务、日志和附件名称"
        placeholder="输入关键词查找…" />
      <label class="attachment-filter"><input v-model="attachmentsOnly" type="checkbox" />只看附件</label>
      <button v-if="keyword" type="button" class="search-action" @click="keyword = ''">清除搜索</button>
    </div>
    <p class="search-hint">跨状态搜索任务、日志和子日志；附件按文件名匹配。</p>
    </div>
    <div class="search-body">
    <template v-if="keyword.trim()">
      <p v-if="store.loading" role="status">正在加载任务…</p>
      <p v-else-if="store.error" role="alert">任务加载失败，搜索结果可能不完整：{{ store.error }}</p>
      <p v-else class="search-summary" role="status">搜索结果 <strong>{{ results.length }}</strong><span v-if="!results.length">换个关键词试试</span></p>
      <ol class="search-results">
        <li v-for="{ hit, excerpt } in rows" :key="hit.key">
          <button type="button" class="search-location" @click="locateResult(hit)">
            <span class="result-meta"><span class="status-badge" :class="hit.status">{{ statusLabels[hit.status] }}</span><span>{{ hit.kind === 'attachment' ? '附件' : hit.kind === 'log' ? '日志' : '任务' }}</span></span>
            <span class="result-title">{{ hit.taskTitle }}</span>
            <span class="search-path">{{ hit.path }}</span>
            <span class="search-excerpt">{{ excerpt.before }}<mark>{{ excerpt.match }}</mark>{{ excerpt.after }}</span>
            <span class="search-hint">定位到{{ hit.logId === null ? '任务' : '日志' }} →</span>
          </button>
          <div v-if="hit.attachment" class="search-actions">
            <WpsOpenButton v-if="hit.logId !== null" :todo-id="hit.taskId" :log-id="hit.logId" :attachment-id="hit.attachment.id" :file-name="hit.attachment.file_name" />
            <button v-if="canPreview(hit)" type="button" class="search-action" @click="emit('preview', hit)">预览</button>
            <button type="button" class="search-action" @click="emit('download', hit)">下载</button>
          </div>
        </li>
      </ol>
      <nav v-if="pages > 1" class="search-pages" aria-label="搜索结果分页">
        <button type="button" :disabled="page === 1" @click="page--">上一页</button>
        <span>{{ page }} / {{ pages }}</span>
        <button type="button" :disabled="page === pages" @click="page++">下一页</button>
      </nav>
    </template>
    <div v-else class="search-empty">
      <span class="empty-icon" aria-hidden="true"><svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><circle cx="10.5" cy="10.5" r="7"/><path d="m16 16 5 5"/></svg></span>
      <strong>从一个关键词开始</strong>
      <p>记得的日志内容、文件名，<br />都可以在这里查找。</p>
    </div>
    </div>
  </section>
  </Teleport>
</template>

<style scoped>
.search-trigger { display: inline-flex; align-items: center; justify-content: center; gap: 5px; flex-shrink: 0; align-self: center; padding: 5px 10px; border: 1px solid var(--gray-200); border-radius: 6px; background: #fff; color: var(--gray-600); font: inherit; font-size: 13px; cursor: pointer; white-space: nowrap; }
.search-trigger:hover, .search-trigger.active { background: #eff6ff; border-color: #bfdbfe; color: #1d4ed8; }
.task-search { position: fixed; inset: 0 0 0 auto; z-index: 900; width: 25vw; max-width: 100vw; height: 100dvh; box-sizing: border-box; display: flex; flex-direction: column; background: #f8fafc; color: var(--gray-800); border-left: 1px solid var(--gray-200); box-shadow: -8px 0 28px rgb(15 23 42 / 10%); }
.search-header { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 22px 20px 18px; background: #fff; }
.search-eyebrow { font-size: 11px; color: var(--gray-500); letter-spacing: 1px; }
.search-header h2 { margin: 5px 0 0; font-size: 20px; font-weight: 650; }
.search-close { width: 30px; height: 30px; flex-shrink: 0; border: 0; border-radius: 8px; background: var(--gray-100); color: var(--gray-500); font-size: 22px; cursor: pointer; }
.search-close:hover { background: var(--gray-200); color: var(--gray-800); }
.search-toolbar { padding: 0 20px 18px; background: #fff; border-bottom: 1px solid var(--gray-200); }
.search-controls { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; }
.search-controls > input { width: 100%; min-width: 0; box-sizing: border-box; padding: 12px; border: 1px solid var(--gray-200); border-radius: 9px; background: #f8fafc; font: inherit; font-size: 13px; }
.search-controls > input:focus { outline: 2px solid #bfdbfe; outline-offset: 1px; border-color: #60a5fa; background: #fff; }
.attachment-filter { display: flex; align-items: center; gap: 6px; font-size: 12px; color: var(--gray-600); cursor: pointer; }
.attachment-filter input { accent-color: #2563eb; }
.search-hint, .search-path { font-size: 12px; color: var(--gray-500); line-height: 1.6; }
.search-hint { margin: 12px 0 0; }
.search-body { flex: 1; min-height: 0; overflow-y: auto; overscroll-behavior: contain; padding: 16px; }
.search-summary { display: flex; align-items: center; gap: 8px; margin: 0 0 14px; color: var(--gray-500); font-size: 12px; flex-wrap: wrap; }
.search-summary strong { padding: 2px 7px; border-radius: 6px; background: #e2e8f0; color: #334155; }
.search-results { list-style: none; padding: 0; margin: 0; display: grid; gap: 10px; }
.search-results li { min-width: 0; border: 1px solid var(--gray-200); border-radius: 10px; background: #fff; overflow: hidden; }
.search-results li:hover { border-color: #bfdbfe; box-shadow: 0 2px 8px rgb(15 23 42 / 4%); }
.search-location { display: grid; gap: 8px; width: 100%; box-sizing: border-box; text-align: left; border: 0; background: transparent; color: inherit; cursor: pointer; padding: 14px; overflow-wrap: anywhere; }
.result-meta { display: flex; align-items: center; gap: 8px; font-size: 11px; color: var(--gray-500); }
.status-badge { padding: 3px 6px; border-radius: 5px; background: #f1f5f9; color: #475569; }
.status-badge.active { background: #eff6ff; color: #1d4ed8; }
.status-badge.completed { background: #f0fdf4; color: #166534; }
.result-title { font-size: 13px; font-weight: 600; line-height: 1.6; }
.search-excerpt { white-space: pre-wrap; font-size: 13px; line-height: 1.8; padding: 9px 10px; background: #f8fafc; border-radius: 6px; }
.search-location .search-hint { margin: 0; color: #2563eb; font-size: 11px; }
mark { background: #fef3c7; color: #92400e; border-radius: 2px; }
.search-actions { display: flex; gap: 8px; padding: 0 14px 12px; }
.search-action, .search-pages button { padding: 5px 9px; border: 1px solid var(--gray-200); border-radius: 6px; background: #fff; color: #475569; font-size: 12px; cursor: pointer; }
.search-action:hover, .search-pages button:not(:disabled):hover { background: #eff6ff; color: #1d4ed8; border-color: #bfdbfe; }
.search-pages { display: flex; flex-wrap: wrap; align-items: center; justify-content: center; gap: 10px; margin-top: 18px; font-size: 12px; color: var(--gray-500); }
.search-pages button:disabled { opacity: .45; cursor: default; }
.search-empty { display: grid; justify-items: center; gap: 14px; padding: 48px 8px; text-align: center; }
.empty-icon { display: grid; place-items: center; width: 60px; height: 60px; border-radius: 18px; background: #eff6ff; color: #3b82f6; }
.search-empty strong { font-size: 14px; font-weight: 500; color: var(--gray-700); }
.search-empty p { margin: 0; font-size: 12px; line-height: 1.9; color: var(--gray-500); }
.task-search button:focus-visible, .search-trigger:focus-visible { outline: 2px solid #60a5fa; outline-offset: 2px; }
@media (max-width: 1099px) { .task-search { width: 320px; } }
@media (max-width: 480px) { .task-search { width: 100%; } }
</style>
