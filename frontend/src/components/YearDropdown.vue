<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue'

const props = defineProps<{
  modelValue: number | null
  label: string
  years: number[]
  scrollToYear?: number
}>()

const emit = defineEmits<{
  'update:modelValue': [value: number | null]
  change: []
}>()

const root = ref<HTMLElement | null>(null)
const trigger = ref<HTMLButtonElement | null>(null)
const menu = ref<HTMLElement | null>(null)
const open = ref(false)

async function showMenu(): Promise<void> {
  open.value = true
  await nextTick()
  const scroll = menu.value?.querySelector<HTMLElement>('.year-scroll')
  const target = scroll?.querySelector<HTMLElement>(`[data-year="${props.scrollToYear ?? new Date().getFullYear()}"]`)
  if (scroll && target) scroll.scrollTop = target.offsetTop - scroll.offsetTop
}

function toggleMenu(): void {
  if (open.value) open.value = false
  else void showMenu()
}

function close(): void {
  open.value = false
  trigger.value?.focus()
}

function select(value: number | null): void {
  open.value = false
  if (value !== props.modelValue) {
    emit('update:modelValue', value)
    emit('change')
  }
  trigger.value?.focus()
}

function onOutsidePointer(event: PointerEvent): void {
  if (root.value && !root.value.contains(event.target as Node)) open.value = false
}

function onMenuKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') {
    event.preventDefault()
    close()
    return
  }
  if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return
  const buttons = [...(menu.value?.querySelectorAll<HTMLButtonElement>('button') ?? [])]
  const index = buttons.indexOf(document.activeElement as HTMLButtonElement)
  const next = event.key === 'ArrowDown' ? Math.min(index + 1, buttons.length - 1) : Math.max(index - 1, 0)
  event.preventDefault()
  buttons[next]?.focus()
}

function onTriggerKeydown(event: KeyboardEvent): void {
  if (event.key !== 'ArrowDown') return
  event.preventDefault()
  void showMenu().then(() => menu.value?.querySelector<HTMLButtonElement>('button')?.focus())
}

onMounted(() => document.addEventListener('pointerdown', onOutsidePointer))
onBeforeUnmount(() => document.removeEventListener('pointerdown', onOutsidePointer))
</script>

<template>
  <div ref="root" class="year-dropdown">
    <button ref="trigger" type="button" class="year-trigger ui-field" :aria-label="label" aria-haspopup="menu" :aria-expanded="open" @click="toggleMenu" @keydown="onTriggerKeydown">
      <span>{{ modelValue === null ? label : `${modelValue}年` }}</span>
      <span aria-hidden="true">▾</span>
    </button>
    <div v-if="open" ref="menu" class="year-menu" role="menu" :aria-label="label" @keydown="onMenuKeydown">
      <button type="button" role="menuitemradio" :aria-checked="modelValue === null" class="year-option all" @click="select(null)">{{ label }}</button>
      <div class="year-scroll">
        <button v-for="year in years" :key="year" :data-year="year" type="button" role="menuitemradio" :aria-checked="modelValue === year" class="year-option" @click="select(year)">{{ year }}年</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.year-dropdown { position: relative; min-width: 135px; }
.year-trigger { display: flex; align-items: center; justify-content: space-between; gap: 12px; width: 100%; height: 32px; padding: 0 10px; border: 1px solid var(--gray-200); border-radius: var(--radius-md); background: #fff; color: var(--gray-700); font: inherit; font-size: 13px; cursor: pointer; }
.year-trigger:focus-visible, .year-option:focus-visible { outline: 2px solid var(--primary-400); outline-offset: 1px; }
.year-menu { position: absolute; z-index: 20; top: calc(100% + 4px); left: 0; min-width: 100%; border: 1px solid var(--gray-200); border-radius: var(--radius-md); background: #fff; box-shadow: var(--shadow-lg); overflow: hidden; }
.year-scroll { max-height: 192px; overflow-y: auto; overscroll-behavior: contain; }
.year-option { display: block; width: 100%; height: 32px; padding: 0 12px; border: 0; background: #fff; color: var(--gray-700); font: inherit; font-size: 13px; text-align: left; white-space: nowrap; cursor: pointer; }
.year-option.all { border-bottom: 1px solid var(--gray-100); }
.year-option:hover, .year-option[aria-checked="true"] { background: var(--primary-50); color: var(--primary-600); }
</style>
