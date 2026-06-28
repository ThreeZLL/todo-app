<script setup lang="ts">
/**
 * 附件在线预览弹框
 * 支持：PDF（iframe）、图片（img）、Word(.docx，mammoth.js）、Excel(.xlsx/.csv，xlsx.js）
 * 不支持的格式提示下载
 */
import { ref, computed, watch, onBeforeUnmount, nextTick } from 'vue'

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
const excelSheets = ref<{ name: string; rows: string[][]; startRow: number; startCol: number }[]>([])  // xlsx 解析的多 sheet
const activeSheet = ref(0)
const excelImageMap = ref<Record<string, { name: string; url: string }>>({})  // key: "sheetIdx_row_col"
const excelUnplacedImages = ref<{ name: string; url: string }[]>([])  // 未定位的图片
const excelColumnWidths = ref<Record<number, number[]>>({})
const excelFillWidth = ref(true)
const excelViewportWidth = ref(0)
const excelScrollRef = ref<HTMLElement | null>(null)
const lightboxUrl = ref('')  // 大图灯箱
const isFullscreen = ref(false)

// 用于 iframe / img 预览的 blob URL（PDF / 图片需走带认证的 fetch 后转 blob）
const blobUrl = ref('')

const EXCEL_MIN_COL_WIDTH = 72
const EXCEL_MAX_COL_WIDTH = 260
const EXCEL_DEFAULT_COL_WIDTH = 120
const EXCEL_CHAR_WIDTH = 8

type ExcelResizeState = {
  sheetIndex: number
  colIndex: number
  startX: number
  startWidth: number
}

const excelResizeState = ref<ExcelResizeState | null>(null)
let excelResizeObserver: ResizeObserver | null = null

/** 释放上一个 blobUrl */
function revokeBlobUrl() {
  if (blobUrl.value) {
    URL.revokeObjectURL(blobUrl.value)
    blobUrl.value = ''
  }
}

function toggleFullscreen(): void {
  isFullscreen.value = !isFullscreen.value
  nextTick(updateExcelViewportWidth)
}

function updateExcelViewportWidth(): void {
  excelViewportWidth.value = excelScrollRef.value?.clientWidth ?? 0
}

function toggleExcelFillWidth(): void {
  excelFillWidth.value = !excelFillWidth.value
  nextTick(updateExcelViewportWidth)
}

/** 带认证的 fetch：从 localStorage 读取 access_token 并注入 Authorization 头 */
async function authFetch(input: RequestInfo | URL, init: RequestInit = {}): Promise<Response> {
  const token = localStorage.getItem('access_token')
  const headers = new Headers(init.headers || {})
  if (token) headers.set('Authorization', `Bearer ${token}`)
  return fetch(input, { ...init, headers })
}

/** 当前 sheet 的最大列数 */
const excelColCount = computed(() => {
  const sheet = excelSheets.value[activeSheet.value]
  if (!sheet) return 0
  return sheet.rows.reduce((max, row) => Math.max(max, row.length), 0)
})

const canToggleFullscreen = computed(() => ['doc', 'docx', 'xlsx', 'xls', 'csv'].includes(props.fileType))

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
  nextTick(updateExcelViewportWidth)
}

function clampExcelColWidth(width: number): number {
  return Math.max(EXCEL_MIN_COL_WIDTH, Math.min(EXCEL_MAX_COL_WIDTH, Math.round(width)))
}

function estimateExcelCellWidth(value: unknown): number {
  const text = String(value ?? '')
  if (!text) return EXCEL_MIN_COL_WIDTH
  const normalized = text.replace(/\s+/g, ' ')
  let weight = 0
  for (const char of normalized.slice(0, 80)) {
    weight += /[\u4e00-\u9fff]/.test(char) ? 2 : 1
  }
  return clampExcelColWidth(weight * EXCEL_CHAR_WIDTH + 28)
}

