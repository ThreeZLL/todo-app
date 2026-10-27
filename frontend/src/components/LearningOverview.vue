<script setup lang="ts">
import { computed } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { readSession, sessionKey, summarizeRound } from '@/utils/questionSession'
import { restoreProgress } from '@/utils/questionBank'
import type { LearningRound } from '@/utils/questionSession'
import type { QuestionBank } from '@/types/questionBank'
const props = defineProps<{ banks: QuestionBank[] }>()
const emit = defineEmits<{ close: [] }>()
const auth = useAuthStore()
const timeFormat = new Intl.DateTimeFormat('zh-CN', { year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false })
const records = computed(() => {
  const rows: (LearningRound & { key: string; current: boolean })[] = []
  const errors: string[] = []
  if (!auth.user) return { rows, errors }
  const banks = [...props.banks, ...['wrong-book', 'important-book'].map(id => ({ id, name: id === 'wrong-book' ? '错题库练习' : '重点题目练习', questions: [] }))]
  for (const bank of banks) {
    try {
      const raw = localStorage.getItem(sessionKey(bank.id, auth.user.id))
      if (!raw) continue
      const snapshot = readSession(raw)
      if (snapshot) {
        for (const round of snapshot.history ?? []) rows.push({ ...round, key: bank.id + ':' + round.id, current: false })
        rows.push({ ...summarizeRound(snapshot), key: bank.id + ':' + snapshot.sessionId, current: true })
      } else if (bank.questions.length) {
        const progress = restoreProgress(raw, bank.questions)
        const answered = bank.questions.filter(q => progress.answers[q.id])
        if (answered.length) rows.push({ id: bank.id, key: bank.id, name: bank.name, startedAt: '', total: bank.questions.length, answered: answered.length, correct: answered.filter(q => progress.answers[q.id] === q.answer).length, current: true })
      }
    } catch { errors.push(bank.name + '：记录读取失败') }
  }
  rows.sort((a, b) => (Date.parse(b.startedAt) || 0) - (Date.parse(a.startedAt) || 0))
  return { rows, errors }
})
</script>
<template>
  <section class="learning-overview" aria-label="学习统计">
    <header><h2>学习统计</h2><button type="button" class="ui-button" @click="emit('close')">返回题库</button></header>
    <p v-for="error in records.errors" :key="error" role="alert">{{ error }}</p>
    <div class="statistics-table"><table><thead><tr><th>题库</th><th>本轮开始时间</th><th>本轮已答</th><th>本轮答对 / 答错</th><th>正确率</th><th>状态</th></tr></thead>
      <tbody><tr v-for="row in records.rows" :key="row.key">
        <th>{{ row.name }}</th>
        <td><time v-if="row.startedAt" :datetime="row.startedAt">{{ timeFormat.format(new Date(row.startedAt)) }}</time><span v-else>暂无记录</span></td>
        <td>{{ row.answered }}/{{ row.total }}</td><td>{{ row.correct }} / {{ row.answered - row.correct }}</td>
        <td>{{ row.answered ? Math.round(row.correct / row.answered * 100) + '%' : '-' }}</td>
        <td>{{ row.answered === row.total ? '已完成' : !row.current ? '已结束（未完成）' : row.answered ? '进行中' : '尚未作答' }}</td>
      </tr></tbody>
    </table></div>
    <p v-if="!records.rows.length && !records.errors.length" class="ui-meta">暂无学习记录</p>
  </section>
</template>
<style scoped>
header { display: flex; justify-content: space-between; align-items: center; gap: 16px; flex-wrap: wrap; }
.statistics-table { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; font-size: 14px; }
th, td { text-align: left; padding: 16px 12px; border-bottom: 1px solid var(--gray-200); white-space: nowrap; }
</style>
