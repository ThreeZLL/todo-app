<script setup lang="ts">
defineProps<{ title: string }>()
</script>

<template>
  <header class="workspace-toolbar">
    <div class="workspace-toolbar-title"><h2>{{ title }}</h2><slot name="context" /></div>
    <div v-if="$slots.default" class="workspace-toolbar-actions"><slot /></div>
  </header>
</template>

<style scoped>
.workspace-toolbar { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: var(--ui-space-3); margin-bottom: var(--ui-space-4); padding-bottom: var(--ui-space-3); border-bottom: 1px solid var(--gray-200); }
.workspace-toolbar-title, .workspace-toolbar-actions { display: flex; align-items: center; flex-wrap: wrap; gap: var(--ui-space-3); min-width: 0; }
h2 { margin: 0; font-size: var(--ui-title-size); line-height: 1.5; color: var(--gray-800); font-weight: 600; }
.workspace-toolbar-actions { margin-left: auto; }
@media (max-width: 640px) { .workspace-toolbar-actions { width: 100%; margin-left: 0; } }
</style>
