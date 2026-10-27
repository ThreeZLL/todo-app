<script setup lang="ts">
import { ref } from 'vue'
import WineLibrary from './WineLibrary.vue'

const emit = defineEmits<{ changed: [] }>()
const dialog = ref<HTMLDialogElement | null>(null)
const opened = ref(false)
function open(): void { opened.value = true; dialog.value?.showModal() }
</script>

<template>
  <button type="button" class="ui-btn" @click="open">酒水库</button>
  <Teleport to="body">
    <dialog ref="dialog" class="wine-dialog ui-rollout" aria-label="酒水库" @close="opened = false">
      <header><strong>业务招待报销审核 · 酒水库</strong><button type="button" class="ui-button" @click="dialog?.close()">关闭</button></header>
      <div class="content"><WineLibrary v-if="opened" @changed="emit('changed')" /></div>
    </dialog>
  </Teleport>
</template>

<style scoped>
.wine-dialog { box-sizing:border-box; width:calc(100vw - 32px); max-width:1300px; height:calc(100dvh - 32px); max-height:calc(100dvh - 32px); padding:0; border:1px solid var(--gray-200); border-radius:12px; background:white; color:var(--gray-800); }
.wine-dialog[open] { display:flex; flex-direction:column; }
.wine-dialog::backdrop { background:rgb(0 0 0 / 40%); }
header { display:flex; align-items:center; justify-content:space-between; gap:12px; padding:16px; border-bottom:1px solid var(--gray-200); }
.content { overflow:auto; min-height:0; padding:16px; }
</style>
