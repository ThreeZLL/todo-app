<script setup lang="ts">
import { ref } from 'vue'
import { useTodoStore } from '@/stores/todo'
import type { Todo } from '@/types/todo'

const store = useTodoStore()

// 拖拽
const dragSrc = ref<HTMLElement | null>(null)

function onDragStart(e: DragEvent, el: HTMLElement) {
  dragSrc.value = el
  el.classList.add('dragging')
  e.dataTransfer!.effectAllowed = 'move'
}

function onDragOver(e: DragEvent, el: HTMLElement) {
  e.preventDefault()
  if (el !== dragSrc.value) el.classList.add('drag-over')
}

function onDragLeave(el: HTMLElement) {
  el.classList.remove('drag-over')
}

function onDrop(e: DragEvent, targetEl: HTMLElement, listEl: HTMLElement) {
  e.stopPropagation()
  if (targetEl === dragSrc.value) return
  targetEl.classList.remove('drag-over')
  const allItems = Array.from(listEl.querySelectorAll<HTMLElement>('li.task-item[draggable="true"]'))
  const srcIdx = allItems.indexOf(dragSrc.value!)
  const dstIdx = allItems.indexOf(targetEl)
  if (srcIdx < dstIdx) listEl.insertBefore(dragSrc.value!, targetEl.nextSibling)
  else listEl.insertBefore(dragSrc.value!, targetEl)
  savePriority(listEl)
}

function onDragEnd(listEl: HTMLElement) {
  listEl.querySelectorAll('li.task-item').forEach((el) => el.classList.remove('dragging', 'drag-over'))
  dragSrc.value = null
}

function savePriority(listEl: HTMLElement) {
  const items = Array.from(listEl.querySelectorAll<HTMLElement>('li.task-item[draggable="true"]'))
  const offset = store.currentWeek * 1000
  const reorder = items.map((el, idx) => ({
    id: parseInt(el.dataset.id!),
    priority: offset + idx + 1,
  }))
  store.savePriorityOrder(reorder)
}

// 编辑任务文本
const editingId = ref<number | null>(null)
const editingText = ref('')

function startEdit(task: Todo) {
  editingId.value = task.id
  editingText.value = task.text
}

async function confirmEdit(task: Todo) {
  if (editingId.value !== task.id) return
  const text = editingText.value.trim()
  if (text && text !== task.text) {
    await store.editTaskText(task.id, text)
  }
  editingId.value = null
}

function cancelEdit() {
  editingId.value = null
}

// 进度日志
const addingProgressId = ref<number | null>(null)
const progressInput = ref('')

function startAddProgress(id: number) {
  addingProgressId.value = id
  progressInput.value = ''
}

async function saveProgress(id: number) {
  const content = progressInput.value.trim()
  if (!content) { addingProgressId.value = null; return }
  try {
    await store.addProgressLog(id, content)
  } catch (e) {
    alert('保存失败：' + (e as Error).message)
  }
  addingProgressId.value = null
}

// 执行时长
function calcDuration(startStr: string | null, endStr: string | null): string | null {
  if (!startStr || !endStr) return null
  const diffMs = new Date(endStr).getTime() - new Date(startStr).getTime()
  if (isNaN(diffMs) || diffMs < 0) return null
  const totalMins = Math.floor(diffMs / 60000)
  const days = Math.floor(totalMins / 1440)
  const hours = Math.floor((totalMins % 1440) / 60)
  const mins = totalMins % 60
  if (days > 0) return `${days} 天${hours > 0 ? ' ' + hours + ' 小时' : ''}`
  if (hours > 0) return `${hours} 小时${mins > 0 ? ' ' + mins + ' 分钟' : ''}`
  return `${mins} 分钟`
}
</script>

