<script setup lang="ts">
import { questionStorage as localStorage } from '@/utils/questionStorage'
import { computed, ref } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { replacementSession, readSession, sessionKey } from '@/utils/questionSession'
import { backupBeforeChange } from '@/utils/questionBackup'
import { useWrongQuestionsStore } from '@/stores/wrongQuestions'
import QuestionBankView from '@/views/QuestionBankView.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import { orderWrongPractice, resolveQuestionExplanation } from '@/utils/questionBank'
import type { QuestionBank } from '@/types/questionBank'

const props = defineProps<{ banks?: QuestionBank[] }>()
const emit = defineEmits<{ close: [] }>()
const store = useWrongQuestionsStore()
const auth = useAuthStore()
const pendingPractice = ref<QuestionBank | null>(null)
const savedKinds = ref<string[]>([])
function refreshSaved(): void {
  try { savedKinds.value = auth.user ? ['wrong-book', 'important-book'].filter(id => !!readSession(localStorage.getItem(sessionKey(id, auth.user!.id)))) : [] }
  catch { recoveryMessage.value = '练习记录读取失败，请刷新后重试。' }
}
function continueSaved(id: string): void {
  try {
    const saved = auth.user && readSession(localStorage.getItem(sessionKey(id, auth.user.id)))
    if (saved) practice.value = { id, name: saved.sessionName, questions: saved.sessionQuestions }
  } catch { recoveryMessage.value = '无法读取上次练习。' }
}
function launch(candidate: QuestionBank, replace = false): void {
  try {
    if (!auth.user) throw new Error('请先登录')
    const key = sessionKey(candidate.id, auth.user.id)
    if (!replace && localStorage.getItem(key)) { pendingPractice.value = candidate; return }
    if (localStorage.getItem(key)) backupBeforeChange(auth.user.id, `新开练习前备份：${candidate.name}`)
    localStorage.setItem(key, JSON.stringify(replacementSession(candidate, localStorage.getItem(key))))
    practice.value = candidate
    pendingPractice.value = null
    refreshSaved()
  } catch (cause) { recoveryMessage.value = cause instanceof Error ? cause.message : '无法开始练习，原记录已保留。' }
}
const selected = ref<string[]>([])
const confirmClear = ref(false)
const confirmReturn = ref(false)
const recoveryCount = ref<number | null>(null)
const minimumWrong = ref(1)
const recoveryBankIds = ref((props.banks ?? []).map(bank => bank.id))
const recoveryBanks = computed(() => (props.banks ?? []).filter(bank => recoveryBankIds.value.includes(bank.id)))
const allRecoveryBanks = computed(() => !!props.banks?.length && recoveryBanks.value.length === props.banks.length)
function toggleAllRecoveryBanks(): void {
  recoveryBankIds.value = allRecoveryBanks.value ? [] : (props.banks ?? []).map(bank => bank.id)
  previewRecovery()
}
const recoveryCounts = ref<Record<number, number>>({ 1: 0, 3: 0, 5: 0 })
const recoveryMessage = ref('')
const practice = ref<QuestionBank | null>(null)
const onlyImportant = ref(false)
refreshSaved()
const paperGroups = computed(() => {
  const groups = new Map<string, { id: string; name: string; count: number; importantCount: number }>()
  for (const item of store.items) {
    const group = groups.get(item.bankId) ?? { id: item.bankId, name: item.bankName, count: 0, importantCount: 0 }
    group.count++
    if (item.important) group.importantCount++
    groups.set(item.bankId, group)
  }
  const ordered = (props.banks ?? []).flatMap(bank => {
    const group = groups.get(bank.id)
    if (!group) return []
    groups.delete(bank.id)
    return [{ ...group, name: bank.name }]
  })
  return [...ordered, ...groups.values()]
})
const importantCount = computed(() => store.items.filter(item => item.important).length)
const visibleItems = computed(() => onlyImportant.value ? store.items.filter(item => item.important) : store.items)
const treeGroups = computed(() => [
  { id: '', name: '全部试卷', count: store.items.length, importantCount: importantCount.value, items: visibleItems.value },
  ...paperGroups.value.map(group => ({ ...group, items: visibleItems.value.filter(item => item.bankId === group.id) })),
])
const selectedKeys = computed(() => selected.value.filter(key => visibleItems.value.some(item => item.key === key)))
const allSelected = computed(() => visibleItems.value.length > 0 && selectedKeys.value.length === visibleItems.value.length)

