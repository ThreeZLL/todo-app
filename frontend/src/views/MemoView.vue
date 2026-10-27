<script setup lang="ts">
import WorkspaceToolbar from '@/components/ui/WorkspaceToolbar.vue'
import WorkspaceState from '@/components/ui/WorkspaceState.vue'
import { computed, onMounted, ref } from 'vue'
import { useMemoStore } from '@/stores/memo'
import { showToast } from '@/composables/useToast'
import type { Memo } from '@/types/memo'

const memoStore = useMemoStore()
const draft = ref('')
const keyword = ref('')
const saving = ref(false)
const editingId = ref<number | null>(null)
const editingContent = ref('')
const editSaving = ref(false)

const visibleItems = computed(() => {
  const query = keyword.value.trim().toLowerCase()
  if (!query) return memoStore.items
  return memoStore.items.filter((item) => item.content.toLowerCase().includes(query))
})

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : '请稍后重试'
}

async function addMemo(): Promise<void> {
  const content = draft.value.trim()
  if (!content || saving.value) return
  saving.value = true
  try {
    await memoStore.create({ content })
    draft.value = ''
  } catch (error) {
    showToast(`保存备忘录失败：${errorMessage(error)}`)
  } finally {
    saving.value = false
  }
}

function beginEdit(item: Memo): void {
  editingId.value = item.id
  editingContent.value = item.content
}

function cancelEdit(): void {
  editingId.value = null
  editingContent.value = ''
}

async function saveEdit(): Promise<void> {
  const content = editingContent.value.trim()
  if (editingId.value === null || !content || editSaving.value) return
  editSaving.value = true
  try {
    await memoStore.update(editingId.value, { content })
    cancelEdit()
  } catch (error) {
    showToast(`修改备忘录失败：${errorMessage(error)}`)
  } finally {
    editSaving.value = false
  }
}

async function togglePin(item: Memo): Promise<void> {
  try { await memoStore.update(item.id, { is_pinned: !item.is_pinned }) }
  catch (error) { showToast(`更新备忘录失败：${errorMessage(error)}`) }
}

async function toggleComplete(item: Memo): Promise<void> {
  try {
    await memoStore.update(item.id, { is_completed: !item.is_completed })
    showToast(item.is_completed ? '备忘录已恢复为未完成' : '备忘录已完成')
  } catch (error) {
    showToast(`更新备忘录失败：${errorMessage(error)}`)
  }
}

async function remove(item: Memo): Promise<void> {
  if (!confirm(`删除备忘录“${item.content.slice(0, 24)}”吗？`)) return
  try { await memoStore.remove(item.id) }
  catch (error) { showToast(`删除备忘录失败：${errorMessage(error)}`) }
}

