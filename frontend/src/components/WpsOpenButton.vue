<script setup lang="ts">
import { computed, nextTick, ref } from 'vue'
import { createWpsTicket, wpsLaunchUri } from '@/api/nativeOpen'

const props = defineProps<{ todoId: number; logId: number; attachmentId: number; fileName: string }>()
const supported = computed(() => /\.(docx?|xlsx?|pptx?|pdf)$/i.test(props.fileName))
const visible = ref(false)
const busy = ref(false)
const message = ref('')
const error = ref('')
const trigger = ref<HTMLButtonElement | null>(null)
const dialog = ref<HTMLElement | null>(null)
const origin = window.location.origin

async function show(): Promise<void> {
  visible.value = true
  message.value = ''
  error.value = ''
  await nextTick()
  dialog.value?.focus()
}
function close(): void {
  visible.value = false
  trigger.value?.focus()
}
function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') { event.stopPropagation(); close() }
  if (event.key !== 'Tab') return
  const items = dialog.value?.querySelectorAll<HTMLElement>('button:not(:disabled), a[href]')
  if (!items?.length) return
  const first = items[0]!
  const last = items[items.length - 1]!
  if (event.shiftKey && (document.activeElement === first || document.activeElement === dialog.value)) {
    event.preventDefault(); last.focus()
  } else if (!event.shiftKey && document.activeElement === last) {
    event.preventDefault(); first.focus()
  }
}
async function launch(): Promise<void> {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    const ticket = await createWpsTicket(props.todoId, props.logId, props.attachmentId)
    if (!visible.value) return
    window.location.href = wpsLaunchUri(ticket, origin)
    message.value = '已发起打开请求，请允许浏览器启动本地程序。若没有反应，请先安装辅助程序，再重试。'
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : '打开失败，请稍后重试'
  } finally { busy.value = false }
}
</script>

<template>
  <button v-if="supported" ref="trigger" type="button" class="wps-button" @click="show">用 WPS 打开</button>
  <Teleport to="body">
    <div v-if="visible" class="wps-backdrop" @click.self="close">
      <section ref="dialog" class="wps-dialog" role="dialog" aria-modal="true" aria-label="用本地 WPS 打开附件" tabindex="-1" @keydown="onKeydown">
        <header><h3>用本地 WPS 打开</h3><button type="button" aria-label="关闭" @click="close">×</button></header>
        <p class="wps-file">{{ fileName }}</p>
        <p>首次使用请在这台 Windows 电脑安装辅助程序，并确保已安装 WPS Office。</p>
        <ol><li><a href="/native-wps-helper.zip" download>下载 Windows 辅助程序</a>，解压后双击 Install.cmd。</li>
          <li>安装时填写系统地址：<code>{{ origin }}</code></li>
          <li>点击下面按钮，并允许浏览器启动本地程序。</li></ol>
        <p class="wps-note">打开的是本地副本。编辑保存不会自动更新系统附件，需要重新上传。</p>
        <p v-if="error" role="alert" class="wps-error">{{ error }}</p>
        <p v-if="message" role="status">{{ message }}</p>
        <footer><button type="button" @click="close">关闭</button><button type="button" class="wps-primary" :disabled="busy" @click="launch">{{ busy ? '正在准备…' : '已安装，打开 WPS' }}</button></footer>
      </section>
    </div>
  </Teleport>
</template>

<style scoped>
.wps-button { border: 1px solid #bfdbfe; border-radius: 5px; background: #eff6ff; color: #1d4ed8; font-size: 12px; padding: 4px 7px; cursor: pointer; white-space: nowrap; }
.wps-backdrop { position: fixed; inset: 0; z-index: 1200; display: grid; place-items: center; background: rgb(15 23 42 / 35%); padding: 20px; }
.wps-dialog { width: 480px; max-width: 100%; max-height: 85dvh; overflow: auto; box-sizing: border-box; background: #fff; color: #334155; border-radius: 12px; padding: 22px; box-shadow: 0 16px 48px #0003; font-size: 14px; line-height: 1.7; }
header, footer { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
h3 { margin: 0; font-size: 18px; }
.wps-file, code { overflow-wrap: anywhere; }
.wps-file { font-weight: 600; }
ol { padding-left: 22px; } li { margin-bottom: 8px; }
code { display: block; padding: 6px 9px; background: #f1f5f9; border-radius: 6px; }
.wps-note { color: #64748b; font-size: 12px; }
.wps-error { color: #b91c1c; }
button { cursor: pointer; } footer { justify-content: flex-end; flex-wrap: wrap; }
header button, footer button { border: 1px solid #e2e8f0; background: #fff; border-radius: 6px; padding: 7px 12px; }
footer .wps-primary { color: #fff; background: #2563eb; border-color: #2563eb; }
button:disabled { opacity: .6; cursor: wait; } a { color: #1d4ed8; }
</style>
