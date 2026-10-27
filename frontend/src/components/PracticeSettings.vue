<script setup lang="ts">
import { computed, ref } from 'vue'
import { useWrongQuestionsStore } from '@/stores/wrongQuestions'
import { useAuthStore } from '@/stores/auth'
import { arrangePractice, sessionKey, sourceAnswers } from '@/utils/questionSession'
import type { PracticeFilter, PracticeOrder } from '@/utils/questionSession'
import type { QuestionBank } from '@/types/questionBank'
const props = defineProps<{ banks: QuestionBank[]; sessionId?: string; initialBankId?: string }>()
const emit = defineEmits<{ start: [bank: QuestionBank]; cancel: [] }>()
const store = useWrongQuestionsStore()
const auth = useAuthStore()
const chosen = ref(props.initialBankId ? [props.initialBankId] : props.banks.map(bank => bank.id))
const filter = ref<PracticeFilter>('all')
const order = ref<PracticeOrder>('original')
const error = ref('')
const available = computed(() => {
  error.value = ''
  try {
    const counts = { ...store.attempts }
    if (auth.user) for (const bank of props.banks) {
      const old = sourceAnswers(localStorage.getItem(sessionKey(bank.id, auth.user.id)), bank)
      for (const question of old) {
        const key = JSON.stringify([bank.id, question.questionId])
        if (!counts[key] || counts[key]!.correctCount + counts[key]!.wrongCount === 0) counts[key] = { correctCount: 1, wrongCount: 0 }
      }
    }
    return arrangePractice(props.banks.filter(bank => chosen.value.includes(bank.id)), filter.value, 'original', counts, store.items)
  } catch { error.value = '历史记录读取失败，无法安全筛选。'; return [] }
})
function start(): void {
  if (!available.value.length) return
  const id = props.sessionId ?? (chosen.value.length === 1 ? chosen.value[0]! : 'mixed-practice')
  const name = props.banks.find(bank => bank.id === id)?.name ?? '跨试卷练习'
  const questions = arrangePractice([{ id, name, questions: available.value }], 'all', order.value, store.attempts, store.items)
  emit('start', { id, name, questions })
}
</script>
<template>
  <section class="practice-settings" aria-label="练习设置">
    <h3>练习设置</h3>
    <fieldset><legend>试卷范围</legend>
      <label><input type="checkbox" :checked="chosen.length === banks.length" :indeterminate="chosen.length > 0 && chosen.length < banks.length" @change="chosen = chosen.length === banks.length ? [] : banks.map(bank => bank.id)" /> 全部试卷</label>
      <label v-for="bank in banks" :key="bank.id"><input v-model="chosen" type="checkbox" :value="bank.id" /> {{ bank.name }}</label>
    </fieldset>
    <div class="settings-options">
      <label>题目范围 <select v-model="filter" class="ui-control"><option value="all">全部题目</option><option value="unanswered">从未作答</option><option value="wrong">错题库收录</option><option value="important">重点题目</option></select></label>
      <label>排列方式 <select v-model="order" class="ui-control"><option value="original">原题顺序</option><option value="random">随机顺序</option><option value="wrong-count">累计答错次数降序</option></select></label>
      <span>共 {{ available.length }} 题</span>
      <button type="button" class="ui-button ui-button-primary" :disabled="!available.length" @click="start">开始新一轮</button>
      <button type="button" class="ui-button" @click="emit('cancel')">取消</button>
    </div>
    <p v-if="error" role="alert">{{ error }}</p>
  </section>
</template>
<style scoped>
.practice-settings { border-bottom: 1px solid var(--gray-200); padding: 12px 0 24px; margin-bottom: 24px; }
fieldset { border: 0; padding: 0; display: flex; flex-wrap: wrap; gap: 12px 20px; }
legend { margin-bottom: 12px; }
label { display: flex; align-items: center; gap: 8px; }
.settings-options { display: flex; flex-wrap: wrap; gap: 16px; align-items: center; margin-top: 20px; }
select { max-width: 220px; }
</style>
