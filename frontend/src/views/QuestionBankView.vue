<script setup lang="ts">
import { questionStorage as localStorage } from '@/utils/questionStorage'
import { computed, reactive, ref, watch, onMounted } from 'vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import { useAuthStore } from '@/stores/auth'
import { useWrongQuestionsStore } from '@/stores/wrongQuestions'
import bank from '@/data/cdga-questions.json'
import { isAnswerKey, restoreProgress } from '@/utils/questionBank'
import { newSession, readSession, replacementSession } from '@/utils/questionSession'
import { backupBeforeChange } from '@/utils/questionBackup'
import type { AnswerKey, PracticeProgress, PracticeQuestion, QuestionBank } from '@/types/questionBank'

const props = defineProps<{ questionBank?: QuestionBank; transient?: boolean }>()
const questions = reactive<PracticeQuestion[]>(JSON.parse(JSON.stringify(props.questionBank?.questions ?? bank)))
const bankName = props.questionBank?.name ?? 'CDGA 模拟题'
const bankId = props.questionBank?.id ?? 'cdga'
const auth = useAuthStore()
const wrongStore = useWrongQuestionsStore()
const progress = ref<PracticeProgress>(restoreProgress(null, questions))
const storageError = ref('')
const reviewIds = ref<number[] | null>(null)
const resumeQuestionId = ref<number | null>(null)
const showReset = ref(false)
const pendingRemoval = ref<{ key: string; userId: number | undefined } | null>(null)
const removalMessage = ref('')
const storageKey = computed(() => auth.user ? `question-bank:${bankId}:v1:user:${auth.user.id}` : null)
let session = newSession({ id: bankId, name: bankName, questions })
let lastRaw: string | null = null
let loadFailed = false

watch(storageKey, key => {
  reviewIds.value = null
  resumeQuestionId.value = null
  storageError.value = ''
  loadFailed = false
  try {
    lastRaw = key ? localStorage.getItem(key) : null
    const saved = readSession(lastRaw)
    if (saved) {
      session = saved
      questions.splice(0, questions.length, ...saved.sessionQuestions)
      reviewIds.value = saved.reviewIds
      resumeQuestionId.value = saved.resumeQuestionId
    } else {
      session = newSession(props.questionBank ?? { id: bankId, name: bankName, questions: bank })
      questions.splice(0, questions.length, ...session.sessionQuestions)
    }
    progress.value = restoreProgress(lastRaw, questions)
  } catch (error) {
    console.warn('[Question bank] Cannot restore progress', error)
    progress.value = restoreProgress(null, questions)
    loadFailed = true
    storageError.value = '进度读取失败，原记录已保留。请先导出数据或恢复备份，暂不能继续保存。'
  }
}, { immediate: true })
onMounted(() => { if (!loadFailed) persist() })

const visibleQuestions = computed(() => reviewIds.value === null ? questions : questions.filter(q => reviewIds.value?.includes(q.id)))
const current = computed(() => visibleQuestions.value.find(q => q.id === progress.value.questionId) ?? visibleQuestions.value[0])
const index = computed(() => visibleQuestions.value.findIndex(q => q.id === current.value?.id))
const selected = computed(() => current.value ? progress.value.answers[current.value.id] : undefined)
const explanationLines = computed(() => (current.value?.explanation || '暂无解析').split('\n').filter(line => line.trim()).map(line => {
  const option = current.value?.options.find(option => line.startsWith(`${option.key} ${option.text}：`))
  const label = option ? `${option.key} ${option.text}：`
    : line.match(/^(正确答案（题库）|原因|记忆要点|注意|原题参考)：/)?.[0] ?? ''
  return { label, text: line.slice(label.length) }
}))
const retainedEntry = computed(() => current.value && wrongStore.items.find(item =>
  item.bankId === (current.value!.sourceBankId ?? bankId)
  && item.question.id === (current.value!.sourceQuestionId ?? current.value!.id)))
const retained = computed(() => !!retainedEntry.value)
const currentWrongCount = computed(() => {
  const question = current.value
  if (!question) return 0
  const key = JSON.stringify([question.sourceBankId ?? bankId, question.sourceQuestionId ?? question.id])
  return wrongStore.attempts[key]?.wrongCount ?? 0
})
const currentCounts = computed(() => current.value ? wrongStore.attempts[JSON.stringify([current.value.sourceBankId ?? bankId, current.value.sourceQuestionId ?? current.value.id])] : undefined)
const retainError = ref('')
watch(current, () => { retainError.value = ''; removalMessage.value = '' })

