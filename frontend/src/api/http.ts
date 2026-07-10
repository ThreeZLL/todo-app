// Axios HTTP 客户端封装，统一配置 baseURL、请求/响应拦截器

import axios from 'axios'
import type { AxiosError, InternalAxiosRequestConfig } from 'axios'
import { getAccessToken } from './session'

interface RetryableRequestConfig extends InternalAxiosRequestConfig {
  _retry?: boolean
}

type PendingRequest = {
  resolve: (value: unknown) => void
  reject: (reason?: unknown) => void
  config: RetryableRequestConfig
}

const http = axios.create({
  baseURL: '/api/v1',
  timeout: 30000,
  withCredentials: true,
  headers: {
    'Content-Type': 'application/json',
  },
})

// 请求拦截器：自动注入 Authorization 头 + FormData 自动切换 Content-Type
http.interceptors.request.use((config) => {
  const token = getAccessToken()
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  // FormData 必须让浏览器自动设置 multipart/form-data 及其 boundary
  if (config.data instanceof FormData) {
    config.headers.delete('Content-Type')
  }
  return config
})

let isRefreshing = false
let pendingRequests: PendingRequest[] = []

function setAuthHeader(config: RetryableRequestConfig, token: string): void {
  config.headers.Authorization = `Bearer ${token}`
}

function replayPendingRequests(token: string): void {
  const requests = [...pendingRequests]
  pendingRequests = []
  requests.forEach(({ resolve, reject, config }) => {
    try {
      setAuthHeader(config, token)
      resolve(http(config))
    } catch (error) {
      reject(error)
    }
  })
}

function rejectPendingRequests(error: unknown): void {
  const requests = [...pendingRequests]
  pendingRequests = []
  requests.forEach(({ reject }) => reject(error))
}

function getErrorMessage(error: AxiosError): string {
  const detail = error.response?.data && typeof error.response.data === 'object'
    ? (error.response.data as Record<string, unknown>).detail
    : undefined

  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail.map((item) => {
      if (item && typeof item === 'object' && 'msg' in item) {
        return String((item as Record<string, unknown>).msg)
      }
      return String(item)
    }).join('；')
  }
  if (detail && typeof detail === 'object') {
    const detailObject = detail as Record<string, unknown>
    return String(detailObject.message || detailObject.error || JSON.stringify(detailObject))
  }
  return error.message || '请求失败'
}

// 响应拦截器：统一处理错误 + 401 自动刷新
http.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const originalRequest = error.config as RetryableRequestConfig | undefined

    if (
      error.response?.status === 401 &&
      originalRequest &&
      !originalRequest._retry &&
      !originalRequest.url?.includes('/auth/refresh') &&
      !originalRequest.url?.includes('/auth/login')
    ) {
      originalRequest._retry = true

      if (isRefreshing) {
        return new Promise((resolve, reject) => {
          pendingRequests.push({ resolve, reject, config: originalRequest })
        })
      }

      isRefreshing = true

      try {
        const { useAuthStore } = await import('@/stores/auth')
        const authStore = useAuthStore()
        const refreshed = await authStore.refreshAccessToken()

        if (refreshed && authStore.accessToken) {
          replayPendingRequests(authStore.accessToken)
          setAuthHeader(originalRequest, authStore.accessToken)
          return http(originalRequest)
        }

        const expiredError = new Error('登录已过期，请重新登录')
        rejectPendingRequests(expiredError)
        authStore.logout()
        const { default: router } = await import('@/router')
        router.push({ name: 'login' })
        return Promise.reject(expiredError)
      } catch (refreshError) {
        rejectPendingRequests(refreshError)
        const { useAuthStore } = await import('@/stores/auth')
        const authStore = useAuthStore()
        authStore.logout()
        const { default: router } = await import('@/router')
        router.push({ name: 'login' })
        return Promise.reject(refreshError)
      } finally {
        isRefreshing = false
      }
    }

    const message = getErrorMessage(error)
    console.error('[API Error]', message, error)
    return Promise.reject(new Error(message))
  },
)

export default http
