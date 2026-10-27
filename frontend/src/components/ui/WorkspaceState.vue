<script setup lang="ts">
withDefaults(defineProps<{ kind?: 'empty' | 'loading' | 'error'; message: string; retry?: boolean }>(), { kind: 'empty', retry: false })
defineEmits<{ retry: [] }>()
</script>

<template>
  <div class="workspace-state" :class="`is-${kind}`" :role="kind === 'error' ? 'alert' : 'status'">
    <p>{{ message }}</p>
    <button v-if="retry" type="button" class="ui-button" @click="$emit('retry')">重新加载</button>
  </div>
</template>

<style scoped>
.workspace-state { display: grid; justify-items: center; gap: var(--ui-space-3); padding: 28px var(--ui-space-4); border: 1px dashed var(--gray-200); border-radius: var(--ui-panel-radius); background: var(--gray-50); color: var(--gray-500); font-size: var(--ui-body-size); text-align: center; }
p { margin: 0; overflow-wrap: anywhere; }
.is-error { color: var(--danger-600); border-color: var(--danger-500); background: var(--danger-50); }
</style>
