<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { usePythonLearningStore } from '@/stores/pythonLearning'
import type { LearningLevel } from '@/types/pythonLearning'

const store = usePythonLearningStore()
const selectedLevelId = ref('')
const answerText = ref('')
const selectedOption = ref('')
const selectedOrder = ref<string[]>([])
const feedback = ref<{ ok: boolean; message: string } | null>(null)
const levelStartedAt = ref(Date.now())

const selectedLevel = computed(() => {
  return store.levels.find((level) => level.id === selectedLevelId.value) ?? store.currentLevel
})

const answeredValue = computed(() => {
  const level = selectedLevel.value
  if (!level) return ''
  if (level.question.type === 'choice' || level.question.type === 'debug') return selectedOption.value
  if (level.question.type === 'order') return selectedOrder.value.join('\n')
  return answerText.value
})

const promptLabel = computed(() => {
  const type = selectedLevel.value?.question.type
  if (type === 'choice') return '单选题'
  if (type === 'output') return '预测输出'
  if (type === 'fill_blank') return '代码填空'
  if (type === 'order') return '代码排序'
  if (type === 'debug') return '调试题'
  return '完成函数'
})

function resetAnswer(level?: LearningLevel): void {
  answerText.value = ''
  selectedOption.value = ''
  selectedOrder.value = [...(level?.question.options ?? [])]
  feedback.value = null
  levelStartedAt.value = Date.now()
}

function selectLevel(level: LearningLevel): void {
  if (level.status === 'locked') return
  selectedLevelId.value = level.id
  resetAnswer(level)
}

function normalize(value: string): string {
  return value.trim().replace(/\r\n/g, '\n').replace(/\s+/g, ' ')
}

function judgeAnswer(level: LearningLevel): boolean {
  const expected = level.question.answer
  if (Array.isArray(expected)) {
    return selectedOrder.value.length === expected.length
      && selectedOrder.value.every((item, index) => item === expected[index])
  }
  if (level.question.type === 'function') {
    return normalize(answerText.value).includes(normalize(expected))
  }
  return normalize(answeredValue.value) === normalize(expected)
}

function moveOrderItem(index: number, direction: -1 | 1): void {
  const targetIndex = index + direction
  if (targetIndex < 0 || targetIndex >= selectedOrder.value.length) return
  const next = [...selectedOrder.value]
  const current = next[index]
  const target = next[targetIndex]
  if (current === undefined || target === undefined) return
  next[index] = target
  next[targetIndex] = current
  selectedOrder.value = next
}

async function submitAnswer(): Promise<void> {
  const level = selectedLevel.value
  if (!level || !answeredValue.value.trim()) return
  const ok = judgeAnswer(level)
  const duration = Math.max(1, Math.round((Date.now() - levelStartedAt.value) / 1000))
  try {
    await store.submitAttempt({
      level_id: level.id,
      submitted_answer: answeredValue.value,
      is_correct: ok,
      score: ok ? 100 : 0,
      duration_seconds: duration,
    })
    feedback.value = {
      ok,
      message: ok ? `通关成功，获得 ${level.xp} XP。` : '还差一点，先看解析再试一次。',
    }
    if (ok) {
      selectedLevelId.value = store.progress?.current_level_id ?? level.id
      resetAnswer(selectedLevel.value)
      feedback.value = { ok: true, message: `通关成功，获得 ${level.xp} XP。` }
    }
  } catch (e) {
    feedback.value = {
      ok: false,
      message: e instanceof Error ? `提交失败：${e.message}` : '提交失败，请稍后再试。',
    }
  }
}

watch(
  () => store.currentLevel?.id,
  (levelId) => {
    if (!selectedLevelId.value && levelId) {
      selectedLevelId.value = levelId
      resetAnswer(store.currentLevel)
    }
  },
)

onMounted(async () => {
  await store.loadRoadmap()
  if (store.currentLevel) {
    selectedLevelId.value = store.currentLevel.id
    resetAnswer(store.currentLevel)
  }
})
</script>

