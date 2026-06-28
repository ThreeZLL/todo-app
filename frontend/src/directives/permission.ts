// v-permission 自定义指令：根据权限控制元素显示/隐藏

import type { Directive, DirectiveBinding } from 'vue'
import { usePermissionStore } from '@/stores/permission'

/**
 * v-permission 指令
 *
 * 用法：
 *   v-permission="'todo:add'"       // 单个权限
 *   v-permission="['todo:add', 'todo:edit']"  // 任意一个权限即可
 *
 * 无权限时元素从 DOM 中移除。
 */
export const permissionDirective: Directive = {
  mounted(el: HTMLElement, binding: DirectiveBinding<string | string[]>) {
    checkPermission(el, binding)
  },
  updated(el: HTMLElement, binding: DirectiveBinding<string | string[]>) {
    checkPermission(el, binding)
  },
}

/** 检查权限，无权限则移除元素 */
function checkPermission(el: HTMLElement, binding: DirectiveBinding<string | string[]>): void {
  const permStore = usePermissionStore()
  const value = binding.value

  if (!value) return

  const codes = Array.isArray(value) ? value : [value]
  const hasPermission = permStore.hasAnyPermission(codes)

  if (!hasPermission) {
    // 无权限，移除元素
    el.parentNode?.removeChild(el)
  }
}
