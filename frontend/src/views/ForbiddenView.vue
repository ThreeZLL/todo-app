<script setup lang="ts">
import { useAuthStore } from '@/stores/auth'
import { useRouter } from 'vue-router'

const auth = useAuthStore()
const router = useRouter()

function signOut(): void {
  auth.logout()
  void router.replace({ name: 'login' })
}
</script>

<template>
  <main class="forbidden">
    <h1>暂无可访问的页面</h1>
    <p>请联系管理员分配页面权限。</p>
    <button type="button" @click="signOut">退出登录</button>
  </main>
</template>

<style scoped>
.forbidden { min-height: 100dvh; display: grid; align-content: center; justify-items: center; gap: 12px; color: #334155; }
.forbidden h1 { margin: 0; font-size: 22px; }
.forbidden p { margin: 0; }
.forbidden button { margin-top: 12px; padding: 8px 18px; border: 1px solid #cbd5e1; border-radius: 8px; background: #fff; cursor: pointer; }
</style>
