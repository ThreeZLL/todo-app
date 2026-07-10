// 认证 API 请求封装

import http from './http'

/** 用户信息 */
export interface UserInfo {
  id: number
  username: string
  is_active: boolean
  is_admin: boolean
  real_name: string | null
  phone: string | null
  org_id: number | null
  org_name: string | null
  role_names: string[]
  permissions: string[]
  created_at: string
}

/** 登录响应 Token */
export interface TokenResponse {
  access_token: string
  refresh_token?: string
  token_type: string
  user: UserInfo
  permissions: string[]
}

/** 验证码响应 */
export interface CaptchaResponse {
  captcha_id: string
  image: string
}

/** 获取验证码 */
export async function getCaptcha(): Promise<CaptchaResponse> {
  const response = await http.get<CaptchaResponse>('/auth/captcha')
  return response.data
}

/** 用户登录 */
export async function login(
  username: string,
  password: string,
  captchaId: string,
  captchaText: string,
): Promise<TokenResponse> {
  const response = await http.post<TokenResponse>('/auth/login', {
    username,
    password,
    captcha_id: captchaId,
    captcha_text: captchaText,
  })
  return response.data
}

/** 刷新令牌 */
export async function refreshToken(): Promise<TokenResponse> {
  const response = await http.post<TokenResponse>('/auth/refresh')
  return response.data
}

/** 退出登录，清理 HttpOnly refresh cookie */
export async function logout(): Promise<void> {
  await http.post('/auth/logout')
}

/** 获取当前用户信息 */
export async function getCurrentUser(): Promise<UserInfo> {
  const response = await http.get<UserInfo>('/auth/me')
  return response.data
}

/** 修改密码 */
export async function changePassword(
  oldPassword: string,
  newPassword: string,
): Promise<void> {
  await http.put('/auth/change-password', {
    old_password: oldPassword,
    new_password: newPassword,
  })
}