function groupSelection(keys: string[]): { checked: boolean; partial: boolean } {
  const count = keys.filter(key => selectedKeys.value.includes(key)).length
  return { checked: keys.length > 0 && count === keys.length, partial: count > 0 && count < keys.length }
}

function toggleGroup(keys: string[]): void {
  const chosen = new Set(selectedKeys.value)
  if (groupSelection(keys).checked) keys.forEach(key => chosen.delete(key))
  else keys.forEach(key => chosen.add(key))
  selected.value = [...chosen]
}

function changeFilter(value: boolean): void {
  onlyImportant.value = value
  selected.value = []
}

function toggleImportant(key: string, event: Event): void {
  const input = event.target as HTMLInputElement
  if (!store.setImportant(key, input.checked)) input.checked = !input.checked
}

function selectAll(): void {
  selected.value = allSelected.value ? [] : visibleItems.value.map(item => item.key)
}

function startPractice(): void {
  const items = selectedKeys.value.length ? visibleItems.value.filter(item => selectedKeys.value.includes(item.key)) : visibleItems.value
  if (!items.length) return
  const ordered = selectedKeys.value.length
    ? [...items].sort((a, b) => b.wrongCount - a.wrongCount)
    : orderWrongPractice(items)
  const candidate: QuestionBank = {
    id: onlyImportant.value ? 'important-book' : 'wrong-book', name: onlyImportant.value ? '重点题目练习' : '错题库练习',
    questions: ordered.map((item, index) => {
      const source = props.banks?.find(bank => bank.id === item.bankId)?.questions.find(question => question.id === item.question.id)
      return { ...item.question, id: index + 1,
        explanation: resolveQuestionExplanation(item.question, source),
        sourceBankId: item.bankId, sourceBankName: item.bankName, sourceQuestionId: item.question.id }
    }),
  }
  launch(candidate)
}

function clearSelected(): void {
  if (store.remove(selectedKeys.value)) selected.value = []
  confirmClear.value = false
}

function previewRecovery(): void {
  recoveryMessage.value = ''
  try {
    const counts: Record<number, number> = {}
    for (const threshold of [1, 3, 5]) counts[threshold] = store.recoveryCandidates(recoveryBanks.value, threshold).length
    recoveryCounts.value = counts
    recoveryCount.value = counts[minimumWrong.value] ?? 0
  } catch (cause) {
    console.warn('[Wrong questions] Recovery preview failed', cause)
    recoveryCount.value = null
    recoveryMessage.value = '答题记录读取失败，未修改任何记录。请检查浏览器存储后重试。'
  }
}

function changeMinimumWrong(event: Event): void {
  minimumWrong.value = Number((event.target as HTMLSelectElement).value)
  previewRecovery()
}

function recover(): void {
  try {
    const count = store.recoverFromProgress(recoveryBanks.value, minimumWrong.value)
    const scope = allRecoveryBanks.value ? '全部题库' : recoveryBanks.value.map(bank => bank.name).join('、') || '所选题库'
    recoveryMessage.value = `已从${scope}增加 ${count} 道累计答错至少 ${minimumWrong.value} 次的题目，练习进度和累计次数未改变。`
  } catch (cause) {
    console.warn('[Wrong questions] Recovery failed', cause)
    recoveryMessage.value = '增加失败，原有记录未修改。请检查浏览器存储后重试。'
  }
  recoveryCount.value = null
}
</script>

