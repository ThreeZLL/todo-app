<script setup lang="ts">
import { questionStorage as localStorage } from '@/utils/questionStorage'
import { computed, ref, watch } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { useWrongQuestionsStore } from '@/stores/wrongQuestions'
import WrongQuestionBankView from '@/views/WrongQuestionBankView.vue'
import QuestionBankView from '@/views/QuestionBankView.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import QuestionImportPrompt from '@/components/QuestionImportPrompt.vue'
import QuestionBankManager from '@/components/QuestionBankManager.vue'
import { backupBeforeChange } from '@/utils/questionBackup'
import { practiceActionLabel, readSession, sessionKey } from '@/utils/questionSession'
import LearningOverview from '@/components/LearningOverview.vue'
import QuestionSearch from '@/components/QuestionSearch.vue'
import { useQuestionEditsStore } from '@/stores/questionEdits'
import { questionCatalog } from '@/stores/questionDatabase'
import { parseQuestionBank, restoreProgress, restoreQuestionBanks } from '@/utils/questionBank'
import type { QuestionBank, SavedQuestionBank } from '@/types/questionBank'

const auth = useAuthStore()
const wrongStore = useWrongQuestionsStore()
const edits = useQuestionEditsStore()
const managing = ref(false)
const libraryManaging = ref(false)
const customBanks = ref<SavedQuestionBank[]>([])
const selectedId = ref('')
const adding = ref(false)
const statistics = ref(false)
const showingWrong = ref(false)
const searching = ref(false)
const initialQuestionId = ref<number | undefined>()
const name = ref('')
const source = ref('')
const error = ref('')
const loadFailed = ref(false)
const deleting = ref<SavedQuestionBank | null>(null)
const storageKey = computed(() => auth.user ? `question-bank-library:v1:user:${auth.user.id}` : null)
const baseBanks = computed<QuestionBank[]>(() => [
  ...questionCatalog.value,
  ...customBanks.value.map(item => ({ id: item.id, name: item.name, questions: parseQuestionBank(item.source) })),
].reverse())
const banks = computed<QuestionBank[]>(() => baseBanks.value.map(item => ({ ...item, questions: edits.revisions[item.id]?.questions ?? item.questions })))
const selectedBank = computed(() => banks.value.find(item => item.id === selectedId.value))
const originalBank = computed(() => selectedId.value.startsWith('cdga') ? baseBanks.value.find(item => item.id === selectedId.value) : undefined)

watch(storageKey, key => {
  selectedId.value = ''
  managing.value = false
  libraryManaging.value = false
  adding.value = false
  statistics.value = false
  showingWrong.value = false
  searching.value = false
  initialQuestionId.value = undefined
  name.value = ''
  source.value = ''
  deleting.value = null
  error.value = ''
  loadFailed.value = false
  customBanks.value = []
  try {
    customBanks.value = restoreQuestionBanks(key ? localStorage.getItem(key) : null)
  } catch (cause) {
    console.warn('[Question bank] Cannot restore library', cause)
    loadFailed.value = true
    error.value = '本地题库读取失败，请刷新重试。原始存储已保留，仍可练习内置题库。'
  }
}, { immediate: true })

watch([banks, () => auth.user?.id], ([availableBanks]) => {
  wrongStore.migrate(availableBanks)
}, { immediate: true, flush: 'sync' })

function saveBanks(items: SavedQuestionBank[]): void {
  if (!storageKey.value || loadFailed.value) throw new Error('当前无法保存题库，请刷新后重试。')
  localStorage.setItem(storageKey.value, JSON.stringify(items))
  customBanks.value = items
}

function addBank(): void {
  error.value = ''
  try {
    const title = name.value.trim()
    if (!title || title.length > 80) throw new Error('题库名称需为 1–80 个字。')
    if (banks.value.some(item => item.name === title)) throw new Error('已存在同名题库，请更换名称。')
    parseQuestionBank(source.value)
    const item = { id: `custom-${crypto.randomUUID()}`, name: title, source: source.value.trim() }
    saveBanks([...customBanks.value, item])
    selectedId.value = item.id
    adding.value = false
    name.value = ''
    source.value = ''
  } catch (cause) {
    error.value = cause instanceof DOMException ? '保存失败，浏览器存储空间不足或不可用。题目内容已保留。' : cause instanceof Error ? cause.message : '新增题库失败。'
  }
}