function buildExcelColumnWidths(rows: string[][]): number[] {
  const colCount = rows.reduce((max, row) => Math.max(max, row.length), 0)
  const widths = Array.from({ length: colCount }, () => EXCEL_DEFAULT_COL_WIDTH)
  rows.slice(0, 200).forEach((row) => {
    for (let ci = 0; ci < colCount; ci += 1) {
      widths[ci] = Math.max(widths[ci] ?? EXCEL_DEFAULT_COL_WIDTH, estimateExcelCellWidth(row[ci] ?? ''))
    }
  })
  return widths.map((width) => clampExcelColWidth(width ?? EXCEL_DEFAULT_COL_WIDTH))
}

function getExcelColWidth(ci: number): number {
  const baseWidths = excelColumnWidths.value[activeSheet.value] ?? []
  const baseWidth = baseWidths[ci] ?? EXCEL_DEFAULT_COL_WIDTH
  if (!excelFillWidth.value || excelViewportWidth.value <= 0 || baseWidths.length === 0) return baseWidth

  const rowNumWidth = 36
  const availableWidth = Math.max(0, excelViewportWidth.value - rowNumWidth)
  const naturalWidth = baseWidths.reduce((sum, width) => sum + (width ?? EXCEL_DEFAULT_COL_WIDTH), 0)
  if (naturalWidth >= availableWidth) return baseWidth

  const extraWidth = (availableWidth - naturalWidth) / baseWidths.length
  return Math.round(baseWidth + extraWidth)
}

function getExcelColStyle(ci: number): Record<string, string> {
  const width = getExcelColWidth(ci)
  const pixelWidth = width + 'px'
  return { width: pixelWidth, minWidth: pixelWidth, maxWidth: pixelWidth }
}

function setExcelColWidth(sheetIndex: number, colIndex: number, width: number): void {
  const next = { ...excelColumnWidths.value }
  const current = [...(next[sheetIndex] || [])]
  current[colIndex] = clampExcelColWidth(width)
  next[sheetIndex] = current
  excelColumnWidths.value = next
  nextTick(updateExcelViewportWidth)
}

function autoFitColumn(colIndex: number): void {
  const sheet = excelSheets.value[activeSheet.value]
  if (!sheet) return
  const width = sheet.rows.reduce((max, row) => Math.max(max, estimateExcelCellWidth(row[colIndex] ?? '')), EXCEL_MIN_COL_WIDTH)
  setExcelColWidth(activeSheet.value, colIndex, width)
}

function onExcelResizeMove(e: MouseEvent): void {
  const state = excelResizeState.value
  if (!state) return
  setExcelColWidth(state.sheetIndex, state.colIndex, state.startWidth + e.clientX - state.startX)
}

function stopExcelColumnResize(): void {
  if (!excelResizeState.value) return
  excelResizeState.value = null
  window.removeEventListener('mousemove', onExcelResizeMove)
  window.removeEventListener('mouseup', stopExcelColumnResize)
}

function startExcelColumnResize(e: MouseEvent, colIndex: number): void {
  stopExcelColumnResize()
  excelFillWidth.value = false
  excelResizeState.value = {
    sheetIndex: activeSheet.value,
    colIndex,
    startX: e.clientX,
    startWidth: getExcelColWidth(colIndex),
  }
  window.addEventListener('mousemove', onExcelResizeMove)
  window.addEventListener('mouseup', stopExcelColumnResize)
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
  return ['pdf', 'png', 'jpg', 'jpeg', 'gif', 'webp', 'doc', 'docx', 'xlsx', 'xls', 'csv'].includes(ext)
}

