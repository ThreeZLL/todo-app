<script setup lang="ts">
import { computed, ref } from 'vue'
import { useAuthStore } from '@/stores/auth'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import { applyBackup, captureBackup, listBackups, mergeBackups, readBackup } from '@/utils/questionBackup'
import type { BackupEntry, QuestionBackup } from '@/utils/questionBackup'
import type { QuestionBank } from '@/types/questionBank'

const props = defineProps<{ banks: QuestionBank[] }>()
const emit = defineEmits<{ close: [] }>()
const auth = useAuthStore()
const entries = ref<BackupEntry[]>([])
const pending = ref<QuestionBackup | null>(null)
const restoring = ref<BackupEntry | null>(null)
const error = ref('')
const busy = ref(false)
const summary = ref({ added: 0, conflicts: 0 })
const userId = computed(() => auth.user?.id)
function refresh(): void {
  try { if (userId.value !== undefined) entries.value = listBackups(userId.value) }
  catch { error.value = '自动备份读取失败，请先导出当前数据。' }
}
refresh()
function download(): void {
  error.value = ''
  try {
    if (userId.value === undefined) throw new Error('请先登录。')
    const backup = captureBackup(userId.value, props.banks)
    const url = URL.createObjectURL(new Blob([JSON.stringify(backup, null, 2)], { type: 'application/json' }))
    const link = document.createElement('a')
    link.href = url; link.download = `question-bank-${new Date().toISOString().replace(/[:.]/g, '-')}.json`
    link.click(); setTimeout(() => URL.revokeObjectURL(url), 1000)
  } catch (cause) { error.value = cause instanceof Error ? cause.message : '导出失败。' }
}
async function preview(event: Event): Promise<void> {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  pending.value = null; error.value = ''
  if (!file || userId.value === undefined) return
  const account = userId.value
  busy.value = true
  try {
    if (file.size > 20000000) throw new Error('备份文件不能超过 20 MB。')
    const backup = readBackup(await file.text())
    if (account !== userId.value) throw new Error('账号已切换，请重新选择文件。')
    summary.value = mergeBackups(captureBackup(account), backup)
    pending.value = backup
  } catch (cause) { error.value = cause instanceof Error ? cause.message : '文件读取失败。' }
  finally { busy.value = false; input.value = '' }
}
function apply(mode: 'merge' | 'restore'): void {
  const backup = mode === 'merge' ? pending.value : restoring.value?.backup
  if (!backup || userId.value === undefined) return
  error.value = ''; busy.value = true
  try {
    applyBackup(userId.value, backup, mode)
    window.location.reload()
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : '操作失败，未能保存数据。'
    busy.value = false
  } finally { pending.value = null; restoring.value = null; refresh() }
}
</script>

<template>
  <section class="data-panel" aria-label="题库数据保护">
    <header><h2>数据保护</h2><button type="button" class="ui-button" :disabled="busy" @click="emit('close')">返回题库</button></header>
    <p class="ui-meta">数据保存在当前浏览器。自动备份保留最近 5 次；清除浏览器数据也会清除本地备份，请定期导出文件。</p>
    <p v-if="error" role="alert" class="data-error">{{ error }}</p>
    <div class="data-actions">
      <button type="button" class="ui-button ui-button-primary" :disabled="busy" @click="download">导出题库与学习记录</button>
      <label>导入备份文件 <input type="file" accept=".json,application/json" :disabled="busy" @change="preview" /></label>
    </div>
    <h3>自动备份与误删恢复</h3>
    <p v-if="!entries.length" class="ui-meta">暂无自动备份。此前已删除且未备份的数据无法从这里恢复。</p>
    <ul><li v-for="entry in entries" :key="entry.id"><div><strong>{{ entry.reason }}</strong><p class="ui-meta">{{ new Date(entry.backup.createdAt).toLocaleString() }}</p></div><button type="button" class="ui-button" :disabled="busy" @click="restoring = entry">恢复此版本</button></li></ul>
    <ConfirmDialog :visible="!!pending" title="合并导入备份" :message="`包含 ${pending ? Object.keys(pending.records).length : 0} 组记录；新增 ${summary.added} 组，差异 ${summary.conflicts} 组。新增题库和错题将合并，重复累计次数取较大值；题目内容、提示词及已有练习进度冲突时保留当前版本。导入前自动备份，成功后刷新页面。`" confirm-text="确认合并" :busy="busy" @cancel="pending = null" @confirm="apply('merge')" />
    <ConfirmDialog :visible="!!restoring" title="恢复备份版本" message="将整个题库和学习记录恢复到此备份时刻，替换此后新增或修改的数据。恢复前会备份当前状态，成功后刷新页面。请关闭其他题库页面后确认。" confirm-text="确认恢复" :busy="busy" @cancel="restoring = null" @confirm="apply('restore')" />
  </section>
</template>

<style scoped>
.data-panel { max-width: 1000px; margin: 0 auto; }
header, .data-actions, li { display: flex; flex-wrap: wrap; align-items: center; gap: 16px; }
header, li { justify-content: space-between; }
.data-actions { padding: 20px 0; }
input { max-width: 100%; }
label { display: flex; flex-wrap: wrap; gap: 12px; min-width: 0; }
ul { list-style: none; padding: 0; }
li { padding: 16px 0; border-bottom: 1px solid var(--gray-200); }
.data-error { color: #bf3030; }
</style>