function toggleCurrentImportant(): void {
  const item = retainedEntry.value
  if (!item || !wrongStore.setImportant(item.key, !item.important)) {
    retainError.value = '重点标记保存失败，请重试。'
    return
  }
  retainError.value = ''
}

function requestRemoval(): void {
  const question = current.value
  if (!question || !retained.value) return
  pendingRemoval.value = {
    key: JSON.stringify([question.sourceBankId ?? bankId, question.sourceQuestionId ?? question.id]),
    userId: auth.user?.id,
  }
}

function removeCurrent(): void {
  const target = pendingRemoval.value
  pendingRemoval.value = null
  if (!target || target.userId !== auth.user?.id) return
  if (!wrongStore.remove([target.key])) {
    retainError.value = '移除失败，原错题仍保留，请重试。'
    return
  }
  retainError.value = ''
  removalMessage.value = '已从错题库移除。本轮题目和进度保留；之后再次答错会重新收录。'
}

function retainCurrent(): void {
  const question = current.value
  if (!question || (retained.value && !progress.value.resolvedIds.includes(question.id))) return
  try {
    wrongStore.retain(question.sourceBankId ?? bankId, question.sourceBankName ?? bankName,
      { ...question, id: question.sourceQuestionId ?? question.id }, selected.value ?? null)
    retainError.value = ''
    progress.value.resolvedIds = progress.value.resolvedIds.filter(id => id !== question.id)
    persist()
  } catch (cause) {
    console.warn('[Question bank] Cannot retain question', cause)
    retainError.value = '加入错题失败，请检查浏览器存储后重试。'
  }
}
const answeredCount = computed(() => Object.keys(progress.value.answers).length)
const correctCount = computed(() => questions.filter(q => progress.value.answers[q.id] === q.answer).length)
const wrongQuestions = computed(() => questions.filter(q => progress.value.answers[q.id] && progress.value.answers[q.id] !== q.answer))
const reviewQuestions = computed(() => {
  // Wrong-book sessions review only mistakes made in this practice, not retained history.
  if (props.transient) return wrongQuestions.value
  const retainedKeys = new Set(wrongStore.items.map(item => item.key))
  const wrongIds = new Set(wrongQuestions.value.map(question => question.id))
  return questions.filter(question => wrongIds.has(question.id)
    || (!progress.value.resolvedIds.includes(question.id)
      && retainedKeys.has(JSON.stringify([question.sourceBankId ?? bankId, question.sourceQuestionId ?? question.id]))))
})
const completed = computed(() => visibleQuestions.value.length > 0 && visibleQuestions.value.every(q => progress.value.answers[q.id]))
const remainingCount = computed(() => questions.filter(q => !progress.value.answers[q.id] && !reviewIds.value?.includes(q.id)).length)

function persist(): void {
  if (!storageKey.value) return
  try {
    if (loadFailed) throw new Error('原记录无法读取')
    if (localStorage.getItem(storageKey.value) !== lastRaw) throw new Error('其他页面已更改本轮练习，请刷新后继续。')
    const raw = JSON.stringify({ ...session, ...progress.value, sessionQuestions: questions, reviewIds: reviewIds.value, resumeQuestionId: resumeQuestionId.value, updatedAt: new Date().toISOString() })
    localStorage.setItem(storageKey.value, raw)
    lastRaw = raw
    storageError.value = ''
  } catch (error) {
    console.warn('[Question bank] Cannot save progress', error)
    storageError.value = `进度暂时无法保存，刷新后可能丢失。${error instanceof Error ? error.message : ''}`
  }
}

function answer(key: string): void {
  if (!current.value || selected.value || !isAnswerKey(key) || loadFailed) return
  let recorded: AnswerKey = key
  try {
    if (storageKey.value && localStorage.getItem(storageKey.value) !== lastRaw) throw new Error('其他页面已更改练习')
    const question = current.value
    recorded = wrongStore.record(question.sourceBankId ?? bankId, question.sourceBankName ?? bankName,
      { ...question, id: question.sourceQuestionId ?? question.id }, key, `${session.sessionId}:${session.attemptRound}:${question.id}`) ?? key
  } catch (cause) {
    console.warn('[Question bank] Cannot retain wrong answer', cause)
    storageError.value = '错题保存失败，请检查浏览器存储后重新选择答案。'
    return
  }
  const previous = progress.value
  const question = current.value
  const resolvedIds = previous.resolvedIds.filter(id => id !== question.id)
  if (!props.transient && reviewIds.value !== null && recorded === question.answer) resolvedIds.push(question.id)
  const next = { ...previous, answers: { ...previous.answers, [question.id]: recorded }, resolvedIds }
  progress.value = next
  persist()
}