<template>
  <section class="wrong-library" aria-label="错题库">
    <header v-if="!practice" class="wrong-toolbar">
      <h2>错题库 <span class="ui-meta">{{ store.items.length }} 题</span></h2>
      <div class="wrong-actions">
        <button v-for="kind in savedKinds" :key="kind" type="button" class="ui-button" @click="continueSaved(kind)">{{ kind === 'important-book' ? '继续重点练习' : '继续错题练习' }}</button>
        <button type="button" class="ui-button" :disabled="!props.banks?.length" :aria-expanded="recoveryCount !== null" aria-controls="add-from-records" @click="previewRecovery">从答题记录中增加</button>
          <button type="button" class="ui-button" :disabled="!selectedKeys.length" @click="confirmClear = true">清除所选题目（{{ selectedKeys.length }}）</button>
          <button type="button" class="ui-button ui-button-primary" :disabled="!visibleItems.length" @click="startPractice">{{ selectedKeys.length ? '练习所选' : onlyImportant ? '练习重点题目' : '练习全部' }}</button>
        <button type="button" class="ui-button" @click="emit('close')">返回题库</button>
      </div>
    </header>
    <p v-if="recoveryMessage && !practice" role="status">{{ recoveryMessage }}</p>
    <form v-if="recoveryCount !== null && !practice" id="add-from-records" class="record-add-form" @submit.prevent="recover">
      <span id="recovery-bank-label">来源题库</span>
      <details class="recovery-bank-picker">
        <summary class="ui-control" aria-labelledby="recovery-bank-label recovery-bank-summary"><span id="recovery-bank-summary">{{ allRecoveryBanks ? '全部题库' : recoveryBanks.length ? `已选 ${recoveryBanks.length} 个题库` : '请选择题库' }}</span></summary>
        <div class="recovery-bank-options" role="group" aria-label="来源题库选择">
          <label><input type="checkbox" :checked="allRecoveryBanks" :indeterminate="recoveryBanks.length > 0 && !allRecoveryBanks" @change="toggleAllRecoveryBanks" />全部题库</label>
          <label v-for="bank in props.banks" :key="bank.id"><input v-model="recoveryBankIds" type="checkbox" :value="bank.id" @change="previewRecovery" />{{ bank.name }}</label>
        </div>
      </details>
      <label for="minimum-wrong">累计答错次数</label>
      <select id="minimum-wrong" :value="minimumWrong" class="ui-control" @change="changeMinimumWrong">
        <option v-for="threshold in [1, 3, 5]" :key="threshold" :value="threshold">答错{{ threshold }}次以上（含{{ threshold }}次）· {{ recoveryCounts[threshold] }}题</option>
      </select>
      <span role="status">可增加 {{ recoveryCount }} 题</span>
      <button type="submit" class="ui-button ui-button-primary" :disabled="!recoveryCount">确认增加</button>
      <button type="button" class="ui-button" @click="recoveryCount = null">取消</button>
    </form>
    <QuestionBankView v-if="practice" :question-bank="practice" transient>
      <template #header-actions>
        <button type="button" class="ui-button" @click="confirmReturn = true">返回错题列表</button>
      </template>
    </QuestionBankView>
    <template v-else>
      <div class="wrong-filters" role="group" aria-label="题目范围">
        <label><input type="radio" name="wrong-filter" :checked="!onlyImportant" @change="changeFilter(false)" /> 全部错题（{{ store.items.length }}）</label>
        <label><input type="radio" name="wrong-filter" :checked="onlyImportant" @change="changeFilter(true)" /> 重点题目（{{ importantCount }}）</label>
      </div>
      <p v-if="!visibleItems.length" class="ui-meta">{{ onlyImportant ? '暂无重点题目' : '暂无错题' }}</p>
      <template v-else>
        <details v-for="paper in treeGroups" :key="paper.id" class="paper-group">
          <summary>
            <label @click.stop><input type="checkbox" :checked="groupSelection(paper.items.map(item => item.key)).checked" :indeterminate="groupSelection(paper.items.map(item => item.key)).partial" :disabled="!paper.items.length" :aria-label="`勾选 ${paper.name}`" @change="toggleGroup(paper.items.map(item => item.key))" /> {{ paper.name }}</label>
            <span class="ui-meta">错题 {{ paper.count }} 题 · 重点 {{ paper.importantCount }} 题</span>
          </summary>
          <p v-if="!paper.items.length" class="ui-meta">暂无符合筛选的题目</p>
        <ul class="wrong-list">
          <li v-for="item in paper.items" :key="item.key">
            <input :id="`wrong-select-${paper.id}-${item.key}`" v-model="selected" type="checkbox" :value="item.key" :aria-label="`选择 ${item.bankName} 第 ${item.question.id} 题`" />
            <div class="wrong-item-content">
              <div class="wrong-item-meta">
                <label :for="`wrong-select-${paper.id}-${item.key}`" class="ui-meta">{{ item.bankName }} · 第 {{ item.question.id }} 题 · {{ item.lastAnswer ? `收录时作答 ${item.lastAnswer}` : '未作答收录' }}</label>
                <label class="important-toggle"><input type="checkbox" :checked="!!item.important" :aria-label="`重点题目：${item.bankName} 第 ${item.question.id} 题`" @change="toggleImportant(item.key, $event)" /> 重点题目</label>
              </div>
              <label :for="`wrong-select-${paper.id}-${item.key}`"><strong>{{ item.question.title }}</strong></label>
              <span class="attempt-counts"><span class="correct-count">答对 {{ item.correctCount }} 次</span><span class="wrong-count">答错 {{ item.wrongCount }} 次</span></span>
            </div>
          </li>
        </ul>
        </details>
      </template>
    </template>
    <ConfirmDialog :visible="confirmClear" title="清除所选题目" :message="`确定从错题库中清除选中的 ${selectedKeys.length} 道题吗？`" confirm-text="清除所选题目" @cancel="confirmClear = false" @confirm="clearSelected" />
    <ConfirmDialog :visible="confirmReturn" title="返回错题列表" message="是否返回错题列表？本轮题序、位置和已保存答案会保留，可再次继续练习。" confirm-text="确认返回" cancel-text="继续练习" @cancel="confirmReturn = false" @confirm="confirmReturn = false; practice = null; refreshSaved()" />
    <ConfirmDialog :visible="!!pendingPractice" title="已有练习记录" message="新开一轮会备份并替换上次练习。也可取消后点击继续练习。" confirm-text="新开一轮" @cancel="pendingPractice = null" @confirm="pendingPractice && launch(pendingPractice, true)" />
  </section>
