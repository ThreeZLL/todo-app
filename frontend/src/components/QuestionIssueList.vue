<script setup lang="ts">
import { computed, ref } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { issuesKey, readIssues, resolveIssue } from '@/utils/questionIssues'
import type { QuestionIssue } from '@/utils/questionIssues'
const emit = defineEmits<{ close: []; edit: [bankId: string, questionId: number] }>()
const auth = useAuthStore()
const items = ref<QuestionIssue[]>([]), error = ref(''), filter = ref('pending'), search = ref('')
function refresh(): void {
  try { items.value = auth.user ? readIssues(localStorage.getItem(issuesKey(auth.user.id))) : [] }
  catch { error.value = '问题记录读取失败。' }
}
refresh()
const visible = computed(() => items.value.filter(item => (filter.value === 'all' || !item.resolved) && `${item.bankName} ${item.title} ${item.note}`.toLowerCase().includes(search.value.trim().toLowerCase())))
function resolve(item: QuestionIssue): void {
  try { if (auth.user) resolveIssue(auth.user.id, item.id, !item.resolved); refresh() }
  catch { error.value = '保存失败，请检查浏览器存储。' }
}
</script>
<template>
  <section aria-label="题目问题记录"><header><h2>题目问题记录（本地）</h2><button type="button" class="ui-button" @click="emit('close')">返回题库</button></header>
    <div class="issue-filters"><input v-model="search" class="ui-control" aria-label="搜索问题记录" placeholder="搜索题目或备注" /><select v-model="filter" class="ui-control" aria-label="问题状态"><option value="pending">待处理</option><option value="all">全部记录</option></select></div>
    <p v-if="error" role="alert">{{ error }}</p><p v-if="!visible.length" class="ui-meta">暂无符合条件的问题记录</p>
    <ul><li v-for="item in visible" :key="item.id"><span class="ui-meta">{{ item.bankName }} · 第 {{ item.questionId }} 题 · {{ item.kind }} · {{ item.resolved ? '已处理' : '待处理' }}</span><h3>{{ item.title }}</h3><p>{{ item.note }}</p><div class="issue-actions"><button type="button" class="ui-button" @click="emit('edit', item.bankId, item.questionId)">管理此题</button><button type="button" class="ui-button" @click="resolve(item)">{{ item.resolved ? '重新打开' : '标为已处理' }}</button></div></li></ul>
  </section>
</template>
<style scoped>
header, .issue-filters, .issue-actions { display: flex; align-items: center; flex-wrap: wrap; gap: 12px; }
header { justify-content: space-between; }
.issue-filters input { max-width: 480px; }.issue-filters select { width: 160px; }
ul { list-style: none; padding: 0; } li { padding: 20px 0; border-bottom: 1px solid var(--gray-200); overflow-wrap: anywhere; }
h3 { font-size: 16px; } p { white-space: pre-wrap; }
</style>
