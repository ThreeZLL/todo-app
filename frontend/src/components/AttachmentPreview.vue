<script setup lang="ts">
/**
 * 附件在线预览弹框
 * 支持：PDF（iframe）、图片（img）、Word(.docx，mammoth.js）、Excel(.xlsx/.csv，xlsx.js）
 * 不支持的格式提示下载
 */
import { ref, computed, watch } from 'vue'

interface Props {
  visible: boolean
  url: string          // 文件请求 URL（inline=true）
  fileName: string
  fileType: string     // 文件扩展名（小写）
}

const props = defineProps<Props>()
const emit = defineEmits<{
  (e: 'close'): void
}>()

// ---- 解析状态 ----
const loading = ref(false)
const errorMsg = ref('')
const wordHtml = ref('')                          // mammoth 转出的 HTML
const excelSheets = ref<{ name: string; rows: string[][] }[]>([])  // xlsx 解析的多 sheet
const activeSheet = ref(0)

/** 当前 sheet 的最大列数 */
const excelColCount = computed(() => {
  const sheet = excelSheets.value[activeSheet.value]
  if (!sheet) return 0
  return sheet.rows.reduce((max, row) => Math.max(max, row.length), 0)
})

// ---- 单元格选中 ----
const selectedRow = ref(-1)
const selectedCol = ref(-1)

/** 选中单元格地址（如 A1） */
const selectedAddr = computed(() => {
  if (selectedRow.value < 0 || selectedCol.value < 0) return ''
  return colToLetter(selectedCol.value) + (selectedRow.value + 1)
})

/** 选中单元格内容 */
const selectedContent = computed(() => {
  if (selectedRow.value < 0 || selectedCol.value < 0) return ''
  const sheet = excelSheets.value[activeSheet.value]
  const row = sheet?.rows[selectedRow.value]
  return row ? String(row[selectedCol.value] ?? '') : ''
})

/** 切换 sheet 时重置选中 */
function switchSheet(idx: number) {
  activeSheet.value = idx
  selectedRow.value = -1
  selectedCol.value = -1
}

/** 选中指定单元格 */
function selectCell(ri: number, ci: number) {
  selectedRow.value = ri
  selectedCol.value = ci
}

/** 键盘导航（方向键 / Tab / Enter） */
function onExcelKeydown(e: KeyboardEvent) {
  if (selectedRow.value < 0) return
  const maxRow = (excelSheets.value[activeSheet.value]?.rows.length ?? 1) - 1
  const maxCol = excelColCount.value - 1
  let handled = true
  switch (e.key) {
    case 'ArrowUp':
      if (selectedRow.value > 0) selectedRow.value--
      break
    case 'ArrowDown':
      if (selectedRow.value < maxRow) selectedRow.value++
      break
    case 'ArrowLeft':
      if (selectedCol.value > 0) selectedCol.value--
      break
    case 'ArrowRight':
      if (selectedCol.value < maxCol) selectedCol.value++
      break
    case 'Tab':
      if (e.shiftKey) {
        if (selectedCol.value > 0) selectedCol.value--
        else if (selectedRow.value > 0) { selectedRow.value--; selectedCol.value = maxCol }
      } else {
        if (selectedCol.value < maxCol) selectedCol.value++
        else if (selectedRow.value < maxRow) { selectedRow.value++; selectedCol.value = 0 }
      }
      break
    case 'Enter':
      if (e.shiftKey) {
        if (selectedRow.value > 0) selectedRow.value--
      } else {
        if (selectedRow.value < maxRow) selectedRow.value++
      }
      break
    default:
      handled = false
  }
  if (handled) e.preventDefault()
}

/** 列序号转 Excel 字母（0→A, 25→Z, 26→AA …） */
function colToLetter(col: number): string {
  let result = ''
  let n = col
  while (n >= 0) {
    result = String.fromCharCode(65 + (n % 26)) + result
    n = Math.floor(n / 26) - 1
  }
  return result
}

// ---- 工具函数 ----
/** 判断是否可在线预览 */
function canPreview(ext: string): boolean {
  return ['pdf', 'png', 'jpg', 'jpeg', 'gif', 'webp', 'docx', 'xlsx', 'xls', 'csv'].includes(ext)
}

/** 判断单元格值是否为数字（用于右对齐） */
function isNumeric(val: unknown): boolean {
  if (val === '' || val === null || val === undefined) return false
  const s = String(val).trim()
  if (s === '') return false
  // 排除百分比、日期等易误判格式
  if (/[/%a-zA-Z年月日时分秒]/.test(s)) return false
  const num = Number(s.replace(/,/g, ''))
  return !isNaN(num) && isFinite(num)
}

/** 获取文件 ArrayBuffer */
async function fetchBuffer(url: string): Promise<ArrayBuffer> {
  const resp = await fetch(url)
  if (!resp.ok) throw new Error(`请求失败 ${resp.status}`)
  return resp.arrayBuffer()
}

// ---- Word 解析 ----
async function loadWord(url: string) {
  loading.value = true
  errorMsg.value = ''
  wordHtml.value = ''
  try {
    const buf = await fetchBuffer(url)
    // 动态 import mammoth，避免打包时影响主包
    const mammoth = await import('mammoth')
    const result = await mammoth.convertToHtml({ arrayBuffer: buf })
    wordHtml.value = result.value
  } catch (e) {
    errorMsg.value = '文档解析失败：' + (e as Error).message
  } finally {
    loading.value = false
  }
}

