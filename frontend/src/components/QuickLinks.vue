<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import * as quickLinkApi from '@/api/quickLink'
import type { QuickLink, QuickLinkPayload } from '@/types/quickLink'
import { showToast } from '@/composables/useToast'
import { usePermissionStore } from '@/stores/permission'

interface LinkCard {
  id?: number
  name: string
  description: string
  url: string
  icon: string
  theme: string
  custom: boolean
}

const permissionStore = usePermissionStore()
const quickLinks = ref<QuickLink[]>([])
const loading = ref(false)
const editingId = ref<number | null>(null)
const showForm = ref(false)
const form = ref({ name: '', url: '', description: '', icon: '', theme: 'custom', sort_order: 0 })

const links = computed<LinkCard[]>(() => quickLinks.value.map((link) => ({
  id: link.id,
  name: link.name,
  description: link.description || link.url,
  url: link.url,
  icon: link.icon || link.name.slice(0, 1).toUpperCase(),
  theme: link.theme || 'custom',
  custom: true,
})))

function errMsg(e: unknown): string {
  if (e instanceof Error) return e.message
  if (typeof e === 'string') return e
  return JSON.stringify(e)
}

function resetForm(): void {
  editingId.value = null
  showForm.value = false
  form.value = { name: '', url: '', description: '', icon: '', theme: 'custom', sort_order: quickLinks.value.length + 1 }
}

function openCreateForm(): void {
  resetForm()
  showForm.value = true
}

function startEdit(link: LinkCard): void {
  if (!link.custom || link.id === undefined) return
  editingId.value = link.id
  showForm.value = true
  form.value = {
    name: link.name,
    url: link.url,
    description: link.description === link.url ? '' : link.description,
    icon: link.icon,
    theme: link.theme,
    sort_order: quickLinks.value.find((item) => item.id === link.id)?.sort_order ?? 0,
  }
}

function normalizePayload(): QuickLinkPayload | null {
  const name = form.value.name.trim()
  const url = form.value.url.trim()
  if (!name || !url) {
    showToast('请填写名称和网址')
    return null
  }
  return {
    name,
    url,
    description: form.value.description.trim() || null,
    icon: form.value.icon.trim() || name.slice(0, 1),
    theme: form.value.theme || 'custom',
    sort_order: form.value.sort_order || 0,
    is_active: true,
  }
}

async function loadLinks(): Promise<void> {
  loading.value = true
  try {
    quickLinks.value = await quickLinkApi.fetchQuickLinks(permissionStore.isAdmin)
  } catch (e) {
    showToast('加载快捷入口失败：' + errMsg(e))
  } finally {
    loading.value = false
  }
}

async function saveLink(): Promise<void> {
  const payload = normalizePayload()
  if (!payload) return
  try {
    if (editingId.value === null) {
      await quickLinkApi.createQuickLink(payload)
      showToast('快捷入口已添加')
    } else {
      await quickLinkApi.updateQuickLink(editingId.value, payload)
      showToast('快捷入口已更新')
    }
    resetForm()
    await loadLinks()
  } catch (e) {
    showToast('保存失败：' + errMsg(e))
  }
}

async function removeLink(link: LinkCard): Promise<void> {
  if (!link.custom || link.id === undefined) return
  if (!confirm(`确认删除快捷入口“${link.name}”？`)) return
  try {
    await quickLinkApi.deleteQuickLink(link.id)
    await loadLinks()
  } catch (e) {
    showToast('删除失败：' + errMsg(e))
  }
}

onMounted(() => {
  resetForm()
  loadLinks()
})
</script>

<template>
  <section class="ui-page ui-rollout quick-links">
    <div class="quick-intro ui-page-header">
      <div>
        <h3>快捷入口</h3>
        <p>点击卡片即可在新标签页打开对应平台。</p>
      </div>
      <button v-if="permissionStore.isAdmin" class="quick-add-btn ui-button ui-button-primary" type="button" @click="openCreateForm">新增入口</button>
    </div>

    <div v-if="showForm && permissionStore.isAdmin" class="quick-form">
      <input class="ui-field" v-model="form.name" type="text" placeholder="名称" />
      <input class="ui-field" v-model="form.url" type="text" placeholder="网址，如 example.com" />
      <input class="ui-field" v-model="form.description" type="text" placeholder="说明（可选）" />
      <input class="ui-field" v-model="form.icon" type="text" maxlength="2" placeholder="图标" />
      <input class="ui-field" v-model.number="form.sort_order" type="number" min="0" title="排序" />
      <button class="quick-save-btn ui-button ui-button-primary" type="button" @click="saveLink">{{ editingId === null ? '添加' : '保存' }}</button>
      <button class="quick-cancel-btn ui-button" type="button" @click="resetForm">取消</button>
    </div>

    <div v-if="loading" class="quick-loading">加载中...</div>
    <div v-else class="link-grid">
      <article
        v-for="link in links"
        :key="link.custom ? `custom-${link.id}` : link.name"
        class="link-card"
        :class="link.theme"
      >
        <a class="link-open-area" :href="link.url" target="_blank" rel="noopener noreferrer">
          <span class="link-icon">{{ link.icon }}</span>
          <div class="link-content">
            <strong>{{ link.name }}</strong>
            <p>{{ link.description }}</p>
            <span class="open-label">
              立即打开
              <svg xmlns="http://www.w3.org/2000/svg" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M7 17L17 7" />
                <path d="M7 7h10v10" />
              </svg>
            </span>
          </div>
        </a>
        <div v-if="permissionStore.isAdmin" class="link-actions">
          <button type="button" @click="startEdit(link)">编辑</button>
          <button type="button" class="danger" @click="removeLink(link)">删除</button>
        </div>
      </article>
    </div>

    <div class="security-note">
      <svg xmlns="http://www.w3.org/2000/svg" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
      </svg>
      <span>页面将在新标签页打开，登录信息由各平台自行管理。</span>
    </div>
  </section>
