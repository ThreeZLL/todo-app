<script setup lang="ts">
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import type { Reception, AIReviewJob } from '@/types/reception'
import * as api from '@/api/reception'
const props = defineProps<{ claim: Reception; editable: boolean; disabled: boolean }>()
const emit = defineEmits<{ ready: [value: Reception]; running: [value: boolean] }>()
const job = ref<AIReviewJob | null>(null)
const error = ref('')
const submitting = ref(false)
const help = ref<HTMLDialogElement | null>(null)
let disposed = false
let timer: ReturnType<typeof setTimeout> | undefined
const active = computed(() => submitting.value || !!job.value && ['queued', 'running', 'validating'].includes(job.value.status))
const labels: Record<AIReviewJob['status'], string> = { queued: '等待中', running: 'AI复审中', validating: '正在校验依据', completed: '本次任务已完成', incomplete: '复审未完整覆盖，请查看限制说明', failed: '复审失败，可重试', stale: '本次输入已变化，请重新复审' }
const errors: Record<string, string> = { AI_REVIEW_UNCONFIGURED: 'AI复审服务尚未配置，请联系管理员', AI_REVIEW_INTERRUPTED: '服务中断或任务超时，请重试', AI_REVIEW_INVALID_RESULT: '模型返回的格式或证据未通过校验，请重试', AI_REVIEW_PROVIDER_FAILED: '模型服务调用失败，请重试' }
function schedule(): void { if (!disposed) timer = setTimeout(() => { void poll() }, 2000) }
async function poll(): Promise<void> {
  if (!job.value || disposed) return
  try {
    const value = await api.aiJob(props.claim.id, job.value.id)
    if (disposed) return
    job.value = value
    if (['queued', 'running', 'validating'].includes(value.status)) { schedule(); return }
    emit('running', false)
    if (value.audit_id) emit('ready', await api.get(props.claim.id))
  } catch (e) {
    if (disposed) return
    error.value = e instanceof Error ? e.message : '任务状态读取失败'
    schedule()
  }
}
async function start(): Promise<void> {
  if (!props.editable || props.disabled || active.value) return
  submitting.value = true; error.value = ''; job.value = null
  try {
    job.value = await api.startAIReview(props.claim.id, props.claim.version, !!props.claim.audits.some(a => a.scope === 'ai_recheck'))
    emit('running', ['queued', 'running', 'validating'].includes(job.value.status))
    await poll()
  } catch (e) { error.value = e instanceof Error ? e.message : '无法启动AI复审' }
  finally { submitting.value = false }
}
onMounted(async () => {
  try {
    const value = await api.latestAIJob(props.claim.id)
    if (disposed) return
    job.value = value
    if (active.value) { emit('running', true); await poll() }
  } catch (e) { if (!disposed) error.value = e instanceof Error ? e.message : '任务读取失败' }
})
onBeforeUnmount(() => { disposed = true; clearTimeout(timer); emit('running', false) })
defineExpose({ start })
</script>
<template>
  <div class="ai-controls">
    <div class="actions">
      <button v-if="editable" type="button" class="ui-btn ui-btn-primary" :disabled="disabled || active" @click="start">{{ claim.audits.some(a => a.scope === 'ai_recheck') ? '重新 AI 复审' : '开始 AI 复审' }}</button>
      <button type="button" class="ui-btn" aria-label="查看AI复审规则" title="查看AI复审规则" @click="help?.showModal()">❓</button>
      <span v-if="job" role="status" aria-live="polite">{{ labels[job.status] }}</span>
    </div>
    <p v-if="job?.error_code" role="alert">{{ errors[job.error_code] || '材料或审核依据已变化，请完成对应单项审核后重试' }}</p>
    <p v-if="error" role="alert">{{ error }}</p>
    <p v-if="!job && !error && !active && !claim.audits.some(a => a.scope === 'ai_recheck')">前四类材料审核完成后，点击“开始 AI 复审”。</p>
    <Teleport to="body"><dialog ref="help" class="ai-help" aria-label="AI复审规则">
      <header><strong>AI复审规则</strong><button type="button" class="ui-btn" @click="help?.close()">关闭</button></header>
      <ol>
        <li>四类单项审核完成后，仅发送申请单基础信息及申请酒水明细、发票五项信息、菜单基础信息及五项菜品明细、领用单信息及已匹配酒水库售价和容量。</li>
        <li>同时发送四类审核规则，以及单项发现的问题、待核实事项；不发送原始识别文字、人员名单、审批记录、人工说明、通过项或完整词库。</li>
        <li>AI根据上述结构化数据再次复审，返回问题名称、涉及材料／项目、具体事实、疑点原因、建议核实事项。清单之外的检查沿用单项结果。</li>
        <li>已有问题合并补充，单项问题继续保留；依据不足时提示核实。</li>
        <li>材料、说明或审核依据变化后需重新复审。调用或证据校验失败表示复审未完成。</li>
        <li>未发现新增疑点不等于报销审批通过；所有需处理事项仍须人工处理。</li>
      </ol>
    </dialog></Teleport>
  </div>
</template>
<style scoped>
.actions,header { display:flex; align-items:center; gap:12px; flex-wrap:wrap; }
.ai-help { max-width:700px; width:calc(100vw - 48px); border:1px solid var(--gray-200); border-radius:12px; padding:20px; color:var(--gray-800); }
.ai-help::backdrop { background:rgb(0 0 0 / 40%); } header { justify-content:space-between; } li { margin:12px 0; line-height:1.7; }
</style>