function sanitizeHtml(html: string): string {
  const doc = new DOMParser().parseFromString(html, 'text/html')
  doc.querySelectorAll('script, style, link, meta, iframe, object, embed').forEach((node) => node.remove())
  doc.body.querySelectorAll('*').forEach((node) => {
    for (const attr of Array.from(node.attributes)) {
      const name = attr.name.toLowerCase()
      const value = attr.value.trim().toLowerCase()
      if (name.startsWith('on') || value.startsWith('javascript:') || value.startsWith('data:text/html')) {
        node.removeAttribute(attr.name)
      }
    }
  })
  return doc.body.innerHTML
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

/** 获取文件 ArrayBuffer（带认证） */
async function fetchBuffer(url: string): Promise<ArrayBuffer> {
  const resp = await authFetch(url)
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
    const mammoth = await import('mammoth')
    const result = await mammoth.convertToHtml({ arrayBuffer: buf })
    wordHtml.value = sanitizeHtml(result.value)
  } catch (e) {
    errorMsg.value = '文档解析失败：' + (e as Error).message
  } finally {
    loading.value = false
  }
}

// ---- .doc 解析（后端 Word COM 转 HTML）----
async function loadDoc(url: string) {
  loading.value = true
  errorMsg.value = ''
  wordHtml.value = ''
  try {
    // url 形如 /api/v1/.../attachments/{id}?inline=true
    // 改为 /api/v1/.../attachments/{id}/doc-html
    const docHtmlUrl = url.replace(/\?inline=true$/, '') + '/doc-html'
    const resp = await authFetch(docHtmlUrl)
    if (!resp.ok) {
      const err = await resp.json().catch(() => ({ detail: resp.statusText }))
      throw new Error(err.detail || `请求失败 ${resp.status}`)
    }
    wordHtml.value = sanitizeHtml(await resp.text())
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
  excelImageMap.value = {}
  excelUnplacedImages.value = []
  excelColumnWidths.value = {}
  lightboxUrl.value = ''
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
      const rows: string[][] = XLSX.utils.sheet_to_json(ws, { header: 1, defval: '' }) as string[][]
      // 计算工作表的起始行列偏移量（xlsx.js 会根据 !ref 裁剪数据）
      let startRow = 0
      let startCol = 0
      if (ws['!ref']) {
        const range = XLSX.utils.decode_range(ws['!ref'])
        startRow = range.s.r
        startCol = range.s.c
      }
      return { name, rows, startRow, startCol }
    })
    excelSheets.value = sheets
    excelColumnWidths.value = Object.fromEntries(sheets.map((sheet, idx) => [idx, buildExcelColumnWidths(sheet.rows)]))
    nextTick(updateExcelViewportWidth)
    // 提取内嵌图片（后端提取并转换 EMF/WMF）
    if (ext === 'xlsx') {
      extractExcelImages(url)
    }
  } catch (e) {
    errorMsg.value = '表格解析失败：' + (e as Error).message
  } finally {
    loading.value = false
  }
}

/** 从后端提取 xlsx 内嵌图片（含位置信息 + EMF/WMF 转 PNG） */
async function extractExcelImages(url: string) {
  try {
    const imgUrl = url.replace(/\?inline=true$/, '') + '/excel-images'
    const resp = await authFetch(imgUrl)
    if (!resp.ok) return
    const data = await resp.json()
    // 有位置的图片：构建 map
    const map: Record<string, { name: string; url: string }> = {}
    for (const [sheetIdx, imgs] of Object.entries(data.sheetImages ?? {})) {
      for (const img of imgs as { name: string; dataUrl: string; row: number; col: number }[]) {
        map[`${sheetIdx}_${img.row}_${img.col}`] = { name: img.name, url: img.dataUrl }
      }
    }
    excelImageMap.value = map
    // 未定位的图片
    excelUnplacedImages.value = (data.unplaced ?? []).map((img: { name: string; dataUrl: string }) => ({
      name: img.name,
      url: img.dataUrl,
    }))
  } catch {
    // 图片提取失败不影响表格展示
  }
}