</template>

<style scoped>
.quick-links { display: flex; flex-direction: column; gap: 18px; }
.quick-intro { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; }
.quick-intro h3 { margin: 0 0 5px; color: var(--gray-800); font-size: 18px; }
.quick-intro p { margin: 0; color: var(--gray-500); font-size: 13px; }
.quick-add-btn, .quick-save-btn, .quick-cancel-btn, .link-actions button { height: 34px; border: 1px solid var(--gray-200); border-radius: 8px; padding: 0 12px; background: #fff; color: var(--gray-700); cursor: pointer; }
.quick-add-btn, .quick-save-btn { border-color: var(--primary-500); background: var(--primary-500); color: #fff; }
.quick-form { display: grid; grid-template-columns: minmax(110px, .8fr) minmax(180px, 1.4fr) minmax(160px, 1.2fr) 72px 76px auto auto; gap: 8px; align-items: center; padding: 12px; border: 1px solid var(--gray-100); border-radius: 10px; background: var(--gray-50); }
.quick-form input { height: 34px; min-width: 0; border: 1px solid var(--gray-200); border-radius: 8px; padding: 0 10px; background: #fff; color: var(--gray-700); }
.quick-loading { padding: 18px; text-align: center; color: var(--gray-400); }
.link-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 18px; }
.link-card { position: relative; min-height: 180px; overflow: hidden; border: 1px solid var(--gray-200); border-radius: 16px; color: var(--gray-700); background: #fff; box-shadow: 0 3px 12px rgba(15,23,42,.04); transition: transform .18s ease, box-shadow .18s ease, border-color .18s ease; }
.link-card::after { content: ''; position: absolute; right: -35px; bottom: -55px; width: 140px; height: 140px; border-radius: 50%; background: var(--card-glow); opacity: .12; pointer-events: none; }
.link-card:hover { transform: translateY(-3px); border-color: var(--card-color); box-shadow: 0 12px 28px rgba(15,23,42,.1); }
.link-open-area { position: relative; z-index: 1; min-height: 180px; display: flex; align-items: flex-start; gap: 18px; padding: 24px; color: inherit; text-decoration: none; }
.link-icon { flex: 0 0 auto; width: 54px; height: 54px; display: grid; place-items: center; border-radius: 15px; color: #fff; background: var(--card-color); font-size: 23px; font-weight: 800; box-shadow: 0 6px 14px color-mix(in srgb, var(--card-color) 28%, transparent); }
.link-content { min-width: 0; display: flex; align-items: flex-start; flex-direction: column; padding-right: 54px; }
.link-content strong { color: var(--gray-800); font-size: 18px; }
.link-content p { margin: 9px 0 18px; color: var(--gray-500); font-size: 13px; line-height: 1.65; word-break: break-word; }
.open-label { display: inline-flex; align-items: center; gap: 5px; color: var(--card-color); font-size: 13px; font-weight: 650; }
.link-actions { position: absolute; z-index: 2; top: 14px; right: 14px; display: flex; gap: 6px; }
.link-actions button { height: 28px; padding: 0 9px; font-size: 12px; background: rgba(255,255,255,.9); }
.link-actions .danger { color: var(--danger-600); }
.baidu { --card-color: #2932e1; --card-glow: #2932e1; }
.deepseek { --card-color: #4d6bfe; --card-glow: #4d6bfe; }
.chatgpt { --card-color: #10a37f; --card-glow: #10a37f; }
.tongyi { --card-color: #7c3aed; --card-glow: #7c3aed; }
.custom { --card-color: #0f766e; --card-glow: #0f766e; }
.security-note { display: flex; align-items: center; gap: 8px; padding: 12px 14px; border-radius: 10px; color: var(--gray-500); background: var(--gray-50); font-size: 12px; }
.security-note svg { flex: 0 0 auto; color: var(--primary-500); }
@media (max-width: 980px) { .quick-form { grid-template-columns: 1fr 1fr; } }
@media (max-width: 760px) {
  .quick-intro { align-items: stretch; flex-direction: column; }
  .link-grid { grid-template-columns: 1fr; }
  .link-card, .link-open-area { min-height: 150px; }
  .link-open-area { padding: 20px; }
  .quick-form { grid-template-columns: 1fr; }
}
</style>