// ---- Excel / CSV 解析 ----
async function loadExcel(url: string, ext: string) {
  loading.value = true
  errorMsg.value = ''
  excelSheets.value = []
  activeSheet.value = 0
  try {
    const buf = await fetchBuffer(url)
    const XLSX = await import('xlsx')
    let workbook: ReturnType<typeof XLSX.read>
    if (ext === 'csv') {
      const text = new TextDecoder('utf-8').decode(buf)
      workbook = XLSX.read(text, { type: 'string' })
    } else {
      workbook = XLSX.read(new Uint8Array(buf), { type: 'array' })
    }
    const sheets = workbook.SheetNames.map((name) => {
      const ws = workbook.Sheets[name]!
      // sheet_to_json 转为二维数组（含表头）
      const rows: string[][] = XLSX.utils.sheet_to_json(ws, { header: 1, defval: '' }) as string[][]
      return { name, rows }
    })
    excelSheets.value = sheets
  } catch (e) {
    errorMsg.value = '表格解析失败：' + (e as Error).message
  } finally {
    loading.value = false
  }
}

// ---- 监听 visible 变化，按类型加载 ----
watch(
  () => [props.visible, props.url, props.fileType] as [boolean, string, string],
  ([vis, url, ext]) => {
    if (!vis) {
      // 关闭时重置
      wordHtml.value = ''
      excelSheets.value = []
      errorMsg.value = ''
      loading.value = false
      selectedRow.value = -1
      selectedCol.value = -1
      return
    }
    if (['docx'].includes(ext)) {
      loadWord(url)
    } else if (['xlsx', 'xls', 'csv'].includes(ext)) {
      loadExcel(url, ext)
    }
    // pdf / 图片由模板直接渲染，无需 fetch
  },
  { immediate: false },
)
</script>

<template>
  <div v-if="visible" class="attachment-preview-overlay" @click.self="emit('close')">
    <div class="attachment-preview-modal">
      <!-- 标题栏 -->
      <div class="attachment-preview-header">
        <span class="attachment-preview-title">{{ fileName }}</span>
        <button class="attachment-preview-close" type="button" @click="emit('close')">×</button>
      </div>

      <!-- 内容区 -->
      <div class="attachment-preview-body">
        <!-- 加载中 -->
        <div v-if="loading" class="preview-loading">
          <div class="preview-spinner"></div>
          <span>正在解析文档，请稍候…</span>
        </div>

        <!-- 错误 -->
        <div v-else-if="errorMsg" class="preview-error">
          <svg xmlns="http://www.w3.org/2000/svg" width="40" height="40" viewBox="0 0 24 24"
            fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
            <circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/>
          </svg>
          <p>{{ errorMsg }}</p>
        </div>

        <!-- PDF -->
        <iframe
          v-else-if="fileType === 'pdf'"
          :src="url"
          class="attachment-preview-iframe"
          frameborder="0"
        ></iframe>

        <!-- 图片 -->
        <img
          v-else-if="['png', 'jpg', 'jpeg', 'gif', 'webp'].includes(fileType)"
          :src="url"
          class="attachment-preview-img"
          alt="附件预览"
        />

        <!-- Word（docx） -->
        <div
          v-else-if="fileType === 'docx' && wordHtml"
          class="preview-word-body"
          v-html="wordHtml"
        ></div>

        <!-- Excel / CSV -->
        <div v-else-if="['xlsx', 'xls', 'csv'].includes(fileType) && excelSheets.length > 0" class="preview-excel-body">
          <!-- 多 Sheet 切换 tab（单 sheet 不显示） -->
          <div v-if="excelSheets.length > 1" class="preview-excel-tabs">
            <button
              v-for="(sheet, idx) in excelSheets"
              :key="sheet.name"
              class="preview-excel-tab"
              :class="{ active: activeSheet === idx }"
              type="button"
              @click="switchSheet(idx)"
            >{{ sheet.name }}</button>
          </div>
          <!-- 公式栏 -->
          <div class="excel-formula-bar">
            <span class="excel-formula-addr">{{ selectedAddr || '—' }}</span>
            <span class="excel-formula-sep"></span>
            <span class="excel-formula-content">{{ selectedContent }}</span>
          </div>
          <div class="preview-excel-scroll" tabindex="0" @keydown="onExcelKeydown">
            <table class="preview-excel-table">
              <thead>
                <tr>
                  <th class="excel-corner"></th>
                  <th
                    v-for="ci in excelColCount"
                    :key="ci"
                    :class="{ 'excel-col-active': selectedCol === ci - 1 }"
                  >{{ colToLetter(ci - 1) }}</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="(row, ri) in excelSheets[activeSheet]?.rows"
                  :key="ri"
                  :class="{ 'excel-header-row': ri === 0 }"
                >
                  <td
                    class="excel-row-num"
                    :class="{ 'excel-row-active': selectedRow === ri }"
                  >{{ ri + 1 }}</td>
                  <td
                    v-for="(cell, ci) in row"
                    :key="ci"
                    :class="{
                      'excel-cell-num': isNumeric(cell),
                      'excel-cell-selected': selectedRow === ri && selectedCol === ci,
                    }"
                    @click="selectCell(ri, ci)"
                  >{{ cell }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <!-- 不支持预览 -->
        <div v-else-if="!canPreview(fileType)" class="preview-unsupported">
          <svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 24 24"
            fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
            <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/>
            <polyline points="14 2 14 8 20 8"/>
          </svg>
          <p>该文件格式（.{{ fileType }}）暂不支持在线预览</p>
          <p class="preview-unsupported-hint">请使用下载按钮保存到本地后查看</p>
        </div>
      </div>
    </div>
  </div>
</template>
