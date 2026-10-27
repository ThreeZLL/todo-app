<script setup lang="ts">
import { questionStorage as localStorage } from '@/utils/questionStorage'
import { computed, ref, watch } from 'vue'
import { useAuthStore } from '@/stores/auth'

const copying = ref(false)
const message = ref('')
const prompt = `你是题库整理助手。请将我提供的题目截图识别、整理为可直接导入题库系统的纯文本，并为每题编写答案简析。

一、识别规则
1. 按截图发送顺序整理题目，从 1 开始连续编号；同一道题跨多张截图时合并，完全重复的题目只保留一次。
2. 完整保留题干和选项原意，尤其注意“不正确”“不属于”“最主要”等限定词。只修复明显的识别错误和断行，不擅自改题。
3. 截图明确标注“正确答案”时，以它为准。不要将“你的答案”、用户勾选项或红色错误选项当成正确答案。
4. 没有标注答案时，只有能可靠判断才填写，并在解析末尾注明“注意：截图未提供标准答案，此答案为推断。”
5. 标准答案存在争议时，保留截图答案，在解析中解释争议，不强行编造支持理由。
6. 无法辨认、题干或选项缺失、答案不能确定时，先向我指出对应截图和缺失内容，等待补充，不输出可导入正文，也不要用占位符凑数。
7. 当前系统只支持 A、B、C、D 四个选项的单选题。发现多选题、判断题或其他选项数量的题目时，先提醒我，不擅自转换。
8. 涉及图表且无法仅靠文字完整表达时，先提醒我当前纯文本导入无法保留图片，不省略关键图示后直接输出。

二、答案简析
每题必须包含：
原因：说明为什么选择该答案，紧扣题干。
A项：说明该选项正确或错误的原因。
B项：说明该选项正确或错误的原因。
C项：说明该选项正确或错误的原因。
D项：说明该选项正确或错误的原因。
记忆要点：用一句话概括考点。
注意：仅在答案推断、题目歧义或标准答案有争议时添加。

对于“不属于”“不正确”等反向题，要明确区分“选项表述是否正确”和“是否符合本题要求”。解析简洁准确，不虚构教材页码、标准条款或出处。

三、严格输出格式
所有题目均确认完整后，只输出可导入的题目正文：
- 不输出前言、总结、题库名称、Markdown代码围栏、表格、加粗符号或分隔线。
- 每题以“数字、题干”开头。
- 四个选项分别以“A.”“B.”“C.”“D.”开头，各占一行。
- “正确答案：”后只能写一个大写字母 A、B、C 或 D。
- 解析必须从“答案解析：”开始。
- 解析内部禁止以“1、”“1.”等数字编号开头，避免被系统误识别成新题。
- 题目之间空一行。
- 输出前检查：题号连续无重复、四个选项齐全、答案字母有效、解析与答案一致、无遗漏截图。

格式示例：

1、数据质量管理的核心目标是？
A.让所有数据达到100%完美
B.确保数据适用于其预期的业务用途
C.统一所有数据的格式
D.消除所有数据冗余
正确答案：B
答案解析：
原因：数据质量以满足预期业务用途为核心，应结合具体使用场景和要求进行评价。
A项：不要求所有数据在所有场景下都达到绝对完美。
B项：符合数据质量“适合使用”的核心目标。
C项：统一格式是可能采用的措施，不是核心目标。
D项：冗余不一定都是问题，应结合业务需要判断。
记忆要点：数据质量的核心是适用，而非绝对完美。`

const auth = useAuthStore()
const savedPrompt = ref(prompt)
const draft = ref(prompt)
const loadFailed = ref(false)
const storageKey = computed(() => auth.user ? `question-import-prompt:v1:user:${auth.user.id}` : null)
const dirty = computed(() => draft.value !== savedPrompt.value)
let lastRaw: string | null = null

watch(storageKey, key => {
  savedPrompt.value = prompt
  draft.value = prompt
  message.value = ''
  loadFailed.value = false
  lastRaw = null
  if (!key) return
  try {
    lastRaw = localStorage.getItem(key)
    if (lastRaw !== null) {
      const value: unknown = JSON.parse(lastRaw)
      if (!value || typeof value !== 'object' || !('version' in value) || value.version !== 1
        || !('text' in value) || typeof value.text !== 'string' || !value.text.trim() || value.text.length > 20000) throw new Error('提示词格式无效')
      savedPrompt.value = value.text
      draft.value = value.text
    }
  } catch (cause) {
    console.warn('[Question bank] Prompt restore failed', cause)
    loadFailed.value = true
    message.value = '提示词读取失败，原记录已保留，请刷新重试。'
  }
}, { immediate: true, flush: 'sync' })

function savePrompt(): void {
  if (!storageKey.value || loadFailed.value) return
  if (!draft.value.trim() || draft.value.length > 20000) {
    message.value = '提示词不能为空，且不能超过 20000 字。'
    return
  }
  try {
    if (localStorage.getItem(storageKey.value) !== lastRaw) {
      message.value = '另一页面已修改提示词，请保留当前内容并刷新后重试。'
      return
    }
    const raw = JSON.stringify({ version: 1, text: draft.value })
    localStorage.setItem(storageKey.value, raw)
    lastRaw = raw
    savedPrompt.value = draft.value
    message.value = '提示词已保存'
  } catch (cause) {
    console.warn('[Question bank] Prompt save failed', cause)
    message.value = '保存失败，编辑内容已保留，请检查浏览器存储后重试。'
  }
}

function cancelEdit(): void {
  draft.value = savedPrompt.value
  message.value = '已取消修改'
}

async function copyPrompt(): Promise<void> {
  if (copying.value || dirty.value || loadFailed.value) return
  copying.value = true
  message.value = ''
  try {
    await navigator.clipboard.writeText(savedPrompt.value)
    message.value = '提示词已复制'
  } catch (cause) {
    console.warn('[Question bank] Prompt copy failed', cause)
    message.value = '复制失败，请展开提示词后手动复制。'
  } finally {
    copying.value = false
  }
}
</script>

<template>
  <section class="import-prompt" aria-label="截图整理提示词">
    <details>
      <summary>查看完整提示词</summary>
      <div class="prompt-actions">
        <button type="button" class="ui-button" :disabled="copying || dirty || loadFailed" @click="copyPrompt">{{ copying ? '复制中…' : '复制提示词' }}</button>
        <span v-if="message" role="status">{{ message }}</span>
      </div>
      <textarea v-model="draft" class="ui-control" aria-label="截图整理提示词全文" :readonly="loadFailed || !storageKey" maxlength="20000" rows="14"></textarea>
      <div class="prompt-actions">
        <button type="button" class="ui-button ui-button-primary" :disabled="!dirty || loadFailed || !storageKey" @click="savePrompt">保存提示词</button>
        <button type="button" class="ui-button" :disabled="!dirty" @click="cancelEdit">取消修改</button>
        <span v-if="dirty" class="ui-meta">未保存</span>
      </div>
    </details>
  </section>
</template>

<style scoped>
.import-prompt { min-width: 0; }
.prompt-actions > span { font-size: 13px; }
.prompt-actions { display: flex; align-items: center; flex-wrap: wrap; gap: 12px; margin-top: 12px; }
details { margin-top: 12px; }
summary { cursor: pointer; font-size: 13px; }
textarea { display: block; width: 100%; box-sizing: border-box; margin-top: 10px; resize: vertical; }
</style>
