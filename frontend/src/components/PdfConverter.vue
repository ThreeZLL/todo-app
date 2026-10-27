<script setup lang="ts">
/**
 * PDF 转换组件
 * 支持两种模式：
 * - to-pdf：点击/拖拽上传 Word/Excel/PDF，可选加密或禁止复制，转换后下载
 * - to-word：点击/拖拽上传 PDF，转换为 Word (.docx) 后下载
 */
import { ref, computed } from 'vue'
import { convertToPdf, convertPdfToWord } from '@/api/pdf'
import { showToast } from '@/composables/useToast'

/** 组件模式：to-pdf 或 to-word */
const props = withDefaults(defineProps<{
  mode?: 'to-pdf' | 'to-word'
}>(), {
  mode: 'to-pdf',
})

// 是否 to-word 模式
const isToWord = computed(() => props.mode === 'to-word')

// ===== 上传状态 =====
const selectedFile = ref<File | null>(null)
const isDragging = ref(false)
const fileInput = ref<HTMLInputElement | null>(null)

// ===== 选项状态（仅 to-pdf 模式使用） =====
const encrypt = ref(false)
const disallowCopy = ref(false)
const password = ref('')

// ===== 转换状态 =====
const converting = ref(false)
const resultUrl = ref('')
const resultName = ref('')
const errorMsg = ref('')

// 支持的文件扩展名（根据模式切换）
const ACCEPTED_EXTS_TO_PDF = ['.doc', '.docx', '.xls', '.xlsx', '.pdf']
const ACCEPTED_EXTS_TO_WORD = ['.pdf']
const acceptedExts = computed(() => isToWord.value ? ACCEPTED_EXTS_TO_WORD : ACCEPTED_EXTS_TO_PDF)
const acceptAttr = computed(() => acceptedExts.value.join(','))
const hintLabel = computed(() =>
  isToWord.value
    ? '支持 PDF (.pdf) 格式'
    : '支持 Word(.doc/.docx)、Excel(.xls/.xlsx)、PDF 格式'
)

/** 文件类型图标 class */
function fileIconClass(name: string): string {
  const ext = name.split('.').pop()?.toLowerCase() ?? ''
  if (ext === 'pdf') return 'icon-pdf'
  if (['doc', 'docx'].includes(ext)) return 'icon-word'
  if (['xls', 'xlsx'].includes(ext)) return 'icon-excel'
  return 'icon-file'
}

/** 格式化文件大小 */
function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

/** 校验文件扩展名 */
function isValidFile(file: File): boolean {
  const ext = '.' + (file.name.split('.').pop() ?? '').toLowerCase()
  return acceptedExts.value.includes(ext)
}

/** 选择文件（通过 input） */
function onFileSelect(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  if (file) handleFile(file)
  input.value = '' // 清空，支持重复选择同一文件
}

/** 处理选中的文件 */
function handleFile(file: File) {
  if (!isValidFile(file)) {
    const label = isToWord.value ? '仅支持 PDF 文件' : '不支持的文件类型，仅支持 Word/Excel/PDF'
    showToast(label)
    return
  }
  selectedFile.value = file
  // 重置结果
  clearResult()
}

/** 拖拽进入 */
function onDragEnter(e: DragEvent) {
  e.preventDefault()
  isDragging.value = true
}

/** 拖拽离开 */
function onDragLeave(e: DragEvent) {
  e.preventDefault()
  const el = e.currentTarget as HTMLElement
  if (!el.contains(e.relatedTarget as Node)) {
    isDragging.value = false
  }
}

/** 拖拽放下 */
function onDrop(e: DragEvent) {
  e.preventDefault()
  isDragging.value = false
  const files = Array.from(e.dataTransfer?.files ?? [])
  const firstFile = files[0]
  if (!firstFile) return
  handleFile(firstFile)
}

/** 触发文件选择对话框 */
function triggerFileInput() {
  fileInput.value?.click()
}

