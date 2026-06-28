<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { getCaptcha } from '@/api/auth'

const router = useRouter()
const authStore = useAuthStore()

const username = ref('')
const password = ref('')
const captchaText = ref('')
const captchaId = ref('')
const captchaImage = ref('')
const loading = ref(false)
const errorMsg = ref('')
const rememberPassword = ref(false)

const REMEMBER_KEY = 'remember_credentials'
const REMEMBER_KEY_MATERIAL = 'remember_credentials_key'
const REMEMBER_VERSION = 1

function bytesToBase64(bytes: Uint8Array): string {
  return btoa(String.fromCharCode(...bytes))
}

function base64ToBytes(value: string): ArrayBuffer {
  const bytes = Uint8Array.from(atob(value), (char) => char.charCodeAt(0))
  const buffer = new ArrayBuffer(bytes.length)
  new Uint8Array(buffer).set(bytes)
  return buffer
}

async function getRememberKey(): Promise<CryptoKey> {
  const saved = localStorage.getItem(REMEMBER_KEY_MATERIAL)
  if (saved) {
    return crypto.subtle.importKey(
      'jwk',
      JSON.parse(saved),
      { name: 'AES-GCM' },
      true,
      ['encrypt', 'decrypt'],
    )
  }

  const key = await crypto.subtle.generateKey({ name: 'AES-GCM', length: 256 }, true, ['encrypt', 'decrypt'])
  const jwk = await crypto.subtle.exportKey('jwk', key)
  localStorage.setItem(REMEMBER_KEY_MATERIAL, JSON.stringify(jwk))
  return key
}

async function saveRememberedCredentials(savedUsername: string, savedPassword: string): Promise<void> {
  const key = await getRememberKey()
  const iv = crypto.getRandomValues(new Uint8Array(12))
  const payload = new TextEncoder().encode(JSON.stringify({ username: savedUsername, password: savedPassword }))
  const encrypted = await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, key, payload)
  localStorage.setItem(
    REMEMBER_KEY,
    JSON.stringify({
      v: REMEMBER_VERSION,
      iv: bytesToBase64(iv),
      data: bytesToBase64(new Uint8Array(encrypted)),
    }),
  )
}

async function loadRememberedCredentials(): Promise<{ username: string; password: string } | null> {
  const saved = localStorage.getItem(REMEMBER_KEY)
  if (!saved) return null

  try {
    const parsed = JSON.parse(saved)
    if (parsed.v !== REMEMBER_VERSION || !parsed.iv || !parsed.data) {
      clearRememberedCredentials()
      return null
    }
    const key = await getRememberKey()
    const decrypted = await crypto.subtle.decrypt(
      { name: 'AES-GCM', iv: base64ToBytes(parsed.iv) },
      key,
      base64ToBytes(parsed.data),
    )
    return JSON.parse(new TextDecoder().decode(decrypted))
  } catch {
    localStorage.removeItem(REMEMBER_KEY)
    return null
  }
}

function clearRememberedCredentials(): void {
  localStorage.removeItem(REMEMBER_KEY)
  localStorage.removeItem(REMEMBER_KEY_MATERIAL)
}

async function refreshCaptcha(): Promise<void> {
  try {
    const data = await getCaptcha()
    captchaId.value = data.captcha_id
    captchaImage.value = data.image.startsWith('data:image')
      ? data.image
      : 'data:image/png;base64,' + data.image
  } catch (error) {
    console.error('获取验证码失败:', error)
    errorMsg.value = '验证码加载失败，请刷新页面重试'
  }
}

async function handleLogin(): Promise<void> {
  if (!username.value || !password.value || !captchaText.value) {
    errorMsg.value = '请填写所有字段'
    return
  }

  loading.value = true
  errorMsg.value = ''

  try {
    await authStore.login(username.value, password.value, captchaId.value, captchaText.value)
    if (rememberPassword.value) {
      await saveRememberedCredentials(username.value, password.value)
    } else {
      clearRememberedCredentials()
    }
    router.push('/')
  } catch (error) {
    errorMsg.value = error instanceof Error ? error.message : '登录失败'
    await refreshCaptcha()
    captchaText.value = ''
  } finally {
    loading.value = false
  }
}

function handleEnter(event: KeyboardEvent): void {
  if (event.key === 'Enter') void handleLogin()
}

onMounted(async () => {
  const saved = await loadRememberedCredentials()
  if (saved) {
    username.value = saved.username || ''
    password.value = saved.password || ''
    rememberPassword.value = true
  }
  void refreshCaptcha()
})
</script>

