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

onMounted(() => {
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
  background: #f5f7fb;
  padding: 20px;
}

.login-card {
  background: #fff;
  border: 1px solid var(--gray-100);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-xl);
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
  color: var(--gray-800);
  margin: 0 0 8px;
}

.login-header p {
  font-size: 14px;
  color: var(--gray-500);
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
  color: var(--gray-600);
  font-weight: 500;
}

.form-group input {
  padding: 10px 14px;
  border: 1px solid var(--gray-200);
  border-radius: 8px;
  font-size: 15px;
  transition: border-color 0.2s, box-shadow 0.2s;
  outline: none;
}

.form-group input:focus {
  border-color: var(--primary-400);
  box-shadow: 0 0 0 3px rgba(47, 125, 246, 0.12);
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
  border: 1px solid var(--gray-200);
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
  color: var(--gray-500);
  font-size: 13px;
  border: 1px solid var(--gray-200);
}


.login-button {
  width: 100%;
  padding: 12px;
  background: var(--primary-600);
  color: #fff;
  border: none;
  border-radius: 8px;
  font-size: 16px;
  font-weight: 600;
  cursor: pointer;
  transition: var(--transition-fast);
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  margin-top: 6px;
}

.login-button:hover:not(:disabled) {
  background: var(--primary-700);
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