/** 清除已选文件 */
function clearFile() {
  selectedFile.value = null
  clearResult()
}

/** 清除转换结果 */
function clearResult() {
  if (resultUrl.value) {
    URL.revokeObjectURL(resultUrl.value)
  }
  resultUrl.value = ''
  resultName.value = ''
  errorMsg.value = ''
}

/** 转换按钮是否可点击 */
const canConvert = computed(() => {
  if (!selectedFile.value || converting.value) return false
  // to-word 模式无需密码
  if (!isToWord.value && encrypt.value && !password.value) return false
  return true
})

/** 执行转换 */
async function handleConvert() {
  if (!selectedFile.value || !canConvert.value) return

  converting.value = true
  errorMsg.value = ''
  clearResult()

  try {
    let blob: Blob
    const baseName = selectedFile.value.name.replace(/\.[^.]+$/, '')

    if (isToWord.value) {
      blob = await convertPdfToWord(selectedFile.value)
      resultName.value = `${baseName}.docx`
    } else {
      blob = await convertToPdf({
        file: selectedFile.value,
        encrypt: encrypt.value,
        disallowCopy: disallowCopy.value,
        password: password.value,
      })
      resultName.value = `${baseName}.pdf`
    }

    resultUrl.value = URL.createObjectURL(blob)
    showToast('转换成功！')
  } catch (e) {
    errorMsg.value = (e as Error).message || '转换失败'
    showToast('转换失败：' + errorMsg.value)
  } finally {
    converting.value = false
  }
}

/** 下载转换结果 */
function downloadResult() {
  if (!resultUrl.value) return
  const a = document.createElement('a')
  a.href = resultUrl.value
  a.download = resultName.value
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
}
</script>

<template>
  <div class="ui-page ui-rollout pdf-converter">
    <header class="ui-page-header"><h2>{{ mode === 'to-word' ? 'PDF 转 Word' : '转换成 PDF' }}</h2></header>
    <!-- 上传区 -->
    <div
      class="upload-zone"
      :class="{ 'drag-active': isDragging, 'has-file': selectedFile }"
      @click="triggerFileInput"
      @dragenter="onDragEnter"
      @dragover.prevent
      @dragleave="onDragLeave"
      @drop="onDrop"
    >
      <input
        ref="fileInput"
        type="file"
        hidden
        :accept="acceptAttr"
        @change="onFileSelect"
      />

      <!-- 空状态 -->
      <template v-if="!selectedFile">
        <div class="upload-icon">
          <svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 24 24"
            fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
            <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
            <polyline points="17 8 12 3 7 8" />
            <line x1="12" y1="3" x2="12" y2="15" />
          </svg>
        </div>
        <p class="upload-text">点击或拖拽文件到此处上传</p>
        <p class="upload-hint">{{ hintLabel }}</p>
      </template>

      <!-- 已选文件 -->
      <template v-else>
        <div class="selected-file" @click.stop>
          <span class="file-type-icon" :class="fileIconClass(selectedFile.name)"></span>
          <div class="file-info">
            <span class="file-name">{{ selectedFile.name }}</span>
            <span class="file-size">{{ formatFileSize(selectedFile.size) }}</span>
          </div>
          <button class="file-remove-btn" type="button" @click.stop="clearFile">
            <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24"
              fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <line x1="18" y1="6" x2="6" y2="18" />
              <line x1="6" y1="6" x2="18" y2="18" />
            </svg>
          </button>
        </div>
      </template>
    </div>

    <!-- 选项区（仅 to-pdf 模式） -->
    <div v-if="!isToWord" class="pdf-options">
      <div class="option-section-title">转换选项</div>

      <!-- 加密 -->
      <label class="option-item">
        <input type="checkbox" v-model="encrypt" />
        <span class="option-label">加密 PDF（需要密码才能打开）</span>
      </label>
      <div v-if="encrypt" class="password-field">
        <input
          v-model="password"
          type="password"
          class="ui-field password-input"
          placeholder="请设置打开密码"
          autocomplete="new-password"
        />
      </div>

      <!-- 禁止复制 -->
      <label class="option-item">
        <input type="checkbox" v-model="disallowCopy" />
        <span class="option-label">禁止复制内容（允许打印，禁止提取文本）</span>
      </label>
    </div>

    <!-- 转换按钮 -->
    <button
      class="convert-btn ui-button ui-button-primary"
      type="button"
      :disabled="!canConvert"
      @click="handleConvert"
    >
      <svg v-if="!converting" xmlns="http://www.w3.org/2000/svg" width="20" height="20"
        viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"
        stroke-linecap="round" stroke-linejoin="round">
        <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
        <polyline points="14 2 14 8 20 8" />
      </svg>
      <span v-if="converting" class="convert-spinner"></span>
      <span>{{ converting ? '转换中...' : (isToWord ? '转换为 Word' : '转换为 PDF') }}</span>
    </button>

    <!-- 错误提示 -->
    <div v-if="errorMsg" class="convert-error">
      <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24"
        fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <circle cx="12" cy="12" r="10" />
        <line x1="12" y1="8" x2="12" y2="12" />
        <line x1="12" y1="16" x2="12.01" y2="16" />
      </svg>
      <span>{{ errorMsg }}</span>
    </div>

    <!-- 转换结果 -->
    <div v-if="resultUrl" class="convert-result">
      <div class="result-icon">
        <svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24"
          fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14" />
          <polyline points="22 4 12 14.01 9 11.01" />
        </svg>
      </div>
      <div class="result-info">
        <span class="result-title">转换成功！</span>
        <span class="result-name">{{ resultName }}</span>
      </div>
      <button class="download-btn" type="button" @click="downloadResult">
        <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24"
          fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
          <polyline points="7 10 12 15 17 10" />
          <line x1="12" y1="15" x2="12" y2="3" />
        </svg>
        <span>{{ isToWord ? '下载 Word' : '下载 PDF' }}</span>
      </button>
    </div>
  </div>
