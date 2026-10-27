<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useWrongQuestionsStore } from '@/stores/wrongQuestions'
import type { QuestionBank } from '@/types/questionBank'
const props = defineProps<{ banks: QuestionBank[] }>()
const emit = defineEmits<{ close: []; edit: [bankId: string, questionId: number] }>()
const store = useWrongQuestionsStore()
const query = ref(''), bankId = ref(''), importantOnly = ref(false), page = ref(1)
watch([query, bankId, importantOnly], () => { page.value = 1 })
const results = computed(() => {
  const term = query.value.trim().toLowerCase()
  const important = new Set(store.items.filter(item => item.important).map(item => item.key))
  return props.banks.filter(bank => !bankId.value || bank.id === bankId.value).flatMap(bank => bank.questions
    .filter(q => (!importantOnly.value || important.has(JSON.stringify([bank.id, q.id]))) && (!term || `${q.id} ${q.title} ${q.options.map(o => o.text).join(' ')} ${q.explanation}`.toLowerCase().includes(term)))
    .map(question => ({ bankId: bank.id, bankName: bank.name, question })))
})
const visible = computed(() => results.value.slice((page.value - 1) * 30, page.value * 30))
</script>
<template>
  <section class="question-search" aria-label="搜索题目"><header><h2>搜索题目</h2><button type="button" class="ui-button" @click="emit('close')">返回题库</button></header>
    <div class="search-controls"><input v-model="query" class="ui-control" aria-label="搜索全部题目" placeholder="题号、题干、选项或解析" /><select v-model="bankId" class="ui-control" aria-label="搜索题库范围"><option value="">全部题库</option><option v-for="bank in banks" :key="bank.id" :value="bank.id">{{ bank.name }}</option></select><label><input v-model="importantOnly" type="checkbox" /> 仅重点题</label></div>
    <p class="ui-meta">共 {{ results.length }} 题</p><p v-if="!results.length">没有匹配题目</p>
    <ul><li v-for="item in visible" :key="`${item.bankId}:${item.question.id}`"><div><span class="ui-meta">{{ item.bankName }} · 第 {{ item.question.id }} 题</span><p>{{ item.question.title }}</p></div><button type="button" class="ui-button" @click="emit('edit', item.bankId, item.question.id)">管理此题</button></li></ul>
    <nav aria-label="搜索分页"><button type="button" class="ui-button" :disabled="page === 1" @click="page--">上一页</button><span>{{ page }} / {{ Math.max(1, Math.ceil(results.length / 30)) }}</span><button type="button" class="ui-button" :disabled="page * 30 >= results.length" @click="page++">下一页</button></nav>
  </section>
</template>
<style scoped>
header, .search-controls, li, nav { display: flex; align-items: center; flex-wrap: wrap; gap: 12px; }
header, li, nav { justify-content: space-between; }
.search-controls > input { max-width: 400px; }.search-controls select { max-width: 320px; }
ul { list-style: none; padding: 0; } li { padding: 16px 0; border-bottom: 1px solid var(--gray-200); }
li > div { flex: 1; min-width: 180px; overflow-wrap: anywhere; } nav { margin-top: 20px; }
</style>