/** 获取单元格图片 */
function getCellImage(ri: number, ci: number): { name: string; url: string } | null {
  const sheet = excelSheets.value[activeSheet.value]
  if (!sheet) return null
  // xlsx.js 的 sheet_to_json 会根据 !ref 裁剪数据，需加上起始偏移量
  const actualRow = sheet.startRow + ri
  const actualCol = sheet.startCol + ci
  const key = `${activeSheet.value}_${actualRow}_${actualCol}`
  return excelImageMap.value[key] ?? null
}

/** 打开大图灯箱 */
function openLightbox(url: string) {
  lightboxUrl.value = url
}

// ---- 监听 visible 变化，按类型加载 ----
watch(
  excelScrollRef,
  (el) => {
    excelResizeObserver?.disconnect()
    excelResizeObserver = null
    if (el) {
      excelResizeObserver = new ResizeObserver(updateExcelViewportWidth)
      excelResizeObserver.observe(el)
      nextTick(updateExcelViewportWidth)
    }
  },
)

watch(
  () => [props.visible, props.url, props.fileType] as [boolean, string, string],
  async ([vis, url, ext]) => {
    if (!vis) {
      // 关闭时重置
      wordHtml.value = ''
      excelSheets.value = []
      excelImageMap.value = {}
      excelUnplacedImages.value = []
      excelColumnWidths.value = {}
      lightboxUrl.value = ''
      isFullscreen.value = false
      excelFillWidth.value = true
      excelViewportWidth.value = 0
      errorMsg.value = ''
      loading.value = false
      selectedRow.value = -1
      selectedCol.value = -1
      stopExcelColumnResize()
      revokeBlobUrl()
      return
    }
    if (['docx'].includes(ext)) {
      loadWord(url)
    } else if (['doc'].includes(ext)) {
      loadDoc(url)
    } else if (['xlsx', 'xls', 'csv'].includes(ext)) {
      loadExcel(url, ext)
    } else if (['pdf', 'png', 'jpg', 'jpeg', 'gif', 'webp'].includes(ext)) {
      // PDF / 图片：走带认证的 fetch 拉 blob，再转 blob URL 给 iframe / img
      revokeBlobUrl()
      loading.value = true
      errorMsg.value = ''
      try {
        const resp = await authFetch(url)
        if (!resp.ok) {
          throw new Error(`请求失败 ${resp.status}`)
        }
        const blob = await resp.blob()
        blobUrl.value = URL.createObjectURL(blob)
      } catch (e) {
        errorMsg.value = '文件加载失败：' + (e as Error).message
      } finally {
        loading.value = false
      }
    }
  },
  { immediate: false },
)

window.addEventListener('resize', updateExcelViewportWidth)

onBeforeUnmount(() => {
  stopExcelColumnResize()
  excelResizeObserver?.disconnect()
  window.removeEventListener('resize', updateExcelViewportWidth)
})
</script>