function formatTime(value: string): string {
  return new Intl.DateTimeFormat('zh-CN', { month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit' }).format(new Date(value))
}

onMounted(() => { void memoStore.load() })
</script>

<template>
  <section class="memo-view ui-page">
    <WorkspaceToolbar title="备忘录">
      <template #context><span class="ui-meta">{{ visibleItems.length }} 条记录</span></template>
      <label class="memo-search"><span class="sr-only">搜索备忘录</span><input v-model="keyword" class="ui-control" type="search" placeholder="搜索备忘录…" /></label>
    </WorkspaceToolbar>

    <form class="quick-capture" @submit.prevent="addMemo">
      <label class="sr-only" for="memo-content">新备忘录</label>
      <textarea class="ui-control" id="memo-content" v-model="draft" maxlength="1000" placeholder="记录刚想到的事…（Ctrl / ⌘ + Enter 保存）" @keydown.ctrl.enter.prevent="addMemo" @keydown.meta.enter.prevent="addMemo" />
      <div class="capture-actions"><span>{{ draft.length }}/1000</span><button class="ui-button ui-button-primary" type="submit" :disabled="saving || !draft.trim()">{{ saving ? '保存中…' : '保存备忘录' }}</button></div>
    </form>

    <WorkspaceState v-if="memoStore.error" kind="error" :message="memoStore.error" retry @retry="memoStore.load()" />
    <WorkspaceState v-else-if="memoStore.loading" kind="loading" message="加载备忘录中…" />
    <WorkspaceState v-else-if="!visibleItems.length" :message="keyword ? '没有匹配的备忘录，请尝试其他关键词。' : '还没有备忘录，先记下一件小事吧。'" />

    <div v-else class="memo-grid">
      <article v-for="item in visibleItems" :key="item.id" class="memo-card" :class="{ pinned: item.is_pinned, completed: item.is_completed }" tabindex="0" @click="beginEdit(item)" @keydown.enter.self="beginEdit(item)" @keydown.space.self.prevent="beginEdit(item)">
        <div class="memo-card-head"><span v-if="item.is_pinned" class="ui-badge">已置顶</span><span v-if="item.is_completed" class="ui-badge ui-badge-success">已完成</span><time :datetime="item.updated_at">{{ formatTime(item.updated_at) }}</time><div class="memo-actions"><button type="button" :aria-label="item.is_completed ? '恢复未完成' : '完成备忘录'" @click.stop="toggleComplete(item)">{{ item.is_completed ? '恢复未完成' : '完成' }}</button><button type="button" :aria-label="item.is_pinned ? '取消置顶' : '置顶备忘录'" @click.stop="togglePin(item)">{{ item.is_pinned ? '取消置顶' : '置顶' }}</button><button type="button" @click.stop="beginEdit(item)">编辑</button><button type="button" class="dangerous" @click.stop="remove(item)">删除</button></div></div>
        <p>{{ item.content }}</p>
      </article>
    </div>
    <div v-if="editingId !== null" class="memo-modal-backdrop" @mousedown.self="cancelEdit">
      <form class="memo-editor ui-modal" @submit.prevent="saveEdit">
        <header><div><h3>编辑备忘录</h3><p>支持多行内容，按 Ctrl / ⌘ + Enter 可快速保存。</p></div><button type="button" class="close-button" aria-label="关闭编辑" @click="cancelEdit">×</button></header>
        <label class="sr-only" for="memo-editor-content">备忘录内容</label>
        <textarea class="ui-control" id="memo-editor-content" v-model="editingContent" maxlength="1000" autofocus @keydown.ctrl.enter.prevent="saveEdit" @keydown.meta.enter.prevent="saveEdit" />
        <footer><span>{{ editingContent.length }}/1000</span><div><button type="button" class="ui-button" @click="cancelEdit">取消</button><button class="ui-button ui-button-primary" type="submit" :disabled="editSaving || !editingContent.trim()">{{ editSaving ? '保存中…' : '保存修改' }}</button></div></footer>
      </form>
    </div>
  </section>
</template>

<style scoped>
.memo-view { width: 100%; }
.memo-search { width: 240px; max-width: 100%; }
.quick-capture { padding: var(--ui-space-3); margin-bottom: var(--ui-space-4); border: 1px solid var(--primary-100); border-radius: var(--ui-panel-radius); background: var(--primary-50); }
.quick-capture textarea { display: block; min-height: 72px; resize: vertical; }
.capture-actions { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-top: 8px; color: var(--gray-500); font-size: var(--ui-caption-size); }
.memo-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 300px), 1fr)); gap: var(--ui-space-3); }
.memo-card { display: flex; flex-direction: column; min-width: 0; min-height: 180px; padding: var(--ui-space-4); border: 1px solid var(--gray-200); border-radius: var(--ui-panel-radius); background: #fff; cursor: pointer; transition: border-color 150ms, box-shadow 150ms; }
.memo-card:hover { border-color: var(--primary-300); box-shadow: var(--shadow-sm); }
.memo-card.pinned { border-top: 2px solid var(--primary-400); }
.memo-card.completed { background: var(--gray-50); }
.memo-card-head { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; }
.memo-card time { color: var(--gray-500); font-size: var(--ui-caption-size); font-variant-numeric: tabular-nums; }
.memo-actions { display: flex; flex-wrap: wrap; gap: 4px; width: 100%; padding-top: 8px; border-top: 1px solid var(--gray-100); }
.memo-actions button { min-height: 28px; padding: 3px 6px; border: none; border-radius: 4px; background: transparent; color: var(--gray-600); font: inherit; font-size: 12px; cursor: pointer; }
.memo-actions button:hover { color: var(--primary-700); background: var(--primary-50); }
.memo-actions .dangerous { margin-left: auto; }
.memo-actions .dangerous:hover { color: var(--danger-600); background: var(--danger-50); }
.memo-card > p { flex: 1; max-height: 220px; margin: 12px 0 0; overflow: auto; color: var(--gray-700); line-height: 1.7; white-space: pre-wrap; overflow-wrap: anywhere; }
.memo-card.completed > p { text-decoration: line-through; }
.memo-modal-backdrop { position: fixed; inset: 0; z-index: 1000; display: flex; align-items: center; justify-content: center; padding: 16px; background: rgba(15, 23, 42, .45); }
.memo-editor { display: flex; flex-direction: column; width: min(720px, 100%); height: min(580px, calc(100dvh - 32px)); background: #fff; }
.memo-editor header { display: flex; justify-content: space-between; gap: 16px; margin-bottom: 16px; }
.memo-editor h3 { margin: 0; color: var(--gray-800); font-size: var(--ui-title-size); }
.memo-editor header p { margin: 4px 0 0; color: var(--gray-500); font-size: 12px; }
.close-button { flex-shrink: 0; width: 32px; height: 32px; border: none; border-radius: 6px; background: transparent; color: var(--gray-500); cursor: pointer; font-size: 24px; }
.close-button:hover { background: var(--gray-100); }
.memo-editor textarea { flex: 1; min-height: 100px; resize: none; }
.memo-editor footer { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 8px; margin-top: 12px; color: var(--gray-500); font-size: 12px; }
.memo-editor footer div { display: flex; gap: 8px; }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0, 0, 0, 0); white-space: nowrap; }
@media (max-width: 640px) { .memo-search { width: 100%; } }
</style>