<template>
  <div>
    <!-- 任务列表 -->
    <ul
      v-if="store.paginatedTasks.length > 0"
      id="taskList"
      class="task-list"
      ref="listRef"
    >
      <li
        v-for="(task, index) in store.paginatedTasks"
        :key="task.id"
        class="task-item"
        :class="{ completed: task.completed }"
        :data-id="task.id"
        :draggable="store.currentFilter === 'active'"
        @dragstart="(e) => onDragStart(e, $event.currentTarget as HTMLElement)"
        @dragover="(e) => onDragOver(e, $event.currentTarget as HTMLElement)"
        @dragleave="onDragLeave($event.currentTarget as HTMLElement)"
        @drop="(e) => onDrop(e, $event.currentTarget as HTMLElement, ($event.currentTarget as HTMLElement).parentElement as HTMLElement)"
        @dragend="onDragEnd(($event.currentTarget as HTMLElement).parentElement as HTMLElement)"
      >
        <!-- 拖拽手柄 -->
        <span v-if="store.currentFilter === 'active'" class="drag-handle">
          <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="currentColor"><circle cx="9" cy="5" r="1.5"/><circle cx="15" cy="5" r="1.5"/><circle cx="9" cy="12" r="1.5"/><circle cx="15" cy="12" r="1.5"/><circle cx="9" cy="19" r="1.5"/><circle cx="15" cy="19" r="1.5"/></svg>
        </span>

        <!-- 复选框 -->
        <input
          v-if="store.currentFilter !== 'all'"
          type="checkbox"
          class="task-checkbox"
          :checked="task.completed"
          @change="store.toggleTask(task.id, !task.completed)"
        />

        <div class="task-body">
          <!-- 标题行 -->
          <div class="task-title-row">
            <span v-if="store.currentFilter === 'all'" class="task-number">
              {{ (store.currentPage - 1) * store.PAGE_SIZE + index + 1 }}.
            </span>

            <!-- 编辑状态 -->
            <input
              v-if="editingId === task.id"
              v-model="editingText"
              class="task-edit-input"
              type="text"
              @keydown.enter="confirmEdit(task)"
              @keydown.escape="cancelEdit"
              @blur="confirmEdit(task)"
              v-focus
            />
            <span v-else class="task-text">{{ task.text }}</span>

            <button
              class="edit-btn inline"
              type="button"
              @click="editingId === task.id ? confirmEdit(task) : startEdit(task)"
            >
              <svg v-if="editingId !== task.id" xmlns="http://www.w3.org/2000/svg" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>
              <svg v-else xmlns="http://www.w3.org/2000/svg" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>
            </button>

            <!-- 周几选择（进行中） -->
            <select
              v-if="store.currentFilter === 'active'"
              class="week-select"
              :value="task.week_day ?? ''"
              @change="store.assignWeekDay(task.id, ($event.target as HTMLSelectElement).value === '' ? null : parseInt(($event.target as HTMLSelectElement).value))"
            >
              <option value="">分配到...</option>
              <option v-for="d in 7" :key="d" :value="d">{{ store.WEEK_DAYS[d] }}</option>
            </select>
          </div>

          <!-- 进行中：开始时间 -->
          <span v-if="store.currentFilter === 'active' && task.started_at" class="task-started-at">
            开始执行于 {{ task.started_at }}
          </span>

          <!-- 进行中：进度日志 -->
          <template v-if="store.currentFilter === 'active'">
            <div v-if="task.progress_logs.length > 0" class="progress-log-list">
              <div
                v-for="(log, li) in [...task.progress_logs].sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime())"
                :key="log.id"
                class="progress-log-item"
              >
                <span class="progress-log-num">{{ task.progress_logs.length - li }}.</span>
                <span class="progress-log-content">{{ log.content }}</span>
                <span class="progress-log-time">{{ log.created_at }}</span>
              </div>
            </div>
            <div class="progress-add-row">
              <template v-if="addingProgressId === task.id">
                <textarea
                  v-model="progressInput"
                  class="progress-textarea"
                  rows="2"
                  placeholder="请输入当前阶段完成情况（Ctrl+Enter 保存）..."
                  @keydown.ctrl.enter="saveProgress(task.id)"
                  @keydown.escape="addingProgressId = null"
                  @blur="saveProgress(task.id)"
                  v-focus
                ></textarea>
              </template>
              <button v-else class="progress-plus-btn" type="button" @click="startAddProgress(task.id)">
                <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
              </button>
            </div>
          </template>

          <!-- 已完成：时间、时长、进度日志 -->
          <template v-if="store.currentFilter === 'completed'">
            <span v-if="task.week_day" class="week-tag">{{ store.WEEK_DAYS[task.week_day] }}</span>
            <div v-if="task.started_at || task.completed_at" class="task-time-row">
              <span v-if="task.started_at" class="task-started-at">开始：{{ task.started_at }}</span>
              <span v-if="task.completed_at" class="task-completed-at">完成：{{ task.completed_at }}</span>
            </div>
            <span v-if="calcDuration(task.started_at, task.completed_at)" class="task-duration">
              执行时长：{{ calcDuration(task.started_at, task.completed_at) }}
            </span>
            <div v-if="task.progress_logs.length > 0" class="progress-log-list">
              <div
                v-for="(log, li) in [...task.progress_logs].sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime())"
                :key="log.id"
                class="progress-log-item"
              >
                <span class="progress-log-num">{{ task.progress_logs.length - li }}.</span>
                <span class="progress-log-content">{{ log.content }}</span>
                <span class="progress-log-time">{{ log.created_at }}</span>
              </div>
            </div>
          </template>
        </div>

        <!-- 待办：开始执行 + 删除 -->
        <template v-if="store.currentFilter === 'all'">
          <button class="start-btn" type="button" @click="store.activateTask(task.id)">开始执行</button>
          <button class="delete-btn" type="button" @click="store.removeTask(task.id)">
            <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"></polyline><path d="M19 6v14a2 2 0 01-2 2H7a2 2 0 01-2-2V6m3 0V4a2 2 0 012-2h4a2 2 0 012 2v2"></path></svg>
          </button>
        </template>
      </li>
    </ul>

    <!-- 空状态 -->
    <div v-else class="empty-state visible">
      <svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 01-2 2H5a2 2 0 01-2-2V5a2 2 0 012-2h11"/></svg>
      <p>还没有任务，添加一个开始吧！</p>
    </div>

    <!-- 分页 -->
    <div v-if="store.totalPages > 1" class="pagination">
      <button class="page-btn" :disabled="store.currentPage === 1" @click="store.setPage(1)">«</button>
      <button class="page-btn" :disabled="store.currentPage === 1" @click="store.setPage(store.currentPage - 1)">‹</button>
      <button
        v-for="p in store.totalPages"
        :key="p"
        class="page-btn"
        :class="{ active: p === store.currentPage }"
        @click="store.setPage(p)"
      >{{ p }}</button>
      <button class="page-btn" :disabled="store.currentPage === store.totalPages" @click="store.setPage(store.currentPage + 1)">›</button>
      <button class="page-btn" :disabled="store.currentPage === store.totalPages" @click="store.setPage(store.totalPages)">»</button>
    </div>
  </div>
</template>
