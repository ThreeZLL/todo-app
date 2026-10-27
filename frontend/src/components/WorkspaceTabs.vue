<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'
import type { PageName } from '@/router/pageRoutes'

const props = defineProps<{
  tabs: PageName[]
  active: PageName
  labels: Record<PageName, string>
}>()
const emit = defineEmits<{ activate: [page: PageName]; close: [page: PageName] }>()
const strip = ref<HTMLElement | null>(null)

watch(() => props.active, async () => {
  await nextTick()
  strip.value?.querySelector<HTMLElement>('[aria-selected="true"]')?.scrollIntoView({ block: 'nearest', inline: 'nearest' })
})

function onKeydown(event: KeyboardEvent): void {
  const index = props.tabs.indexOf(props.active)
  let next = index
  if (event.key === 'ArrowRight') next = (index + 1) % props.tabs.length
  else if (event.key === 'ArrowLeft') next = (index - 1 + props.tabs.length) % props.tabs.length
  else if (event.key === 'Home') next = 0
  else if (event.key === 'End') next = props.tabs.length - 1
  else return
  event.preventDefault()
  const page = props.tabs[next]
  if (page) emit('activate', page)
}
</script>

<template>
  <nav ref="strip" class="workspace-tabs" role="tablist" aria-label="已打开页面" @keydown="onKeydown">
    <div v-for="page in tabs" :key="page" class="workspace-tab" :class="{ active: page === active }" role="presentation">
      <button type="button" role="tab" class="workspace-tab-label" :aria-selected="page === active"
        :tabindex="page === active ? 0 : -1" :title="labels[page]" @click="emit('activate', page)">
        {{ page === 'todo' ? '首页' : labels[page] }}
      </button>
      <button v-if="page !== 'todo' && tabs.length > 1" type="button" class="workspace-tab-close"
        :aria-label="`关闭${labels[page]}`" :title="`关闭${labels[page]}`" @click="emit('close', page)">×</button>
    </div>
  </nav>
</template>

<style scoped>
.workspace-tabs { display: flex; flex: 0 0 auto; align-items: end; gap: 3px; min-height: 46px; padding: 8px 14px 0; box-sizing: border-box; overflow-x: auto; overscroll-behavior-inline: contain; background: #f1f3f7; border-bottom: 1px solid #e5e9f0; scrollbar-width: thin; }
.workspace-tab { display: flex; align-items: center; flex: 0 0 auto; max-width: 210px; height: 37px; border-radius: 7px 7px 0 0; color: #475569; }
.workspace-tab:hover { background: #e8edf4; }
.workspace-tab.active { background: #fff; color: #1e293b; font-weight: 600; box-shadow: 0 -1px 4px rgb(15 23 42 / 4%); }
.workspace-tab-label { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; padding: 0 8px 0 16px; height: 100%; border: 0; background: transparent; color: inherit; font: inherit; font-size: 13px; cursor: pointer; }
.workspace-tab-close { display: grid; place-items: center; flex: 0 0 auto; width: 25px; height: 25px; margin: 0 7px 0 0; border: 0; border-radius: 5px; background: transparent; color: #64748b; font-size: 17px; line-height: 1; cursor: pointer; }
.workspace-tab-close:hover { background: #e2e8f0; color: #0f172a; }
button:focus-visible { outline: 2px solid #3b82f6; outline-offset: -2px; }
@media (max-width: 640px) { .workspace-tabs { padding-left: 8px; padding-right: 8px; } .workspace-tab { max-width: 150px; } }
</style>
