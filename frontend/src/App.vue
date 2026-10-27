<script setup lang="ts">
import { onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'

const router = useRouter()
const ready = ref(false)
const failed = ref(false)
const slow = ref(false)

const slowTimer = window.setTimeout(() => {
  slow.value = true
}, 8000)

function showLoadError(error: unknown): void {
  console.error('[App startup] 页面加载失败', error)
  failed.value = true
  window.clearTimeout(slowTimer)
}

// 初次导航会等待认证和页面模块；这段时间也必须有可见反馈。
const removeErrorHandler = router.onError(showLoadError)
void router.isReady().then(() => {
  ready.value = true
  window.clearTimeout(slowTimer)
}).catch(showLoadError)

function reloadPage(): void {
  window.location.reload()
}

onUnmounted(() => {
  window.clearTimeout(slowTimer)
  removeErrorHandler()
})
</script>

<template>
  <main v-if="failed || !ready" class="app-startup" :aria-busy="!failed">
    <div :role="failed ? 'alert' : 'status'" aria-live="polite">
      <h1>{{ failed ? '页面加载失败' : '正在打开待办事项管理系统' }}</h1>
      <p v-if="failed">页面未能加载，请检查连接后重试。</p>
      <p v-else-if="slow">连接耗时较长，正在等待服务响应，请稍候。</p>
      <p v-else>正在恢复登录状态并加载页面，请稍候。</p>
    </div>
    <button v-if="failed" type="button" @click="reloadPage">重新加载</button>
  </main>
  <router-view v-else />
</template>