function deleteBank(): void {
  if (!deleting.value) return
  try {
    if (!auth.user) throw new Error('请先登录')
    backupBeforeChange(auth.user.id, `删除题库前备份：${deleting.value.name}`)
    saveBanks(customBanks.value.filter(item => item.id !== deleting.value?.id))
    if (selectedId.value === deleting.value.id) selectedId.value = ''
    deleting.value = null
    error.value = ''
  } catch (cause) {
    console.warn('[Question bank] Cannot delete bank', cause)
    error.value = '备份或删除失败，题库已保留；请导出数据并检查浏览器存储空间后重试。'
    deleting.value = null
  }
}

function editSearchResult(bankId: string, questionId: number): void {
  searching.value = false
  const bank = banks.value.find(bank => bank.id === bankId)
  if (!bank?.questions.some(q => q.id === questionId)) { error.value = '原题库或题目已删除，请先恢复备份。'; return }
  selectedId.value = bankId
  initialQuestionId.value = questionId
  managing.value = true
}
function roundStatus(bank: QuestionBank): { summary: string; action: string; failed: boolean } {
  try {
    const raw = auth.user ? localStorage.getItem(sessionKey(bank.id, auth.user.id)) : null
    const saved = readSession(raw)
    const questions = saved?.sessionQuestions ?? bank.questions
    const progress = restoreProgress(raw, questions)
    const answered = Object.keys(progress.answers).length
    return { summary: answered ? `本轮已答 ${answered}/${questions.length}` : '尚未开始', action: practiceActionLabel(answered), failed: false }
  } catch { return { summary: '进度读取失败', action: '进度读取失败', failed: true } }
}
</script>

<template>
  <section class="bank-library ui-page" aria-label="题库管理">
    <LearningOverview v-if="statistics" :key="auth.user?.id" :banks="banks" @close="statistics = false" />
    <QuestionSearch v-if="searching" :key="auth.user?.id" :banks="banks" @close="searching = false" @edit="editSearchResult" />
    <WrongQuestionBankView v-if="showingWrong" :key="auth.user?.id" :banks="banks" @close="showingWrong = false" />
    <div v-show="!statistics && !searching && !showingWrong">
    <header v-if="adding" class="library-toolbar create-toolbar">
      <h2>新增题库</h2>
      <button type="button" class="ui-button" @click="adding = false">返回题库</button>
    </header>
    <header v-else class="library-toolbar">
      <div class="library-picker">
        <label for="practice-bank">题库</label>
        <select id="practice-bank" v-model="selectedId" class="ui-control" :disabled="managing">
          <option value="">全部题库</option>
          <option v-for="item in banks" :key="item.id" :value="item.id">{{ item.name }}（{{ item.questions.length }} 题）</option>
        </select>
      </div>
      <button v-if="!selectedId" type="button" class="ui-button" :aria-pressed="libraryManaging" @click="libraryManaging = !libraryManaging">{{ libraryManaging ? '退出题库管理' : '题库管理' }}</button>
      <button type="button" class="ui-button" :disabled="managing" @click="showingWrong = true; adding = false">错题库（{{ wrongStore.items.length }}）</button>
      <button v-if="!selectedId" type="button" class="ui-button" :disabled="loadFailed || managing" @click="adding = true">新增题库</button>
      <button type="button" class="ui-button" :disabled="managing" @click="statistics = true">学习统计</button>
      <button type="button" class="ui-button" :disabled="managing" @click="searching = true">搜索题目</button>
      <button v-if="selectedId" type="button" class="ui-button" :disabled="managing" @click="selectedId = ''; libraryManaging = false; error = ''">返回题库</button>
    </header>
    <p v-if="error" class="library-error" role="alert">{{ error }}</p>
    <p v-if="wrongStore.error" class="library-error" role="alert">{{ wrongStore.error }}</p>
    <p v-if="edits.error" class="library-error" role="alert">{{ edits.error }}</p>
    <form v-if="adding" class="library-form" @submit.prevent="addBank">
      <QuestionImportPrompt />
      <label for="bank-name">题库名称</label>
      <input id="bank-name" v-model="name" class="ui-control" maxlength="80" placeholder="例如：数据治理专项练习" required />
      <label for="bank-source">题目、选项与答案</label>
      <textarea id="bank-source" v-model="source" class="ui-control" rows="12" maxlength="200000" required
        placeholder="1、题目内容&#10;A.选项一&#10;B.选项二&#10;C.选项三&#10;D.选项四&#10;正确答案：A&#10;答案解析：解析内容（可选）&#10;&#10;2、下一道题目……"></textarea>
      <div class="create-actions"><button type="submit" class="ui-button ui-button-primary">保存并刷题</button></div>
    </form>
    <div v-show="!adding">
    <QuestionBankManager v-if="managing && selectedBank" :key="`${auth.user?.id}:${selectedBank.id}`" :bank="selectedBank" :original="originalBank" :initial-question-id="initialQuestionId" @close="managing = false; initialQuestionId = undefined" />
    <template v-else-if="!selectedBank">
      <h2>我的题库 <span class="ui-meta">{{ banks.length }} 个</span></h2>
      <ul class="bank-list">
        <li v-for="(item, index) in banks" :key="item.id">
          <div class="bank-description"><h3>{{ banks.length - index }}、{{ item.name }}</h3><span class="ui-meta">{{ item.questions.length }} 道单选题 · {{ item.id.startsWith('custom-') ? '自建题库' : '内置题库' }} · {{ roundStatus(item).summary }}</span></div>
          <div class="bank-row-actions">
            <button v-if="libraryManaging" type="button" class="ui-button" :aria-label="`管理 ${item.name} 的题目`" :disabled="loadFailed || !!edits.error" @click="selectedId = item.id; managing = true; adding = false">管理题目</button>
            <button type="button" class="ui-button ui-button-primary" :disabled="roundStatus(item).failed" :aria-label="`练习 ${item.name}`" @click="selectedId = item.id">{{ roundStatus(item).action }}</button>
            <button v-if="item.id.startsWith('custom-')" type="button" class="ui-button" :aria-label="`删除 ${item.name}`" :disabled="loadFailed" @click="deleting = customBanks.find(saved => saved.id === item.id) ?? null">删除</button>
          </div>
        </li>
      </ul>
    </template>
    <QuestionBankView v-else :key="`${auth.user?.id}:${selectedBank.id}`" :question-bank="selectedBank" />
    </div>
    <ConfirmDialog :visible="!!deleting" title="删除题库" :message="`确定删除“${deleting?.name ?? ''}”吗？删除前会自动备份。`" confirm-text="删除" @cancel="deleting = null" @confirm="deleteBank" />
    </div>
  </section>
