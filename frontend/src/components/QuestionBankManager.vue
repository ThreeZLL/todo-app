<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import { useQuestionEditsStore } from '@/stores/questionEdits'
import { appendQuestions, validateQuestions } from '@/utils/questionEditing'
import type { PracticeQuestion, QuestionBank } from '@/types/questionBank'

const props = defineProps<{ bank: QuestionBank; original?: QuestionBank; initialQuestionId?: number }>()
const emit = defineEmits<{ close: [] }>()
const edits = useQuestionEditsStore()
const mode = ref<'edit' | 'add' | 'batch'>('edit')
const selectedId = ref(props.initialQuestionId ?? props.bank.questions[0]?.id ?? 1)
const search = ref('')
const filteredQuestions = computed(() => {
  const query = search.value.trim().toLowerCase()
  return props.bank.questions.filter(q => !query || `${q.id} ${q.title} ${q.options.map(o => o.text).join(' ')} ${q.explanation}`.toLowerCase().includes(query))
})
const batch = ref('')
const message = ref('')
const error = ref('')
const baseline = ref('')
const draft = ref<PracticeQuestion>(blank())
const confirmation = ref('')
let pending: (() => void) | null = null
const dirty = computed(() => mode.value === 'batch' ? !!batch.value.trim() : JSON.stringify(draft.value) !== baseline.value)
const originalQuestion = computed(() => props.original?.questions.find(q => q.id === selectedId.value))
const canUndo = computed(() => !!edits.revisions[props.bank.id]?.previous)
const questionIndex = computed(() => props.bank.questions.findIndex(q => q.id === selectedId.value))

function moveQuestion(offset: number): void {
  const question = props.bank.questions[questionIndex.value + offset]
  if (question) navigate(() => { selectedId.value = question.id; error.value = ''; message.value = ''; loadDraft() })
}

function blank(): PracticeQuestion {
  return { id: edits.nextId(props.bank), title: '', options: ['A', 'B', 'C', 'D'].map(key => ({ key, text: '' })), answer: '', explanation: '' }
}

function loadDraft(): void {
  const question = props.bank.questions.find(q => q.id === selectedId.value) ?? props.bank.questions[0]!
  if (mode.value === 'edit') selectedId.value = question.id
  draft.value = mode.value === 'edit' ? JSON.parse(JSON.stringify(question)) as PracticeQuestion : blank()
  baseline.value = JSON.stringify(draft.value)
  batch.value = ''
}
watch(() => props.bank, loadDraft, { immediate: true })

function confirm(message: string, action: () => void): void {
  confirmation.value = message
  pending = action
}
function accept(): void {
  const action = pending
  pending = null
  confirmation.value = ''
  action?.()
}
function cancel(): void { pending = null; confirmation.value = '' }
function navigate(action: () => void): void {
  if (dirty.value) confirm('当前编辑尚未保存，确定放弃这些内容吗？', action)
  else action()
}
function switchMode(value: 'edit' | 'add' | 'batch'): void {
  if (mode.value === value) return
  navigate(() => { mode.value = value; error.value = ''; message.value = ''; loadDraft() })
}
function chooseQuestion(event: Event): void {
  const input = event.target as HTMLSelectElement
  const id = Number(input.value)
  input.value = String(selectedId.value)
  navigate(() => { selectedId.value = id; error.value = ''; message.value = ''; loadDraft() })
}

function save(): void {
  error.value = ''
  message.value = ''
  try {
    let questions: PracticeQuestion[]
    if (mode.value === 'batch') questions = appendQuestions(props.bank.questions, batch.value, edits.nextId(props.bank))
    else {
      const question = validateQuestions([{ ...draft.value, id: mode.value === 'add' ? edits.nextId(props.bank) : selectedId.value }])[0]!
      questions = mode.value === 'add' ? [...props.bank.questions, question]
        : props.bank.questions.map(q => q.id === question.id ? question : q)
    }
    const added = questions.length - props.bank.questions.length
    edits.save(props.bank, questions)
    selectedId.value = mode.value === 'edit' ? selectedId.value : questions[props.bank.questions.length]!.id
    mode.value = 'edit'
    draft.value = JSON.parse(JSON.stringify(questions.find(q => q.id === selectedId.value)!)) as PracticeQuestion
    baseline.value = JSON.stringify(draft.value)
    batch.value = ''
    message.value = added ? `已追加 ${added} 题` : '题目已保存'
  } catch (cause) {
    console.warn('[Question manager] Save failed', cause)
    error.value = cause instanceof DOMException ? '保存失败，浏览器存储不可用或空间不足。编辑内容已保留。'
      : cause instanceof Error ? cause.message : '保存失败，编辑内容已保留。'
  }
}

