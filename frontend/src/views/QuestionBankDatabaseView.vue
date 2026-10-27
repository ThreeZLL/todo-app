<script setup lang="ts">
import { ref, watch, onBeforeUnmount } from 'vue'
import '@/assets/question-workspace.css'
import { getActivePinia } from 'pinia'
import { useAuthStore } from '@/stores/auth'
import { useWrongQuestionsStore } from '@/stores/wrongQuestions'
import { useQuestionEditsStore } from '@/stores/questionEdits'
import QuestionBankLibraryView from '@/views/QuestionBankLibraryView.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import { connectQuestionDatabase, databaseError, databaseStatus, disconnectQuestionDatabase, hasPendingQuestionWrites, notifyQuestionCacheChange, reloadQuestionDatabase } from '@/stores/questionDatabase'

const auth = useAuthStore()
const mounted = ref(false)
const confirmReload = ref(false)
async function reload(): Promise<void> {
  confirmReload.value = false
  if (!auth.user) return
  mounted.value = false
  await reloadQuestionDatabase(auth.user.id)
  if (databaseStatus.value === 'ready') await connect()
}
async function connect(): Promise<void> {
  mounted.value = false
  // Recreate account stores after the database snapshot has replaced their cache.
  const wrong = useWrongQuestionsStore(), edits = useQuestionEditsStore()
  wrong.$dispose(); edits.$dispose()
  const pinia = getActivePinia()
  if (pinia) { delete pinia.state.value[wrong.$id]; delete pinia.state.value[edits.$id] }
  if (!auth.user) return
  await connectQuestionDatabase(auth.user.id)
  mounted.value = databaseStatus.value === 'ready'
}
watch(() => auth.user?.id, () => { void connect() }, { immediate: true })
function beforeUnload(event: BeforeUnloadEvent): void {
  if (hasPendingQuestionWrites()) { event.preventDefault(); event.returnValue = '' }
}
function storage(event: StorageEvent): void { notifyQuestionCacheChange(event.key) }
window.addEventListener('beforeunload', beforeUnload)
window.addEventListener('storage', storage)
onBeforeUnmount(() => { disconnectQuestionDatabase(); window.removeEventListener('beforeunload', beforeUnload); window.removeEventListener('storage', storage) })
</script>
<template>
  <section class="question-workspace ui-page">
    <div class="database-status" role="status" aria-live="polite">
      <span v-if="databaseStatus === 'loading'">正在连接数据库并核对学习记录…</span>
      <span v-else-if="databaseStatus === 'saving'">正在保存到数据库…</span>
      <template v-else-if="databaseStatus === 'error'"><span role="alert">{{ databaseError }}</span><button type="button" class="ui-button" @click="connect">重试连接</button><button type="button" class="ui-button" @click="confirmReload = true">加载数据库版本</button></template>
      <span v-else>已连接数据库</span>
    </div>
    <div v-if="mounted" :inert="databaseStatus !== 'ready'" :aria-busy="databaseStatus === 'saving'"><QuestionBankLibraryView /></div>
    <ConfirmDialog :visible="confirmReload" title="加载数据库版本" message="将先备份本地记录及未同步内容，再加载数据库中的版本。未同步内容不会覆盖数据库，仍保留在本浏览器备份中。确定继续吗？" confirm-text="备份并加载" @cancel="confirmReload = false" @confirm="reload" />
  </section>
</template>
<style scoped>
.database-status { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; padding: 8px 0; font-size: 13px; }
</style>