function goTo(id: number): void {
  progress.value.questionId = id
  persist()
}

function move(offset: number): void {
  const question = visibleQuestions.value[index.value + offset]
  if (question) goTo(question.id)
}

function reviewWrong(): void {
  const ids = reviewQuestions.value.map(q => q.id)
  if (!ids.length) return
  if (reviewIds.value === null) {
    const position = questions.findIndex(q => q.id === current.value?.id)
    const ordered = [...questions.slice(Math.max(0, position)), ...questions.slice(0, Math.max(0, position))]
    resumeQuestionId.value = ordered.find(q => !progress.value.answers[q.id] && !ids.includes(q.id))?.id
      ?? current.value?.id ?? questions[0]?.id ?? null
  }
  reviewIds.value = ids
  session.attemptRound++
  for (const id of ids) delete progress.value.answers[id]
  goTo(ids[0]!)
}

function resumePractice(): void {
  const id = resumeQuestionId.value ?? current.value?.id ?? questions[0]?.id
  reviewIds.value = null
  resumeQuestionId.value = null
  if (id !== undefined && id !== null) goTo(id)
}

function restart(): void {
  try {
    if (loadFailed) throw new Error('进度读取失败')
    if (storageKey.value && localStorage.getItem(storageKey.value) !== lastRaw) throw new Error('练习记录已变更')
    if (auth.user) backupBeforeChange(auth.user.id, `重新开始前备份：${bankName}`)
    const next = replacementSession(props.questionBank ?? { id: bankId, name: bankName, questions: bank }, lastRaw)
    const raw = JSON.stringify(next)
    if (storageKey.value) {
      localStorage.setItem(storageKey.value, raw)
      lastRaw = raw
    }
    session = next
    questions.splice(0, questions.length, ...session.sessionQuestions)
  } catch {
    storageError.value = '备份失败，未清除本轮练习。请先导出数据。'
    showReset.value = false
    return
  }
  progress.value = restoreProgress(null, questions)
  reviewIds.value = null
  resumeQuestionId.value = null
  showReset.value = false
  persist()
}

function status(question: PracticeQuestion): string {
  const key: AnswerKey | undefined = progress.value.answers[question.id]
  return !key ? '未答' : key === question.answer ? '正确' : '错误'
}
</script>