</template>

<style scoped>
.wrong-toolbar, .wrong-actions { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; justify-content: space-between; }
.record-add-form { display: flex; align-items: center; flex-wrap: wrap; gap: 12px; padding: 16px 0; border-bottom: 1px solid var(--gray-200); }
.record-add-form select { width: 230px; max-width: 100%; }
.recovery-bank-picker { position: relative; width: 240px; max-width: 100%; }
.recovery-bank-picker summary { cursor: pointer; }
.recovery-bank-options { position: absolute; top: calc(100% + 4px); left: 0; width: 100%; box-sizing: border-box; z-index: 5; max-height: 300px; overflow-y: auto; padding: 8px; background: #fff; border: 1px solid var(--gray-200); border-radius: 6px; box-shadow: 0 4px 12px #00000014; }
.recovery-bank-options label { display: flex; align-items: flex-start; gap: 8px; padding: 8px; cursor: pointer; overflow-wrap: anywhere; }
.recovery-bank-options label:hover { background: var(--gray-50); }
.recovery-bank-options input { flex-shrink: 0; margin-top: 4px; }
.wrong-select-all { display: flex; gap: 10px; margin: 20px 0 8px; align-items: center; }
.wrong-list { list-style: none; margin: 0; padding: 0; }
.paper-group { border-bottom: 1px solid var(--gray-200); padding: 18px 0; }
.paper-group summary { cursor: pointer; overflow-wrap: anywhere; }
.paper-group summary label { display: inline; cursor: pointer; font-weight: 600; margin-right: 16px; }
.paper-group summary input { margin-right: 8px; }
.paper-group .wrong-list { margin-left: 24px; }
.wrong-filters { display: flex; flex-wrap: wrap; gap: 20px; margin-top: 16px; }
.wrong-filters label { display: flex; align-items: center; gap: 8px; cursor: pointer; }
.wrong-item-content { min-width: 0; }
.wrong-item-meta { display: flex; align-items: center; flex-wrap: wrap; gap: 8px 16px; }
.wrong-list .important-toggle { align-items: center; gap: 6px; font-size: 13px; white-space: nowrap; }
.wrong-list .important-toggle input { margin-top: 0; }
.attempt-counts { display: flex; flex-wrap: wrap; gap: 16px; margin-top: 8px; font-size: 13px; font-variant-numeric: tabular-nums; }
.correct-count { color: #157344; }
.wrong-count { color: #bf3030; }
.wrong-list li { display: flex; align-items: flex-start; gap: 12px; padding: 16px 0; border-bottom: 1px solid var(--gray-200); }
.wrong-list label { display: flex; align-items: flex-start; gap: 12px; cursor: pointer; }
.wrong-list input { flex-shrink: 0; margin-top: 4px; }
.wrong-list strong { display: block; font-weight: 500; line-height: 1.7; margin-top: 6px; overflow-wrap: anywhere; }
</style>
