/**
 * 轻量级 Toast 工具函数 — 在屏幕正中央显示提示消息。
 *
 * @param message - 要显示的消息内容
 * @param duration - 自动关闭时长（毫秒），默认 2000ms
 */
export function showToast(message: string, duration = 2000): void {
  // 避免重复创建多个 toast
  const existing = document.getElementById('toast-overlay')
  if (existing) existing.remove()

  const overlay = document.createElement('div')
  overlay.id = 'toast-overlay'
  overlay.className = 'toast-overlay'

  const box = document.createElement('div')
  box.className = 'toast-box'
  box.textContent = message

  overlay.appendChild(box)
  document.body.appendChild(overlay)

  // 点击遮罩层关闭
  overlay.addEventListener('click', () => overlay.remove())

  // 自动关闭
  setTimeout(() => {
    if (overlay.parentNode) overlay.remove()
  }, duration)
}