<template>
  <div class="login-container">
    <div class="login-card">
      <div class="login-header">
        <h1>待办事项管理系统</h1>
        <p>请登录以继续</p>
      </div>

      <div v-if="errorMsg" class="error-banner">
        <span class="error-icon">!</span>
        <span>{{ errorMsg }}</span>
      </div>

      <div class="login-form" @keyup="handleEnter">
        <div class="form-group">
          <label for="username">用户名</label>
          <input id="username" v-model="username" type="text" placeholder="请输入用户名" :disabled="loading" autocomplete="username" />
        </div>

        <div class="form-group">
          <label for="password">密码</label>
          <input id="password" v-model="password" type="password" placeholder="请输入密码" :disabled="loading" autocomplete="current-password" />
        </div>

        <div class="form-group captcha-group">
          <label for="captcha">验证码</label>
          <div class="captcha-row">
            <input id="captcha" v-model="captchaText" type="text" placeholder="请输入验证码" :disabled="loading" maxlength="4" class="captcha-input" />
            <img v-if="captchaImage" :src="captchaImage" alt="验证码" class="captcha-image" title="点击刷新验证码" @click="refreshCaptcha" />
            <div v-else class="captcha-placeholder" @click="refreshCaptcha">点击获取</div>
          </div>
        </div>

        <label class="remember-row">
          <input v-model="rememberPassword" type="checkbox" class="remember-checkbox" />
          <span>记住密码</span>
        </label>

        <button class="login-button" :disabled="loading" @click="handleLogin">
          <span v-if="loading" class="spinner" />
          {{ loading ? '登录中...' : '登录' }}
        </button>
      </div>

      <div class="login-footer">
        <span>点击验证码图片可刷新</span>
      </div>
    </div>
  </div>
</template>


<style scoped>
.login-container {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 100vh;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  padding: 20px;
}

.login-card {
  background: #fff;
  border-radius: 16px;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3);
  padding: 40px;
  width: 100%;
  max-width: 420px;
}

.login-header {
  text-align: center;
  margin-bottom: 32px;
}

.login-header h1 {
  font-size: 24px;
  color: #333;
  margin: 0 0 8px;
}

.login-header p {
  font-size: 14px;
  color: #999;
  margin: 0;
}

.error-banner {
  display: flex;
  align-items: center;
  gap: 8px;
  background: #fff0f0;
  border: 1px solid #ffccc7;
  border-radius: 8px;
  padding: 10px 14px;
  margin-bottom: 20px;
  color: #cf1322;
  font-size: 14px;
}

.error-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 20px;
  height: 20px;
  background: #ff4d4f;
  color: #fff;
  border-radius: 50%;
  font-size: 12px;
  font-weight: bold;
  flex-shrink: 0;
}

.login-form {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.form-group {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.form-group label {
  font-size: 14px;
  color: #555;
  font-weight: 500;
}

.form-group input {
  padding: 10px 14px;
  border: 1px solid #d9d9d9;
  border-radius: 8px;
  font-size: 15px;
  transition: border-color 0.2s, box-shadow 0.2s;
  outline: none;
}

.form-group input:focus {
  border-color: #667eea;
  box-shadow: 0 0 0 3px rgba(102, 126, 234, 0.15);
}

.form-group input:disabled {
  background: #f5f5f5;
  cursor: not-allowed;
}

.captcha-row {
  display: flex;
  gap: 10px;
  align-items: center;
}

.captcha-input {
  flex: 1;
  text-transform: uppercase;
}

.captcha-image {
  height: 42px;
  width: 120px;
  border-radius: 8px;
  cursor: pointer;
  border: 1px solid #d9d9d9;
  object-fit: cover;
}

.captcha-placeholder {
  height: 42px;
  width: 120px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #f0f0f0;
  border-radius: 8px;
  cursor: pointer;
  color: #999;
  font-size: 13px;
  border: 1px solid #d9d9d9;
}

.remember-row {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 14px;
  color: #555;
  cursor: pointer;
  user-select: none;
}

.remember-checkbox {
  width: 16px;
  height: 16px;
  accent-color: #667eea;
  cursor: pointer;
}

.login-button {
  width: 100%;
  padding: 12px;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: #fff;
  border: none;
  border-radius: 8px;
  font-size: 16px;
  font-weight: 600;
  cursor: pointer;
  transition: opacity 0.2s, transform 0.1s;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  margin-top: 6px;
}

.login-button:hover:not(:disabled) {
  opacity: 0.9;
}

.login-button:active:not(:disabled) {
  transform: scale(0.98);
}

.login-button:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.spinner {
  width: 18px;
  height: 18px;
  border: 2px solid rgba(255, 255, 255, 0.3);
  border-top-color: #fff;
  border-radius: 50%;
  animation: spin 0.6s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

.login-footer {
  text-align: center;
  margin-top: 20px;
  font-size: 12px;
  color: #bbb;
}
</style>
