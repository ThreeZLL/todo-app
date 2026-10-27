<script setup lang="ts">
import { nextTick, onBeforeUnmount, ref, watch } from 'vue'
import * as api from '@/api/reception'
import type { ReceptionPage } from '@/types/reception'

const props = defineProps<{ claimId: number; pages: ReceptionPage[]; selectedId: number; zoom: number; busy: boolean }>()
const emit = defineEmits<{ select: [id: number] }>()
const viewport = ref<HTMLElement | null>(null)
const urls = ref<Record<number, string>>({})
const failures = ref<Record<number, string>>({})
let generation = 0
let pendingId: number | null = null
let timer: ReturnType<typeof setTimeout> | undefined
let programmatic = false

function release(): void {
  Object.values(urls.value).forEach(url => URL.revokeObjectURL(url))
  urls.value = {}; failures.value = {}
}
async function loadPage(id: number, token: number): Promise<void> {
  try {
    const blob = await api.image(props.claimId, id)
    if (token !== generation) return
    urls.value[id] = URL.createObjectURL(blob)
    delete failures.value[id]
  } catch (e) {
    if (token === generation) failures.value[id] = e instanceof Error ? e.message : '原件加载失败'
  }
}
/** 只移动原件容器，不滚动整个报销页面。 */
function restore(): void {
  pendingId = null
  const box = viewport.value
  const target = box?.querySelector<HTMLElement>(`[data-page-id="${props.selectedId}"]`)
  if (!box || !target) return
  programmatic = true
  box.scrollTop += target.getBoundingClientRect().top - box.getBoundingClientRect().top
  requestAnimationFrame(() => { programmatic = false })
}
function onScroll(): void {
  if (programmatic || props.busy || pendingId !== null) return
  clearTimeout(timer)
  timer = setTimeout(() => {
    const box = viewport.value
    if (!box || props.busy || pendingId !== null) return
    const line = box.getBoundingClientRect().top + Math.min(box.clientHeight * .35, 220)
    const sheets = Array.from(box.querySelectorAll<HTMLElement>('[data-page-id]'))
    const target = box.scrollTop + box.clientHeight >= box.scrollHeight - 2
      ? sheets.at(-1)
      : sheets.find(sheet => sheet.getBoundingClientRect().bottom > line)
    const id = Number(target?.dataset.pageId)
    if (id && id !== props.selectedId) { pendingId = id; emit('select', id) }
  }, 180)
}
watch(() => props.selectedId, async id => {
  if (pendingId === id) { pendingId = null; return }
  await nextTick(); restore()
})
watch(() => `${props.claimId}:${props.pages.map(p => p.id).join(',')}`, async () => {
  const token = ++generation
  clearTimeout(timer); pendingId = null; release()
  await nextTick(); restore()
  const queue = props.pages.map(p => p.id)
  // 限制原图并发，离开或更换事项后丢弃旧请求结果。
  await Promise.all([0, 1].map(async () => {
    while (queue.length && token === generation) {
      const id = queue.shift()
      if (id !== undefined) await loadPage(id, token)
    }
  }))
}, { immediate: true })
onBeforeUnmount(() => { generation++; clearTimeout(timer); release() })
defineExpose({ restore })
</script>

<template>
  <div class="application-preview">
    <div ref="viewport" class="continuous-pages" tabindex="0" aria-label="申请单原件连续翻页" @scroll="onScroll">
      <figure v-for="sheet in pages" :key="sheet.id" :data-page-id="sheet.id" :class="{ selected: sheet.id === selectedId }">
        <figcaption>{{ sheet.filename }} · 第{{ sheet.page_number }}页</figcaption>
        <img v-if="urls[sheet.id]" :src="urls[sheet.id]" :style="{ width: `${zoom}%` }" :alt="`申请单原件第${sheet.page_number}页`" />
        <div v-else class="placeholder"><template v-if="failures[sheet.id]"><p role="alert">{{ failures[sheet.id] }}</p><button type="button" class="ui-btn" @click="loadPage(sheet.id, generation)">重试加载原件</button></template><span v-else>正在加载第{{ sheet.page_number }}页…</span></div>
      </figure>
    </div>
  </div>
</template>

<style scoped>
.continuous-pages { height:72vh; overflow:auto; background:var(--gray-50); overflow-anchor:none; }
figure { margin:0 0 16px; border:1px solid var(--gray-200); background:white; }
figure.selected { border-color:var(--primary-600); }
figcaption { padding:8px; font-size:12px; overflow-wrap:anywhere; background:var(--gray-100); }
img { display:block; max-width:none; } .placeholder { aspect-ratio:0.707; display:grid; align-content:center; justify-items:center; padding:12px; }
small { display:block; margin-top:8px; color:var(--gray-600); line-height:1.6; }
.continuous-pages:focus-visible { outline:2px solid var(--primary-600); outline-offset:2px; }
</style>
