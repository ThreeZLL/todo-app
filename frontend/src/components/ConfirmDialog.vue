<script setup lang="ts">
defineProps<{
  visible: boolean
  title?: string
  message: string
  hint?: string
  confirmText?: string
  cancelText?: string
  busy?: boolean
}>()

const emit = defineEmits<{
  cancel: []
  confirm: []
}>()
</script>

<template>
  <div v-if="visible" class="history-modal-backdrop" @mousedown.self="!busy && emit('cancel')">
    <div class="delete-confirm-modal">
      <div class="delete-confirm-icon">
        <svg xmlns="http://www.w3.org/2000/svg" width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>
      </div>
      <h3 v-if="title" class="delete-confirm-title">{{ title }}</h3>
      <p class="delete-confirm-text">{{ message }}</p>
      <p v-if="hint" class="delete-confirm-hint">{{ hint }}</p>
      <div class="delete-confirm-actions">
        <button class="delete-cancel-btn" type="button" :disabled="busy" @click="emit('cancel')">{{ cancelText || '取消' }}</button>
        <button class="delete-confirm-btn" type="button" :disabled="busy" @click="emit('confirm')">{{ confirmText || '确认' }}</button>
      </div>
    </div>
  </div>
</template>