<template>
  <div v-if="visible" class="attachment-preview-overlay" @click.self="emit('close')">
    <div class="attachment-preview-modal" :class="{ fullscreen: isFullscreen }">
      <!-- 标题栏 -->
      <div class="attachment-preview-header">
        <span class="attachment-preview-title">{{ fileName }}</span>
        <div class="attachment-preview-actions">
          <button
            v-if="canToggleFullscreen"
            class="attachment-preview-action"
            type="button"
            :title="isFullscreen ? 'Exit fullscreen' : 'Fullscreen'"
            :aria-label="isFullscreen ? 'Exit fullscreen' : 'Fullscreen'"
            @click="toggleFullscreen"
          >
            <svg v-if="!isFullscreen" xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M8 3H5a2 2 0 0 0-2 2v3"/><path d="M21 8V5a2 2 0 0 0-2-2h-3"/><path d="M3 16v3a2 2 0 0 0 2 2h3"/><path d="M16 21h3a2 2 0 0 0 2-2v-3"/></svg>
            <svg v-else xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M8 3v3a2 2 0 0 1-2 2H3"/><path d="M21 8h-3a2 2 0 0 1-2-2V3"/><path d="M3 16h3a2 2 0 0 1 2 2v3"/><path d="M16 21v-3a2 2 0 0 1 2-2h3"/></svg>
          </button>
          <button class="attachment-preview-close" type="button" aria-label="Close" @click="emit('close')"><svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg></button>
        </div>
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
          v-else-if="fileType === 'pdf' && blobUrl"
          :src="blobUrl"
          class="attachment-preview-iframe"
          frameborder="0"
        ></iframe>

        <!-- 图片 -->
        <img
          v-else-if="['png', 'jpg', 'jpeg', 'gif', 'webp'].includes(fileType) && blobUrl"
          :src="blobUrl"
          class="attachment-preview-img"
          alt="附件预览"
        />

        <!-- Word（doc / docx） -->
        <div
          v-else-if="['doc', 'docx'].includes(fileType) && wordHtml"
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
            <button
              class="excel-fill-toggle"
              type="button"
              :class="{ active: excelFillWidth }"
              title="Fit width"
              @click="toggleExcelFillWidth"
            >{{ excelFillWidth ? 'Fit' : 'Auto' }}</button>
            <span class="excel-formula-addr">{{ selectedAddr || '—' }}</span>
            <span class="excel-formula-sep"></span>
            <span class="excel-formula-content">{{ selectedContent }}</span>
          </div>
          <div ref="excelScrollRef" class="preview-excel-scroll" tabindex="0" @keydown="onExcelKeydown">
            <table class="preview-excel-table">
              <colgroup>
                <col class="excel-row-num-col" />
                <col
                  v-for="ci in excelColCount"
                  :key="ci"
                  :style="getExcelColStyle(ci - 1)"
                />
              </colgroup>
              <thead>
                <tr>
                  <th class="excel-corner"></th>
                  <th
                    v-for="ci in excelColCount"
                    :key="ci"
                    :class="{ 'excel-col-active': selectedCol === ci - 1 }"
                    :style="getExcelColStyle(ci - 1)"
                  >
                    <span>{{ colToLetter(ci - 1) }}</span>
                    <span
                      class="excel-col-resizer"
                      @mousedown.stop.prevent="startExcelColumnResize($event, ci - 1)"
                      @dblclick.stop.prevent="autoFitColumn(ci - 1)"
                    ></span>
                  </th>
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
                    v-for="ci in excelColCount"
                    :key="ci"
                    :style="getExcelColStyle(ci - 1)"
                    :class="{
                      'excel-cell-num': isNumeric(row[ci - 1]),
                      'excel-cell-selected': selectedRow === ri && selectedCol === ci - 1,
                      'excel-cell-has-img': !!getCellImage(ri, ci - 1),
                    }"
                    @click="selectCell(ri, ci - 1)"
                  >
                    <img v-if="getCellImage(ri, ci - 1)"
                      :src="getCellImage(ri, ci - 1)!.url"
                      :alt="getCellImage(ri, ci - 1)!.name"
                      class="excel-cell-img"
                      @click.stop="openLightbox(getCellImage(ri, ci - 1)!.url)"
                    />
                    <template v-else>{{ row[ci - 1] ?? '' }}</template>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <!-- 未定位的内嵌图片 -->
          <div v-if="excelUnplacedImages.length > 0" class="excel-images-section">
            <div class="excel-images-title">其他内嵌图片（{{ excelUnplacedImages.length }}）</div>
            <div class="excel-images-grid">
              <div v-for="(img, idx) in excelUnplacedImages" :key="idx" class="excel-image-item">
                <img :src="img.url" :alt="img.name" loading="lazy" @click="openLightbox(img.url)" />
              </div>
            </div>
          </div>
        </div>
        <!-- 大图灯箱 -->
        <div v-if="lightboxUrl" class="excel-lightbox" @click="lightboxUrl = ''">
          <img :src="lightboxUrl" class="excel-lightbox-img" alt="大图预览" />
          <button class="excel-lightbox-close" type="button" @click.stop="lightboxUrl = ''">×</button>
        </div>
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