<template>
  <section class="python-learning">
    <div v-if="store.loading" class="learning-state">正在加载 Python 学习路线...</div>
    <div v-else-if="store.error" class="learning-state error">{{ store.error }}</div>
    <template v-else>
      <header class="learning-header">
        <div>
          <p class="learning-kicker">Python Quest</p>
          <h2>Python 编程从入门到实践：基础知识</h2>
          <p>按第 3 版第一部分知识顺序重写原创课程：11 章、约 90 个小关卡，先学教程和示例，再做闯关练习。</p>
        </div>
        <div class="learning-stats">
          <div><strong>{{ store.completedCount }}/{{ store.totalLevels }}</strong><span>已通关</span></div>
          <div><strong>{{ store.progress?.total_xp ?? 0 }}</strong><span>XP</span></div>
          <div><strong>{{ store.progress?.streak_days ?? 0 }}</strong><span>连续天数</span></div>
        </div>
      </header>

      <div class="learning-progress">
        <span :style="{ width: `${store.completionRate}%` }"></span>
      </div>

      <div class="learning-grid">
        <aside class="roadmap-panel">
          <div v-for="chapter in store.chapters" :key="chapter.id" class="chapter-block">
            <div class="chapter-title">
              <span>第 {{ chapter.week }} 章</span>
              <h3>{{ chapter.title }}</h3>
              <p>{{ chapter.description }}</p>
            </div>
            <button
              v-for="level in chapter.levels"
              :key="level.id"
              class="level-node"
              :class="[level.status, { selected: selectedLevel?.id === level.id }]"
              type="button"
              :disabled="level.status === 'locked'"
              @click="selectLevel(level)"
            >
              <span class="level-index">{{ level.order }}</span>
              <span class="level-copy">
                <strong>{{ level.title }}</strong>
                <small>{{ level.summary }}</small>
              </span>
              <span class="level-xp">{{ level.xp }} XP</span>
            </button>
          </div>
        </aside>

        <main v-if="selectedLevel" class="level-stage">
          <article class="lesson-panel">
            <div class="level-meta">
              <span>教程</span>
              <span>{{ selectedLevel.xp }} XP</span>
            </div>
            <h3>{{ selectedLevel.title }}</h3>
            <section v-if="selectedLevel.objectives.length" class="objective-section">
              <h4>学习目标</h4>
              <ul>
                <li v-for="objective in selectedLevel.objectives" :key="objective">{{ objective }}</li>
              </ul>
            </section>

            <section class="lesson-section">
              <h4>教程</h4>
              <p class="tutorial-text">{{ selectedLevel.tutorial }}</p>
            </section>

            <section class="example-section">
              <h4>示例</h4>
              <div v-for="example in selectedLevel.examples" :key="example.title" class="example-card">
                <strong>{{ example.title }}</strong>
                <pre class="code-block"><code>{{ example.code }}</code></pre>
                <p>{{ example.explanation }}</p>
              </div>
            </section>

            <section v-if="selectedLevel.pitfalls.length" class="pitfall-section">
              <h4>常见坑</h4>
              <ul>
                <li v-for="pitfall in selectedLevel.pitfalls" :key="pitfall">{{ pitfall }}</li>
              </ul>
            </section>
          </article>

          <aside class="challenge-panel">
            <div class="level-meta">
              <span>{{ promptLabel }}</span>
              <span>练习</span>
            </div>
            <h3>{{ selectedLevel.question.prompt }}</h3>
            <pre v-if="selectedLevel.question.code" class="code-block"><code>{{ selectedLevel.question.code }}</code></pre>

            <div v-if="['choice', 'debug'].includes(selectedLevel.question.type)" class="option-list">
              <label v-for="option in selectedLevel.question.options" :key="option" class="option-item">
                <input v-model="selectedOption" type="radio" name="learning-option" :value="option" />
                <span>{{ option }}</span>
              </label>
            </div>

            <div v-else-if="selectedLevel.question.type === 'order'" class="order-list">
              <div v-for="(line, index) in selectedOrder" :key="`${line}-${index}`" class="order-item">
                <code>{{ line }}</code>
                <div>
                  <button type="button" title="上移" @click="moveOrderItem(index, -1)">上移</button>
                  <button type="button" title="下移" @click="moveOrderItem(index, 1)">下移</button>
                </div>
              </div>
            </div>

            <textarea
              v-else
              v-model="answerText"
              class="answer-input"
              rows="6"
              placeholder="在这里输入你的答案"
            />

            <div v-if="selectedLevel.question.test_cases.length" class="test-list">
              <span v-for="testCase in selectedLevel.question.test_cases" :key="testCase">{{ testCase }}</span>
            </div>

            <div v-if="feedback" class="feedback" :class="{ ok: feedback?.ok }">
              <strong>{{ feedback?.ok ? '答对了' : '继续调试' }}</strong>
              <span>{{ feedback?.message }}</span>
              <p>{{ selectedLevel.question.explanation }}</p>
            </div>

            <button
              class="submit-learning"
              type="button"
              :disabled="store.submitting || !answeredValue.trim()"
              @click="submitAnswer"
            >
              {{ store.submitting ? '判题中...' : '提交答案' }}
            </button>
          </aside>
        </main>
      </div>
    </template>
  </section>