<template>
  <section class="question-bank ui-page" aria-label="学习题库">
    <header class="bank-header">
      <div class="bank-overview">
        <h2>{{ bankName }}</h2>
        <div class="bank-stats">
          <span class="bank-meta">单选题 · 共 {{ questions.length }} 题</span>
          <span>本轮已答 {{ answeredCount }}/{{ questions.length }}</span>
          <span class="correct-text">答对 {{ correctCount }}</span>
          <span class="wrong-text">答错 {{ wrongQuestions.length }}</span>
          <span>正确率 {{ answeredCount ? Math.round(correctCount / answeredCount * 100) : 0 }}%</span>
        </div>
      </div>
      <div class="bank-actions">
        <slot name="header-actions" />
        <button v-if="reviewIds !== null" type="button" class="ui-button" @click="resumePractice">返回正常练习</button>
        <button type="button" class="ui-button" :disabled="!reviewQuestions.length" @click="reviewWrong">错题重练（{{ reviewQuestions.length }}）</button>
        <button type="button" class="ui-button" :disabled="!answeredCount" @click="showReset = true">重新开始</button>
      </div>
    </header>
    <progress :value="answeredCount" :max="questions.length" aria-label="答题进度"></progress>
    <p v-if="storageError" role="alert" class="storage-error">{{ storageError }}</p>
    <article v-if="current" class="practice-question" :key="current.id">
      <div class="question-heading"><div class="question-labels"><span class="ui-badge">{{ reviewIds !== null ? '错题重练 · 单选题' : '单选题' }}</span><span class="bank-meta" aria-live="polite">本题累计答错 {{ currentWrongCount }} 次 · 答对 {{ currentCounts?.correctCount ?? 0 }} 次</span><span class="bank-meta">最近作答：{{ currentCounts?.lastAnsweredAt ? new Date(currentCounts.lastAnsweredAt).toLocaleString() : '暂无时间记录' }}</span></div><span class="bank-meta">{{ index + 1 }} / {{ visibleQuestions.length }}</span></div>
      <h3>{{ current.id }}、{{ current.title }}</h3>
      <div class="retain-action">
        <button v-if="props.transient && retainedEntry" type="button" class="ui-button" :aria-pressed="!!retainedEntry.important" @click="toggleCurrentImportant">{{ retainedEntry.important ? '取消重点题目' : '设为重点题目' }}</button>
        <button v-if="retained" type="button" class="ui-button" @click="requestRemoval">从错题库移除</button>
        <button type="button" class="ui-button" :disabled="!!retained && !progress.resolvedIds.includes(current.id)" @click="retainCurrent">{{ progress.resolvedIds.includes(current.id) ? '再次加入重练' : retained ? '已加入错题' : '加入错题' }}</button>
      </div>
      <p v-if="retainError" role="alert" class="storage-error">{{ retainError }}</p>
      <p v-if="removalMessage" role="status" class="bank-meta">{{ removalMessage }}</p>
      <svg v-if="current.diagram === 'student-course'" class="question-diagram" viewBox="0 0 640 100" role="img" aria-label="Student 与 Course 通过 Attend 关联，连线两端均为空心圆和三叉线">
        <g fill="none" stroke="currentColor" stroke-width="1.5">
          <rect x="10" y="30" width="150" height="45" />
          <rect x="480" y="30" width="150" height="45" />
          <path d="M160 52.5H480 M160 40L194 52.5L160 65 M480 40L446 52.5L480 65" />
          <circle cx="202" cy="52.5" r="6" fill="var(--white, white)" />
          <circle cx="438" cy="52.5" r="6" fill="var(--white, white)" />
        </g>
        <g fill="currentColor" text-anchor="middle" font-size="20">
          <text x="85" y="59">Student</text>
          <text x="555" y="59">Course</text>
          <text x="320" y="44">Attend</text>
        </g>
      </svg>
      <p v-if="current.sourceBankName" class="bank-meta">来源：{{ current.sourceBankName }} · 第 {{ current.sourceQuestionId }} 题</p>
      <div v-if="current.diagram === 'student-application'" class="diagram-scroll" tabindex="0" role="region" aria-label="STUDENT 与 APPLICATION 关系图">
        <svg class="entity-diagram" viewBox="0 0 730 240" role="img" aria-label="STUDENT 表包含学生编号等字段，APPLICATION 表包含申请编号、学生编号外键及提交日期，通过 Submit 关联">
          <g fill="none" stroke="currentColor" stroke-width="1.5">
            <rect x="10" y="35" width="245" height="190" />
            <path d="M10 73H255 M445 143H720" />
            <rect x="445" y="105" width="275" height="105" />
            <path d="M255 140H445" stroke-dasharray="5 4" />
            <path d="M280 130V150 M445 128L420 140L445 152" />
            <circle cx="412" cy="140" r="6" fill="var(--white, white)" />
          </g>
          <g fill="currentColor" font-size="16" font-family="monospace">
            <text x="10" y="25">STUDENT</text><text x="20" y="60">STUDENT_NUM</text>
            <text x="20" y="97">STUDENT_FIRST_NAM</text><text x="20" y="123">STUDENT_LAST_NAM</text>
            <text x="20" y="149">STUDENT_BIRTH_DT</text><text x="20" y="175">SCHOOL_CD</text><text x="20" y="201">SCHOOL_NAM</text>
            <text x="445" y="95">APPLICATION</text><text x="455" y="130">APPLICATION_NUM</text>
            <text x="455" y="168">STUDENT_NUM(FK)</text><text x="455" y="194">APPLICATION_SUBMISSION_DT</text>
            <text x="315" y="130">Submit</text>
          </g>
        </svg>
      </div>
      <ol v-if="current.diagram === 'master-data-process'" class="process-diagram" aria-label="数据管理处理步骤流程图">
        <li>数据模型管理</li><li>数据采集</li><li>数据验证、标准化和丰富</li><li>实体解析</li><li>数据共享和管理工作</li>
      </ol>
      <div class="answer-options" role="group" :aria-label="`第 ${current.id} 题选项`">
        <button v-for="option in current.options" :key="option.key" type="button"
          class="answer-option" :disabled="!!selected"
          :class="{ correct: selected && option.key === current.answer, wrong: selected === option.key && option.key !== current.answer }"
          :aria-pressed="selected === option.key" @click="answer(option.key)">
          <span class="option-letter">{{ option.key }}</span><span class="option-text">{{ option.text }}</span>
          <span v-if="selected && option.key === current.answer" class="option-result">正确答案</span>
          <span v-else-if="selected === option.key" class="option-result">你的答案 · 错误</span>
        </button>
      </div>
      <footer class="question-navigation">
        <button type="button" class="ui-button" :disabled="index <= 0" @click="move(-1)">上一题</button>
        <span v-if="index === visibleQuestions.length - 1" class="bank-meta">已到最后一题</span>
        <button type="button" class="ui-button ui-button-primary" :disabled="index >= visibleQuestions.length - 1" @click="move(1)">下一题</button>
      </footer>
      <section v-if="selected" class="answer-result" aria-live="polite" aria-label="答案与解析">
        <h4 :class="selected === current.answer ? 'correct-text' : 'wrong-text'">{{ selected === current.answer ? '回答正确' : '回答错误' }}</h4>
        <p>正确答案：<strong class="correct-text">{{ current.answer }}</strong><span class="your-answer">你的答案：<strong :class="selected === current.answer ? 'correct-text' : 'wrong-text'">{{ selected }}</strong></span></p>
        <div class="explanation" aria-label="答案简析">
          <h5>答案简析</h5>
          <p v-for="(line, lineIndex) in explanationLines" :key="lineIndex"><strong v-if="line.label">{{ line.label }}</strong>{{ line.text }}</p>
        </div>
      </section>
      <p v-if="completed" class="completion" role="status">{{ reviewIds !== null ? '本轮错题练习已完成' : '本轮练习已完成' }} · 答对 {{ visibleQuestions.filter(q => progress.answers[q.id] === q.answer).length }} / {{ visibleQuestions.length }} 题</p>
      <div v-if="completed && reviewIds !== null" class="bank-actions">
        <button type="button" class="ui-button ui-button-primary" @click="resumePractice">{{ remainingCount ? `继续做剩余题目（${remainingCount}）` : '返回全部题目' }}</button>
        <button v-if="reviewQuestions.length" type="button" class="ui-button ui-button-primary" @click="reviewWrong">继续重练（{{ reviewQuestions.length }}）</button>
        <p v-else class="correct-text" role="status">错题已全部消缺</p>
      </div>
    </article>
    <p v-else class="bank-meta">暂无可练习的题目。</p>
    <details class="question-index">
      <summary>答题卡 <span class="bank-meta">{{ visibleQuestions.length }} 题</span></summary>
      <div class="question-grid">
        <button v-for="question in visibleQuestions" :key="question.id" type="button"
          :class="{ correct: status(question) === '正确', wrong: status(question) === '错误', current: question.id === current?.id }"
          :aria-current="question.id === current?.id ? 'step' : undefined"
          :aria-label="`第 ${question.id} 题，${status(question)}`" @click="goTo(question.id)">
          {{ question.id }}<small>{{ status(question) }}</small>
        </button>
      </div>
    </details>
    <ConfirmDialog :visible="pendingRemoval !== null" title="从错题库移除" message="确定移除这道错题吗？其重点标记会清除，题目累计答题次数和当前练习进度保留。" confirm-text="确认移除" @cancel="pendingRemoval = null" @confirm="removeCurrent" />
    <ConfirmDialog :visible="showReset" title="重新开始练习" message="将备份并清空本轮答案，使用当前题目版本开始新一轮。历史累计次数不变。" confirm-text="重新开始" @cancel="showReset = false" @confirm="restart" />
  </section>