function restoreOriginal(): void {
  const original = originalQuestion.value
  if (!original) return
  confirm('确定恢复本题默认内容吗？未保存内容将被放弃，此操作可撤销。', () => {
    try {
      edits.save(props.bank, props.bank.questions.map(q => q.id === original.id ? original : q))
      error.value = ''; message.value = '已恢复本题默认内容'
    } catch (cause) { error.value = cause instanceof Error ? cause.message : '恢复失败' }
  })
}
function undo(): void {
  confirm('确定撤销上次保存吗？上次追加的题目将移除，未保存内容将被放弃，累计次数不改变。', () => {
    try {
      edits.undo(props.bank.id)
      mode.value = 'edit'; error.value = ''; message.value = '已撤销上次保存'
    } catch (cause) { error.value = cause instanceof Error ? cause.message : '撤销失败' }
  })
}
function beforeUnload(event: BeforeUnloadEvent): void {
  if (dirty.value) { event.preventDefault(); event.returnValue = '' }
}
onMounted(() => window.addEventListener('beforeunload', beforeUnload))
onBeforeUnmount(() => window.removeEventListener('beforeunload', beforeUnload))
</script>

<template>
  <section class="question-manager" aria-label="管理题目">
    <header><div><h2>{{ bank.name }} · 管理题目</h2><span class="ui-meta">单选题 · 共 {{ bank.questions.length }} 题</span></div><div class="manager-actions">
      <button type="button" class="ui-button" :disabled="!canUndo" @click="undo">撤销上次保存</button>
      <button type="button" class="ui-button" @click="navigate(() => emit('close'))">完成管理</button>
    </div></header>
    <div class="manager-modes" role="tablist" aria-label="管理方式">
      <button v-for="tab in ([{ key: 'edit', label: '修改题目' }, { key: 'add', label: '单题新增' }, { key: 'batch', label: '批量追加' }] as const)" :key="tab.key" type="button" role="tab" :aria-selected="mode === tab.key" class="ui-button" :class="{ 'ui-button-primary': mode === tab.key }" @click="switchMode(tab.key)">{{ tab.label }}</button>
    </div>
    <p v-if="error" role="alert" class="manager-error">{{ error }}</p>
    <p v-if="message" role="status">{{ message }}</p>
    <form @submit.prevent="save">
      <template v-if="mode === 'batch'">
        <label for="manage-batch">题目、选项、答案与解析</label>
        <textarea id="manage-batch" v-model="batch" class="ui-control" rows="16" maxlength="200000" placeholder="1、题干&#10;A.选项一&#10;B.选项二&#10;C.选项三&#10;D.选项四&#10;正确答案：A&#10;答案解析：解析内容" required></textarea>
        <span class="ui-meta">新题号从 {{ edits.nextId(bank) }} 开始</span>
      </template>
      <template v-else>
        <template v-if="mode === 'edit'">
          <label for="manage-search">搜索题目</label>
          <input id="manage-search" v-model="search" class="ui-control" placeholder="题号、题干、选项或解析" />
          <span class="ui-meta">匹配 {{ filteredQuestions.length }} 题</span>
          <div class="question-picker">
          <label for="manage-question">题目</label>
          <select id="manage-question" class="ui-control" :value="selectedId" @change="chooseQuestion"><option v-if="!filteredQuestions.some(q => q.id === selectedId)" :value="selectedId" disabled>当前题目（不在搜索结果中）</option><option v-for="q in filteredQuestions" :key="q.id" :value="q.id">{{ q.id }}、{{ q.title.length > 65 ? q.title.slice(0, 65) + '…' : q.title }}</option></select>
          </div>
        </template>
        <div class="question-heading"><span class="ui-badge">单选题</span><span class="ui-meta">{{ mode === 'edit' ? `${questionIndex + 1} / ${bank.questions.length}` : `新题号：${edits.nextId(bank)}` }}</span></div>
        <div class="question-title">
          <span aria-hidden="true">{{ mode === 'edit' ? selectedId : edits.nextId(bank) }}、</span>
          <textarea id="manage-title" v-model="draft.title" class="ui-control" aria-label="题干" rows="3" maxlength="20000" required placeholder="输入题干"></textarea>
        </div>
        <div class="edit-options">
          <div v-for="option in draft.options" :key="option.key" class="edit-option" :class="{ 'is-correct': draft.answer === option.key }">
            <label :for="`manage-option-${option.key}`" class="option-letter"><span aria-hidden="true">{{ option.key }}</span><span class="sr-only">选项 {{ option.key }}</span></label>
            <textarea :id="`manage-option-${option.key}`" v-model="option.text" :aria-label="`选项 ${option.key}`" class="ui-control option-text" rows="2" maxlength="20000" required :placeholder="`输入选项 ${option.key}`"></textarea>
            <span v-if="draft.answer === option.key" class="option-result">正确答案</span>
          </div>
        </div>
        <nav v-if="mode === 'edit'" class="question-navigation" aria-label="切换管理题目">
          <button type="button" class="ui-button" :disabled="questionIndex <= 0" @click="moveQuestion(-1)">上一题</button>
          <button type="button" class="ui-button" :disabled="questionIndex >= bank.questions.length - 1" @click="moveQuestion(1)">下一题</button>
        </nav>
        <section class="edit-explanation">
        <div class="answer-picker"><label for="manage-answer">正确答案</label>
        <select id="manage-answer" v-model="draft.answer" class="ui-control" required><option disabled value="">选择正确答案</option><option v-for="key in ['A', 'B', 'C', 'D']" :key="key" :value="key">{{ key }}</option></select>
        </div>
        <label for="manage-explanation" class="explanation-heading">答案简析</label>
        <textarea id="manage-explanation" v-model="draft.explanation" class="ui-control" rows="8" maxlength="100000" placeholder="输入答案简析"></textarea>
        </section>
      </template>
      <div class="manager-actions"><button type="submit" class="ui-button ui-button-primary">{{ mode === 'edit' ? '保存修改' : '保存并追加' }}</button>
        <button v-if="mode === 'edit' && originalQuestion" type="button" class="ui-button" @click="restoreOriginal">恢复本题默认内容</button>
      </div>
    </form>
    <ConfirmDialog :visible="!!confirmation" title="确认操作" :message="confirmation" @cancel="cancel" @confirm="accept" />
  </section>