</template>

<style scoped>
.python-learning { display: flex; flex-direction: column; gap: 18px; }
.learning-header { display: flex; justify-content: space-between; gap: 20px; padding: 22px; border: 1px solid var(--gray-100); border-radius: var(--radius-md); background: #fff; }
.learning-kicker { margin: 0 0 4px; color: #0f766e; font-size: 12px; font-weight: 700; text-transform: uppercase; }
.learning-header h2 { margin: 0; color: var(--gray-800); font-size: 24px; }
.learning-header p { margin: 8px 0 0; color: var(--gray-500); }
.learning-stats { display: grid; grid-template-columns: repeat(3, minmax(82px, 1fr)); gap: 10px; min-width: 300px; }
.learning-stats div { display: flex; flex-direction: column; gap: 2px; padding: 12px; border: 1px solid var(--gray-100); border-radius: var(--radius-md); background: var(--gray-50); }
.learning-stats strong { color: var(--gray-800); font-size: 22px; }
.learning-stats span { color: var(--gray-500); font-size: 12px; }
.learning-progress { height: 10px; overflow: hidden; border-radius: 999px; background: var(--gray-100); }
.learning-progress span { display: block; height: 100%; border-radius: inherit; background: linear-gradient(90deg, #0f766e, var(--primary-500)); }
.learning-grid { display: grid; grid-template-columns: minmax(260px, 360px) minmax(0, 1fr); gap: 18px; align-items: start; }
.roadmap-panel, .lesson-panel, .challenge-panel { border: 1px solid var(--gray-100); border-radius: var(--radius-md); background: #fff; }
.roadmap-panel { display: flex; flex-direction: column; gap: 16px; padding: 16px; max-height: calc(100vh - 190px); overflow: auto; }
.chapter-title span { color: #0f766e; font-size: 12px; font-weight: 700; }
.chapter-title h3 { margin: 3px 0; color: var(--gray-800); font-size: 15px; }
.chapter-title p { margin: 0 0 10px; color: var(--gray-500); font-size: 13px; }
.level-node { display: grid; grid-template-columns: 32px minmax(0, 1fr) auto; gap: 10px; align-items: center; width: 100%; margin-top: 8px; padding: 10px; border: 1px solid var(--gray-200); border-radius: var(--radius-md); background: #fff; color: var(--gray-700); text-align: left; cursor: pointer; }
.level-node:disabled { cursor: not-allowed; opacity: 0.58; }
.level-node.current, .level-node.selected { border-color: var(--primary-300); background: var(--primary-50); }
.level-node.completed { border-color: #99f6e4; background: #f0fdfa; }
.level-index { display: inline-flex; align-items: center; justify-content: center; width: 30px; height: 30px; border-radius: 50%; background: var(--gray-100); font-weight: 700; }
.level-copy { min-width: 0; }
.level-copy strong, .level-copy small { display: block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.level-copy small, .level-xp { color: var(--gray-500); font-size: 12px; }
.level-stage { display: grid; grid-template-columns: minmax(0, 1fr) minmax(360px, 0.85fr); gap: 18px; align-items: start; }
.lesson-panel, .challenge-panel { padding: 20px; }
.level-meta { display: flex; justify-content: space-between; gap: 10px; color: #0f766e; font-size: 12px; font-weight: 700; }
.lesson-panel h3, .challenge-panel h3 { margin: 10px 0; color: var(--gray-800); font-size: 20px; }
.tutorial-text, .example-card p { color: var(--gray-600); line-height: 1.8; white-space: pre-wrap; }
.objective-section, .lesson-section, .example-section, .pitfall-section { margin-top: 18px; padding-top: 16px; border-top: 1px solid var(--gray-100); }
.objective-section h4, .lesson-section h4, .example-section h4, .pitfall-section h4 { margin: 0 0 12px; color: var(--gray-800); font-size: 16px; }
.objective-section ul, .pitfall-section ul { display: grid; gap: 8px; margin: 0; padding-left: 20px; color: var(--gray-600); line-height: 1.7; }
.example-card { margin-top: 12px; }
.example-card strong { color: var(--gray-700); }
.code-block { margin: 12px 0; padding: 14px; overflow-x: auto; border-radius: var(--radius-md); background: #111827; color: #e5e7eb; font-size: 13px; line-height: 1.7; }
.test-list { display: flex; flex-direction: column; gap: 6px; margin-top: 12px; }
.test-list span { padding: 8px 10px; border-radius: var(--radius-md); background: var(--gray-50); color: var(--gray-600); font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 12px; }
.option-list, .order-list { display: flex; flex-direction: column; gap: 10px; }
.option-item, .order-item { display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 11px 12px; border: 1px solid var(--gray-200); border-radius: var(--radius-md); color: var(--gray-700); background: var(--gray-50); }
.option-item { justify-content: flex-start; }
.order-item code { white-space: pre-wrap; }
.order-item button { min-width: 48px; height: 28px; border: 1px solid var(--gray-200); border-radius: var(--radius-sm); background: #fff; color: var(--gray-600); cursor: pointer; }
.answer-input { width: 100%; box-sizing: border-box; padding: 12px; border: 1px solid var(--gray-200); border-radius: var(--radius-md); color: var(--gray-700); font-family: ui-monospace, SFMono-Regular, Consolas, monospace; resize: vertical; }
.feedback { margin-top: 14px; padding: 12px; border: 1px solid #fecaca; border-radius: var(--radius-md); background: var(--danger-50); color: var(--danger-600); }
.feedback.ok { border-color: #99f6e4; background: #f0fdfa; color: #0f766e; }
.feedback strong, .feedback span, .feedback p { display: block; }
.feedback p { margin: 6px 0 0; color: var(--gray-600); }
.submit-learning { width: 100%; margin-top: 14px; padding: 12px 16px; border: none; border-radius: var(--radius-md); background: var(--primary-600); color: #fff; font-weight: 700; cursor: pointer; }
.submit-learning:disabled { cursor: not-allowed; opacity: 0.58; }
.learning-state { padding: 32px; border: 1px solid var(--gray-100); border-radius: var(--radius-md); background: #fff; color: var(--gray-500); text-align: center; }
.learning-state.error { color: var(--danger-600); }
@media (max-width: 1180px) { .learning-grid, .level-stage { grid-template-columns: 1fr; } .learning-header { flex-direction: column; } .learning-stats { min-width: 0; } .roadmap-panel { max-height: none; } }
@media (max-width: 640px) { .learning-stats { grid-template-columns: 1fr; } .level-node { grid-template-columns: 32px minmax(0, 1fr); } .level-xp { grid-column: 2; } }
</style>