</template>

<style scoped>
.question-bank { max-width: 1000px; margin: 0 auto; padding: 24px; background: #fff; }
.bank-header, .bank-actions, .bank-stats, .question-heading, .question-navigation { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.bank-header h2 { margin: 0 0 8px; font-size: 20px; color: var(--gray-800); overflow-wrap: anywhere; }
.bank-meta { color: var(--gray-500); font-size: 13px; }
.bank-overview { min-width: 0; max-width: 100%; }
.question-labels { display: flex; align-items: center; flex-wrap: wrap; gap: 12px; }
.bank-header { margin-bottom: 12px; }
.bank-stats { justify-content: flex-start; gap: 8px 24px; margin: 0; font-variant-numeric: tabular-nums; }
.bank-stats > span { white-space: nowrap; }
progress { display: block; width: 100%; height: 5px; accent-color: var(--primary-500); }
.practice-question { padding-top: 28px; }
.practice-question h3 { font-size: 22px; font-weight: 500; line-height: 1.7; margin: 22px 0; overflow-wrap: anywhere; }
.answer-options { display: grid; gap: 12px; }
.retain-action { display: flex; flex-wrap: wrap; gap: 12px; justify-content: flex-end; margin-bottom: 16px; }
.question-diagram { display: block; width: 100%; max-width: 640px; height: auto; margin: 16px 0; }
.practice-question h3 { white-space: pre-line; }
.diagram-scroll { max-width: 100%; overflow-x: auto; margin: 16px 0; }
.entity-diagram { display: block; width: 100%; min-width: 650px; max-width: 850px; height: auto; }
.process-diagram { display: flex; align-items: center; gap: 28px; padding: 0; margin: 24px 0; list-style: none; }
.process-diagram li { flex: 1; position: relative; padding: 12px 4px; border-block: 2px solid var(--gray-400, #9ca3af); text-align: center; }
.process-diagram li:not(:last-child)::after { content: '\2192'; position: absolute; right: -24px; top: 50%; transform: translateY(-50%); }
@media (max-width: 600px) {
  .process-diagram { flex-direction: column; align-items: stretch; gap: 24px; }
  .process-diagram li:not(:last-child)::after { content: '\2193'; right: 50%; top: auto; bottom: -24px; transform: translateX(50%); }
}
.answer-option { display: flex; align-items: center; gap: 16px; width: 100%; min-height: 74px; padding: 14px 16px; border: 1px solid var(--gray-200); border-radius: 6px; background: #fff; color: var(--gray-800); text-align: left; font: inherit; cursor: pointer; }
.answer-option:hover:not(:disabled) { background: var(--primary-50); border-color: var(--primary-500); }
.question-bank .answer-option:disabled { opacity: 1; cursor: default; }
.option-letter { display: grid; place-items: center; flex: 0 0 40px; height: 40px; border: 1px solid var(--gray-300); border-radius: 50%; font-size: 18px; }
.option-text { flex: 1; min-width: 0; overflow-wrap: anywhere; font-size: 17px; line-height: 1.65; }
.option-result { font-size: 12px; flex-shrink: 0; }
.correct { background: #effbf4; border-color: #72c99a; color: #157344; }
.wrong { background: #fff3f3; border-color: #ee9999; color: #bf3030; }
.correct .option-letter { background: #16864d; border-color: #16864d; color: #fff; }
.wrong .option-letter { background: #d63737; border-color: #d63737; color: #fff; }
.correct-text { color: #157344; }
.wrong-text, .storage-error { color: #bf3030; }
.answer-result { margin-top: 26px; padding: 20px 0; border-top: 5px solid var(--gray-100); }
.answer-result h4 { margin: 0 0 14px; font-size: 18px; }
.answer-result p { line-height: 1.8; margin: 8px 0; overflow-wrap: anywhere; }
.your-answer { display: inline-block; margin-left: 28px; }
.explanation { color: var(--gray-600); }
.explanation h5 { margin: 18px 0 8px; font-size: 16px; color: var(--gray-800); }
.explanation strong { color: var(--gray-800); }
.question-navigation { margin-top: 24px; }
.completion { padding: 16px 0; color: #157344; }
.question-index { border-top: 1px solid var(--gray-200); margin-top: 28px; padding-top: 20px; }
.question-index summary { cursor: pointer; font-weight: 600; }
.question-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(58px, 1fr)); gap: 10px; margin-top: 16px; }
.question-grid button { min-height: 56px; border: 1px solid var(--gray-300); border-radius: 4px; font: inherit; cursor: pointer; }
.question-grid small { display: block; margin-top: 4px; font-size: 11px; }
.question-grid .current { outline: 2px solid var(--primary-500); outline-offset: 2px; }
@media (max-width: 600px) {
  .question-bank { padding: 16px 12px; }
  .bank-stats { gap: 12px; font-size: 12px; }
  .practice-question h3 { font-size: 18px; }
  .answer-option { gap: 10px; padding: 12px 10px; flex-wrap: wrap; }
  .option-text { font-size: 15px; }
  .option-result { width: 100%; padding-left: 50px; }
  .bank-actions { gap: 8px; }
}
</style>