</template>

<style scoped>
.bank-library { padding: 24px; }
.library-toolbar { display: flex; align-items: center; justify-content: space-between; gap: 16px; flex-wrap: wrap; padding-bottom: 20px; border-bottom: 1px solid var(--gray-200); margin-bottom: 24px; }
.library-picker { display: flex; align-items: center; gap: 12px; flex: 1; min-width: 0; }
.library-picker label { flex-shrink: 0; }
.library-picker select { max-width: 440px; }
.library-form { display: grid; gap: 12px; max-width: 1000px; margin: 0 auto; padding-bottom: 24px; }
.create-toolbar { max-width: 1000px; margin-left: auto; margin-right: auto; }
.bank-library .create-toolbar h2 { margin: 0; }
.create-actions { display: flex; gap: 12px; flex-wrap: wrap; }
.library-form textarea { resize: vertical; }
.bank-library h2 { font-size: 18px; margin: 0 0 16px; }
.bank-list { list-style: none; padding: 0; margin: 0; }
.bank-list li { display: flex; align-items: center; justify-content: space-between; gap: 20px; padding: 20px 0; border-bottom: 1px solid var(--gray-200); }
.bank-description { min-width: 0; }
.bank-description h3 { font-size: 16px; margin: 0 0 8px; overflow-wrap: anywhere; }
.bank-row-actions { display: flex; flex-wrap: wrap; gap: 8px; flex-shrink: 0; }
.library-error { color: #bf3030; }
@media (max-width: 600px) {
  .bank-library { padding: 12px; }
  .library-picker { flex-basis: 100%; }
  .bank-list li { align-items: flex-start; flex-direction: column; gap: 12px; }
  .bank-library :deep(.question-bank) { padding: 0; }
}
</style>
