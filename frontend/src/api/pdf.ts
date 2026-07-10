// PDF 工具 API 请求封装
// 使用独立 axios 实例，避免 http.ts 拦截器吞掉 blob 错误响应
// 注意：不走 http.ts 拦截器，需手动注入 Authorization 头

import axios from 'axios'
import { getAccessToken } from './session'

/** PDF 转换参数 */
export interface PdfConvertParams {
  file: File
  encrypt: boolean
  disallowCopy: boolean
  password: string
}

/** 从 localStorage 读取 access_token，拼装 Authorization 头 */
function buildAuthHeaders(): Record<string, string> {
  const token = getAccessToken()
  return token ? { Authorization: `Bearer ${token}` } : {}
}

/** 将文件转换为 PDF，返回 PDF Blob */
export async function convertToPdf(params: PdfConvertParams): Promise<Blob> {
  const form = new FormData()
  form.append('file', params.file)
  form.append('encrypt', String(params.encrypt))
  form.append('disallow_copy', String(params.disallowCopy))
  if (params.password) form.append('password', params.password)

  try {
    const response = await axios.post('/api/v1/pdf/convert', form, {
      responseType: 'blob',
      timeout: 120000, // PDF 转换可能较慢，超时设为 120s
      // 不手动设置 Content-Type，让浏览器自动设置 multipart/form-data + boundary
      headers: buildAuthHeaders(),
    })
    return response.data as Blob
  } catch (error: unknown) {
    // 由于 responseType 是 blob，错误响应也是 blob，需要手动解析为 JSON
    const err = error as { response?: { data: Blob; status: number } }
    if (err.response?.data && err.response.data instanceof Blob) {
      try {
        const text = await err.response.data.text()
        const json = JSON.parse(text)
        throw new Error(json.detail || '转换失败')
      } catch (parseError) {
        // JSON 解析成功时 parseError 是我们主动 throw 的 Error，直接抛出
        if (parseError instanceof Error) throw parseError
      }
    }
    throw new Error('转换失败，请检查文件是否有效')
  }
}

/** 将 PDF 转换为 Word (.docx)，返回 docx Blob */
export async function convertPdfToWord(file: File): Promise<Blob> {
  const form = new FormData()
  form.append('file', file)

  try {
    const response = await axios.post('/api/v1/pdf/to-word', form, {
      responseType: 'blob',
      timeout: 120000, // PDF 转 Word 可能较慢
      headers: buildAuthHeaders(),
    })
    return response.data as Blob
  } catch (error: unknown) {
    const err = error as { response?: { data: Blob; status: number } }
    if (err.response?.data && err.response.data instanceof Blob) {
      try {
        const text = await err.response.data.text()
        const json = JSON.parse(text)
        throw new Error(json.detail || '转换失败')
      } catch (parseError) {
        if (parseError instanceof Error) throw parseError
      }
    }
    throw new Error('转换失败，请检查文件是否有效')
  }
}