</template>

<style scoped>
.question-manager { max-width: 1000px; margin: 0 auto; padding: 24px; background: #fff; box-sizing: border-box; }
header, .manager-actions, .manager-modes { display: flex; align-items: center; flex-wrap: wrap; gap: 12px; }
header { justify-content: space-between; margin-bottom: 20px; }
h2 { font-size: 20px; margin: 0 0 8px; overflow-wrap: anywhere; }
.manager-modes { margin-bottom: 20px; padding-bottom: 20px; border-bottom: 3px solid var(--gray-100); }
form { display: grid; gap: 10px; }
textarea, select { width: 100%; min-width: 0; box-sizing: border-box; }
textarea { resize: vertical; }
.question-title textarea, .edit-option textarea, #manage-explanation { field-sizing: content; }
.question-title textarea { min-height: 64px; }
.edit-option textarea { min-height: 48px; }
#manage-explanation { min-height: 180px; }
.manager-error { color: #bf3030; }
.question-picker, .answer-picker { display: flex; align-items: center; gap: 12px; }
.question-picker > label, .answer-picker > label { flex-shrink: 0; font-size: 13px; }
.question-picker select { max-width: 580px; }
.question-heading, .question-navigation { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.question-heading { margin-top: 18px; }
.question-title { display: flex; align-items: flex-start; gap: 4px; margin: 12px 0; font-size: 22px; line-height: 1.7; }
.question-title > span { padding-top: 10px; flex-shrink: 0; }
.question-title textarea { font-size: 22px; line-height: 1.7; font-weight: 500; border-color: transparent; background: transparent; padding: 10px 8px; }
.edit-options { display: grid; gap: 12px; }
.edit-option { display: flex; align-items: center; gap: 16px; padding: 14px 16px; min-height: 74px; border: 1px solid var(--gray-200); border-radius: 6px; }
.option-letter { display: grid; place-items: center; flex: 0 0 40px; height: 40px; border: 1px solid var(--gray-300); border-radius: 50%; font-size: 18px; }
.edit-option .option-text { flex: 1; width: 0; font-size: 17px; line-height: 1.65; color: inherit; background: transparent; border-color: transparent; padding: 8px; }
.question-title textarea:hover, .edit-option textarea:hover { border-color: var(--gray-300); }
.question-title textarea:focus, .edit-option textarea:focus { border-color: var(--primary-500); }
.is-correct { background: #effbf4; border-color: #72c99a; color: #157344; }
.is-correct .option-letter { background: #16864d; color: #fff; border-color: #16864d; }
.option-result { font-size: 12px; flex-shrink: 0; }
.question-navigation { margin-top: 14px; }
.edit-explanation { margin-top: 16px; padding-top: 20px; border-top: 5px solid var(--gray-100); }
.answer-picker select { width: 140px; }
.explanation-heading { display: block; font-size: 16px; font-weight: 600; margin: 20px 0 10px; }
.sr-only { position: absolute; width: 1px; height: 1px; padding: 0; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
@media (max-width: 600px) {
  .question-manager { padding: 0; }
  .question-title, .question-title textarea { font-size: 18px; }
  .edit-option { flex-wrap: wrap; gap: 8px; padding: 10px; }
  .edit-option .option-text { font-size: 15px; }
  .option-result { flex-basis: 100%; padding-left: 48px; }
}
</style>