</template>

<style scoped>
.pdf-converter {
  padding: 8px 0;
}

/* ===== 上传区 ===== */
.upload-zone {
  border: 2px dashed var(--gray-300, #cbd5e1);
  border-radius: var(--radius-md, 12px);
  padding: 40px 24px;
  text-align: center;
  cursor: pointer;
  transition: all var(--transition-base, 250ms cubic-bezier(0.4, 0, 0.2, 1));
  background: var(--gray-50, #f8fafc);
}

.upload-zone:hover {
  border-color: var(--primary-400, #60a5fa);
  background: var(--primary-50, #eff6ff);
}

.upload-zone.drag-active {
  border-color: var(--primary-500, #3b82f6);
  background: var(--primary-100, #dbeafe);
  transform: scale(1.01);
}

.upload-zone.has-file {
  padding: 20px;
  cursor: default;
}

.upload-icon {
  color: var(--gray-400, #94a3b8);
  margin-bottom: 12px;
}

.upload-text {
  font-size: 15px;
  font-weight: 500;
  color: var(--gray-600, #475569);
}

.upload-hint {
  font-size: 13px;
  color: var(--gray-400, #94a3b8);
  margin-top: 4px;
}

/* ===== 已选文件 ===== */
.selected-file {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 16px;
  background: #fff;
  border-radius: var(--radius-sm, 8px);
  border: 1px solid var(--gray-200, #e2e8f0);
}

.file-type-icon {
  width: 36px;
  height: 36px;
  flex-shrink: 0;
  border-radius: 6px;
}

.file-type-icon.icon-pdf {
  background: #ef4444;
}
.file-type-icon.icon-word {
  background: #2563eb;
}
.file-type-icon.icon-excel {
  background: #16a34a;
}
.file-type-icon.icon-file {
  background: var(--gray-400, #94a3b8);
}

.file-info {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.file-name {
  font-size: 14px;
  font-weight: 500;
  color: var(--gray-700, #334155);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.file-size {
  font-size: 12px;
  color: var(--gray-400, #94a3b8);
}

.file-remove-btn {
  flex-shrink: 0;
  width: 28px;
  height: 28px;
  border: none;
  background: transparent;
  color: var(--gray-400, #94a3b8);
  cursor: pointer;
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all var(--transition-fast, 150ms);
}

.file-remove-btn:hover {
  background: var(--danger-50, #fef2f2);
  color: var(--danger-500, #ef4444);
}

/* ===== 选项区 ===== */
.pdf-options {
  margin-top: 20px;
  padding: 16px;
  background: var(--gray-50, #f8fafc);
  border-radius: var(--radius-sm, 8px);
}

.option-section-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--gray-500, #64748b);
  margin-bottom: 12px;
}

.option-item {
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  padding: 8px 0;
}

.option-item input[type='checkbox'] {
  width: 16px;
  height: 16px;
  accent-color: var(--primary-500, #3b82f6);
  cursor: pointer;
}

.option-label {
  font-size: 14px;
  color: var(--gray-600, #475569);
  user-select: none;
}

.password-field {
  margin: 4px 0 4px 24px;
}

.password-input {
  width: 100%;
  max-width: 280px;
  padding: 8px 12px;
  border: 1px solid var(--gray-300, #cbd5e1);
  border-radius: var(--radius-sm, 8px);
  font-size: 14px;
  outline: none;
  transition: border-color var(--transition-fast, 150ms);
}

.password-input:focus {
  border-color: var(--primary-500, #3b82f6);
}

/* ===== 转换按钮 ===== */
.convert-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  width: 100%;
  padding: 12px 24px;
  margin-top: 20px;
  border: none;
  border-radius: var(--radius-sm, 8px);
  background: var(--primary-600, #2563eb);
  color: #fff;
  font-size: 15px;
  font-weight: 500;
  cursor: pointer;
  transition: all var(--transition-fast, 150ms);
}

.convert-btn:hover:not(:disabled) {
  background: var(--primary-700, #1d4ed8);
  box-shadow: var(--shadow-md, 0 4px 6px -1px rgb(0 0 0 / 0.1));
}

.convert-btn:disabled {
  background: var(--gray-300, #cbd5e1);
  cursor: not-allowed;
}

.convert-spinner {
  width: 18px;
  height: 18px;
  border: 2px solid rgba(255, 255, 255, 0.3);
  border-top-color: #fff;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

/* ===== 错误提示 ===== */
.convert-error {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 16px;
  padding: 10px 14px;
  background: var(--danger-50, #fef2f2);
  border-radius: var(--radius-sm, 8px);
  color: var(--danger-600, #dc2626);
  font-size: 13px;
}

/* ===== 转换结果 ===== */
.convert-result {
  display: flex;
  align-items: center;
  gap: 14px;
  margin-top: 16px;
  padding: 16px;
  background: var(--success-50, #f0fdf4);
  border-radius: var(--radius-sm, 8px);
  border: 1px solid #bbf7d0;
}

.result-icon {
  color: var(--success-500, #22c55e);
  flex-shrink: 0;
}

.result-info {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.result-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--success-600, #16a34a);
}

.result-name {
  font-size: 13px;
  color: var(--gray-500, #64748b);
}

.download-btn {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 16px;
  border: none;
  border-radius: var(--radius-sm, 8px);
  background: var(--success-600, #16a34a);
  color: #fff;
  font-size: 14px;
  font-weight: 500;
  cursor: pointer;
  flex-shrink: 0;
  transition: all var(--transition-fast, 150ms);
}

.download-btn:hover {
  background: #15803d;
  box-shadow: var(--shadow-md, 0 4px 6px -1px rgb(0 0 0 / 0.1));
}
</style>
