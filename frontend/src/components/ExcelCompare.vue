<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { showToast } from '@/composables/useToast'

type Side = 'left' | 'right'
type CellValue = string | number | boolean | null
type DiffType = 'same' | 'modified' | 'added' | 'removed'

interface LoadedWorkbook {
  fileName: string
  sheetNames: string[]
  sheets: Record<string, CellValue[][]>
}

const leftWorkbook = ref<LoadedWorkbook | null>(null)
const rightWorkbook = ref<LoadedWorkbook | null>(null)
const leftSheet = ref('')
const rightSheet = ref('')
const leftDragging = ref(false)
const rightDragging = ref(false)
const dragDepth: Record<Side, number> = { left: 0, right: 0 }
const leftLoading = ref(false)
const rightLoading = ref(false)
const compared = ref(false)
const leftInput = ref<HTMLInputElement | null>(null)
const rightInput = ref<HTMLInputElement | null>(null)
const isFullscreen = ref(false)
const leftKeyColumn = ref<number | null>(null)
const rightKeyColumn = ref<number | null>(null)

const leftRows = computed(() => leftWorkbook.value?.sheets[leftSheet.value] ?? [])
const rightRows = computed(() => rightWorkbook.value?.sheets[rightSheet.value] ?? [])
const leftColumnCount = computed(() => Math.max(0, ...leftRows.value.map((row) => row.length)))
const rightColumnCount = computed(() => Math.max(0, ...rightRows.value.map((row) => row.length)))
const alignedRows = computed(() => {
  if (leftKeyColumn.value === null || rightKeyColumn.value === null) {
    const rows = Math.max(leftRows.value.length, rightRows.value.length)
    return Array.from({ length: rows }, (_, index) => ({ left: leftRows.value[index] as CellValue[] | undefined, right: rightRows.value[index] as CellValue[] | undefined }))
  }
  const rightMap = new Map<string, CellValue[]>()
  const usedRight = new Set<number>()
  rightRows.value.forEach((row, index) => {
    const key = cellText(row[rightKeyColumn.value!]).trim()
    if (key && !rightMap.has(key)) rightMap.set(key, row)
  })
  const rows: Array<{ left: CellValue[] | undefined; right: CellValue[] | undefined }> = leftRows.value.map((left) => {
    const key = cellText(left[leftKeyColumn.value!]).trim()
    const right = key ? rightMap.get(key) : undefined
    if (right) usedRight.add(rightRows.value.indexOf(right))
    return { left, right }
  })
  rightRows.value.forEach((right, index) => {
    if (!usedRight.has(index)) rows.push({ left: undefined, right })
  })
  return rows
})
const rowCount = computed(() => alignedRows.value.length)
const columnCount = computed(() => Math.max(leftColumnCount.value, rightColumnCount.value))
const leftColumnOptions = computed(() => Array.from({ length: leftColumnCount.value }, (_, index) => index))
const rightColumnOptions = computed(() => Array.from({ length: rightColumnCount.value }, (_, index) => index))
const canCompare = computed(() => Boolean(leftWorkbook.value && rightWorkbook.value && leftSheet.value && rightSheet.value))

const summary = computed(() => {
  const result = { modified: 0, added: 0, removed: 0 }
  for (let row = 0; row < rowCount.value; row += 1) {
    for (let column = 0; column < columnCount.value; column += 1) {
      const type = cellDiffType(row, column)
      if (type !== 'same') result[type] += 1
    }
  }
  return result
})

watch([leftSheet, rightSheet], () => {
  compared.value = false
})

function cellText(value: CellValue | undefined) {
  return value === null || value === undefined ? '' : String(value)
}

function cellDiffType(row: number, column: number): DiffType {
  const left = cellText(alignedRows.value[row]?.left?.[column])
  const right = cellText(alignedRows.value[row]?.right?.[column])
  if (left === right) return 'same'
  if (left === '') return 'added'
  if (right === '') return 'removed'
  return 'modified'
}

function columnName(index: number) {
  let value = index + 1
  let name = ''
  while (value > 0) {
    const remainder = (value - 1) % 26
    name = String.fromCharCode(65 + remainder) + name
    value = Math.floor((value - 1) / 26)
  }
  return name
}

function triggerFile(side: Side) {
  ;(side === 'left' ? leftInput.value : rightInput.value)?.click()
}

function setDragging(side: Side, value: boolean) {
  if (side === 'left') leftDragging.value = value
  else rightDragging.value = value
}

function onDragEnter(event: DragEvent, side: Side) {
  if (!event.dataTransfer?.types.includes('Files')) return
  dragDepth[side] += 1
  setDragging(side, true)
}

function onDragOver(event: DragEvent, side: Side) {
  if (!event.dataTransfer?.types.includes('Files')) return
  event.dataTransfer.dropEffect = 'copy'
  setDragging(side, true)
}

function onDragLeave(event: DragEvent, side: Side) {
  dragDepth[side] = Math.max(0, dragDepth[side] - 1)
  const container = event.currentTarget as HTMLElement
  const stillInside = event.relatedTarget instanceof Node && container.contains(event.relatedTarget)
  if (!stillInside && dragDepth[side] === 0) setDragging(side, false)
}

function resetDragState(side: Side) {
  dragDepth[side] = 0
  setDragging(side, false)
}

function setLoading(side: Side, value: boolean) {
  if (side === 'left') leftLoading.value = value
  else rightLoading.value = value
}

async function readWorkbook(file: File, side: Side) {
  const extension = '.' + (file.name.split('.').pop() ?? '').toLowerCase()
  if (!['.xlsx', '.xls', '.csv'].includes(extension)) {
    showToast('浠呮敮鎸?.xlsx銆?xls 鎴?.csv 鏂囦欢')
    return
  }

  setLoading(side, true)
  try {
    const XLSX = await import('xlsx')
    const workbook = XLSX.read(await file.arrayBuffer(), {
      type: 'array',
      cellDates: true,
      cellFormula: true,
    })
    const sheets: Record<string, CellValue[][]> = {}
    let truncated = false

    for (const sheetName of workbook.SheetNames) {
      const sheet = workbook.Sheets[sheetName]
      if (!sheet) continue
      const range = sheet['!ref'] ? XLSX.utils.decode_range(sheet['!ref']) : null
      if (!range) {
        sheets[sheetName] = []
        continue
      }

      const lastRow = Math.min(range.e.r, 1999)
      const lastColumn = Math.min(range.e.c, 99)
      if (range.e.r > lastRow || range.e.c > lastColumn) truncated = true
      const rows: CellValue[][] = []

      for (let row = range.s.r; row <= lastRow; row += 1) {
        const values: CellValue[] = []
        for (let column = range.s.c; column <= lastColumn; column += 1) {
          const cell = sheet[XLSX.utils.encode_cell({ r: row, c: column })]
          if (!cell) {
            values.push('')
          } else if (cell.f) {
            values.push('=' + cell.f)
          } else {
            values.push(XLSX.utils.format_cell(cell))
          }
        }
        while (values.length > 0 && cellText(values[values.length - 1]) === '') values.pop()
        rows.push(values)
      }
      while (rows.length > 0 && rows[rows.length - 1]?.length === 0) rows.pop()
      sheets[sheetName] = rows
    }

    const loaded: LoadedWorkbook = {
      fileName: file.name,
      sheetNames: workbook.SheetNames,
      sheets,
    }

    if (side === 'left') {
      leftWorkbook.value = loaded
      leftSheet.value = loaded.sheetNames[0] ?? ''
      if (rightWorkbook.value?.sheetNames.includes(leftSheet.value)) rightSheet.value = leftSheet.value
    } else {
      rightWorkbook.value = loaded
      rightSheet.value = leftSheet.value && loaded.sheetNames.includes(leftSheet.value)
        ? leftSheet.value
        : (loaded.sheetNames[0] ?? '')
    }
    if (truncated) showToast('表格较大，当前最多比对前 2000 行、100 列', 1200)
    else showToast(file.name + ' 读取成功', 800)
  } catch (error) {
    showToast('Excel 读取失败：' + (error instanceof Error ? error.message : String(error)))
  } finally {
    setLoading(side, false)
  }
}

function onFileSelect(event: Event, side: Side) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (file) void readWorkbook(file, side)
  input.value = ''
}

function onDrop(event: DragEvent, side: Side) {
  event.preventDefault()
  event.stopPropagation()
  resetDragState(side)

  const dataTransfer = event.dataTransfer
  const files = dataTransfer ? Array.from(dataTransfer.files) : []
  if (dataTransfer) {
    for (const item of Array.from(dataTransfer.items)) {
      const itemFile = item.kind === 'file' ? item.getAsFile() : null
      if (itemFile && !files.some((file) => file.name === itemFile.name && file.size === itemFile.size)) {
        files.push(itemFile)
      }
    }
  }

  const file = files.find((candidate) => /\.(xlsx|xls|csv)$/i.test(candidate.name))
  if (file) {
    void readWorkbook(file, side)
  } else {
    showToast('鏈娴嬪埌 Excel 鏂囦欢锛岃鎷栧叆 .xlsx銆?xls 鎴?.csv 鏂囦欢')
  }
}

function clearSide(side: Side) {
  if (side === 'left') {
    leftWorkbook.value = null
    leftSheet.value = ''
  } else {
    rightWorkbook.value = null
    rightSheet.value = ''
  }
  compared.value = false
}

function compareWorkbooks() {
  if (!canCompare.value) return
  if ((leftKeyColumn.value === null) !== (rightKeyColumn.value === null)) {
    showToast('按关键列匹配时，请同时选择左右两侧关键列')
    return
  }
  compared.value = true
}

function toggleFullscreen() {
  isFullscreen.value = !isFullscreen.value
}

function resetAll() {
  leftWorkbook.value = null
  rightWorkbook.value = null
  leftSheet.value = ''
  rightSheet.value = ''
  compared.value = false
}
</script>

<template>
  <section class="excel-compare" :class="{ 'is-compared': compared, 'is-fullscreen': isFullscreen }">
    <div class="excel-intro">
      <div>
        <h3>Excel 表格比对</h3>
        <p>左侧为主版本（基准），可按行号或关键列对齐单元格。</p>
      </div>
      <div class="excel-legend">
        <span><i class="legend-dot removed"></i>删除</span>
        <span><i class="legend-dot modified"></i>修改</span>
        <span><i class="legend-dot added"></i>新增</span>
      </div>
    </div>

    <div v-if="!compared" class="upload-grid">
      <article class="upload-pane" :class="{ dragging: leftDragging }" @dragenter.prevent.stop="onDragEnter($event, 'left')" @dragover.prevent.stop="onDragOver($event, 'left')" @dragleave.prevent.stop="onDragLeave($event, 'left')" @drop.prevent.stop="onDrop($event, 'left')">
        <header>
          <div><span class="pane-index">1</span><strong>主版本</strong><span class="baseline-badge">基准</span></div>
          <div class="pane-actions">
            <button type="button" @click="triggerFile('left')">选择文件</button>
            <button type="button" @click="clearSide('left')">清空</button>
          </div>
        </header>
        <input ref="leftInput" type="file" hidden accept=".xlsx,.xls,.csv" @change="onFileSelect($event, 'left')" />
        <div v-if="leftLoading" class="upload-status">正在读取表格…</div>
        <div v-else-if="leftWorkbook" class="loaded-workbook">
          <div class="file-card"><strong>{{ leftWorkbook.fileName }}</strong><span>{{ leftWorkbook.sheetNames.length }} 个工作表</span></div>
          <label class="sheet-select">选择工作表
            <select v-model="leftSheet">
              <option v-for="name in leftWorkbook.sheetNames" :key="name" :value="name">{{ name }}</option>
            </select>
          </label>
        </div>
        <button v-else class="drop-zone" type="button" @click="triggerFile('left')">
          <span class="excel-icon">X</span>
          <strong>拖入主版本 Excel</strong>
          <small>支持 .xlsx、.xls、.csv</small>
        </button>
        <div v-if="leftDragging" class="drop-mask">松开以读取表格</div>
      </article>

      <article class="upload-pane" :class="{ dragging: rightDragging }" @dragenter.prevent.stop="onDragEnter($event, 'right')" @dragover.prevent.stop="onDragOver($event, 'right')" @dragleave.prevent.stop="onDragLeave($event, 'right')" @drop.prevent.stop="onDrop($event, 'right')">
        <header>
          <div><span class="pane-index">2</span><strong>对比版本</strong></div>
          <div class="pane-actions">
            <button type="button" @click="triggerFile('right')">选择文件</button>
            <button type="button" @click="clearSide('right')">清空</button>
          </div>
        </header>
        <input ref="rightInput" type="file" hidden accept=".xlsx,.xls,.csv" @change="onFileSelect($event, 'right')" />
        <div v-if="rightLoading" class="upload-status">正在读取表格…</div>
        <div v-else-if="rightWorkbook" class="loaded-workbook">
          <div class="file-card"><strong>{{ rightWorkbook.fileName }}</strong><span>{{ rightWorkbook.sheetNames.length }} 个工作表</span></div>
          <label class="sheet-select">选择工作表
            <select v-model="rightSheet">
              <option v-for="name in rightWorkbook.sheetNames" :key="name" :value="name">{{ name }}</option>
            </select>
          </label>
        </div>
        <button v-else class="drop-zone" type="button" @click="triggerFile('right')">
          <span class="excel-icon">X</span>
          <strong>拖入对比版本 Excel</strong>
          <small>支持 .xlsx、.xls、.csv</small>
        </button>
        <div v-if="rightDragging" class="drop-mask">松开以读取表格</div>
      </article>
    </div>

    <div v-if="!compared && canCompare" class="key-column-bar">
      <span>可选：按关键列匹配行</span>
      <label>主版本
        <select v-model="leftKeyColumn">
          <option :value="null">按行号</option>
          <option v-for="column in leftColumnOptions" :key="'lk' + column" :value="column">{{ columnName(column) }}列</option>
        </select>
      </label>
      <label>对比版本
        <select v-model="rightKeyColumn">
          <option :value="null">按行号</option>
          <option v-for="column in rightColumnOptions" :key="'rk' + column" :value="column">{{ columnName(column) }}列</option>
        </select>
      </label>
      <small>例如选择“项目名称”所在列，可避免排序变化造成错位。</small>
    </div>

    <div v-if="compared" class="compare-result">
      <div class="result-head">
        <div><strong>主版本 · {{ leftSheet }}</strong><small>{{ leftWorkbook?.fileName }}</small></div>
        <div><strong>对比版本 · {{ rightSheet }}</strong><small>{{ rightWorkbook?.fileName }}</small></div>
      </div>
      <div class="result-scroll">
        <div class="sheet-pair" :style="{ '--columns': columnCount }">
          <div class="sheet-grid">
            <div class="corner-cell"></div>
            <div v-for="column in columnCount" :key="'lh' + column" class="column-head">{{ columnName(column - 1) }}</div>
            <template v-for="row in rowCount" :key="'lr' + row">
              <div class="row-head">{{ row }}</div>
              <div v-for="column in columnCount" :key="'lc' + row + '-' + column" class="data-cell" :class="'diff-' + cellDiffType(row - 1, column - 1)" :title="cellText(alignedRows[row - 1]?.left?.[column - 1])">{{ cellText(alignedRows[row - 1]?.left?.[column - 1]) }}</div>
            </template>
          </div>
          <div class="sheet-grid">
            <div class="corner-cell"></div>
            <div v-for="column in columnCount" :key="'rh' + column" class="column-head">{{ columnName(column - 1) }}</div>
            <template v-for="row in rowCount" :key="'rr' + row">
              <div class="row-head">{{ row }}</div>
              <div v-for="column in columnCount" :key="'rc' + row + '-' + column" class="data-cell" :class="'diff-' + cellDiffType(row - 1, column - 1)" :title="cellText(alignedRows[row - 1]?.right?.[column - 1])">{{ cellText(alignedRows[row - 1]?.right?.[column - 1]) }}</div>
            </template>
          </div>
        </div>
      </div>
    </div>

    <div class="excel-footer">
      <div class="summary">
        <template v-if="compared">
          <span class="summary-modified">修改 {{ summary.modified }} 个</span>
          <span class="summary-removed">删除 {{ summary.removed }} 个</span>
          <span class="summary-added">新增 {{ summary.added }} 个</span>
        </template>
        <span v-else>公式按公式内容比对，普通单元格按显示值比对</span>
      </div>
      <div class="footer-actions">
        <button v-if="compared" class="fullscreen-btn" type="button" @click="toggleFullscreen">{{ isFullscreen ? '退出全屏' : '全屏对比' }}</button>
        <button v-if="compared" class="secondary-btn" type="button" @click="compared = false">重新选择</button>
        <button class="secondary-btn" type="button" @click="resetAll">全部清空</button>
        <button class="compare-btn" type="button" :disabled="!canCompare" @click="compareWorkbooks">开始比对</button>
      </div>
    </div>
  </section>
</template>

<style scoped>
.excel-compare { display: flex; flex-direction: column; gap: 18px; }
.excel-compare.is-compared { height: clamp(506px, calc(100vh - 170px), 836px); min-height: 0; overflow: hidden; }
.excel-compare:fullscreen,
.excel-compare.is-fullscreen {
  position: fixed;
  inset: 0;
  z-index: 1000;
  box-sizing: border-box;
  width: 100vw;
  height: 100vh;
  max-height: none;
  padding: 20px;
  gap: 14px;
  background: #f8fafc;
}
.excel-compare:fullscreen .compare-result,
.excel-compare.is-fullscreen .compare-result {
  border-color: var(--gray-300);
  box-shadow: 0 8px 28px rgba(15,23,42,.1);
}
.excel-intro, .excel-footer { flex: 0 0 auto; display: flex; align-items: center; justify-content: space-between; gap: 18px; }
.excel-intro h3 { margin: 0 0 5px; color: var(--gray-800); font-size: 18px; }
.excel-intro p { margin: 0; color: var(--gray-500); font-size: 13px; }
.excel-legend { display: flex; gap: 14px; color: var(--gray-600); font-size: 12px; }
.excel-legend span { display: inline-flex; align-items: center; gap: 5px; }
.legend-dot { width: 10px; height: 10px; border-radius: 3px; }
.legend-dot.removed { border: 1px solid #f87171; background: #fecaca; }
.legend-dot.modified { border: 1px solid #facc15; background: #fef08a; }
.legend-dot.added { border: 1px solid #4ade80; background: #bbf7d0; }
.upload-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
.upload-pane { position: relative; min-height: 420px; overflow: hidden; border: 1px solid var(--gray-200); border-radius: 14px; background: #fff; }
.upload-pane.dragging { border-color: var(--primary-400); box-shadow: 0 0 0 4px rgba(59,130,246,.12); }
.upload-pane header { display: flex; align-items: center; justify-content: space-between; padding: 12px 14px; border-bottom: 1px solid var(--gray-100); background: var(--gray-50); }
.upload-pane header > div { display: flex; align-items: center; gap: 8px; }
.pane-index { display: inline-flex; align-items: center; justify-content: center; width: 22px; height: 22px; border-radius: 50%; color: #fff; background: var(--primary-500); font-size: 12px; }
.baseline-badge { padding: 2px 7px; border-radius: 999px; color: var(--primary-700); background: var(--primary-100); font-size: 11px; font-weight: 600; }
.pane-actions { display: flex; gap: 6px; }
.pane-actions button { padding: 5px 9px; border: 1px solid var(--gray-200); border-radius: 7px; color: var(--gray-600); background: #fff; font-size: 12px; cursor: pointer; }
.drop-zone { width: calc(100% - 32px); min-height: 310px; margin: 16px; display: flex; align-items: center; justify-content: center; flex-direction: column; gap: 8px; border: 1.5px dashed var(--gray-300); border-radius: 12px; color: var(--gray-600); background: var(--gray-50); cursor: pointer; }
.drop-zone small { color: var(--gray-400); }
.excel-icon { display: grid; place-items: center; width: 42px; height: 42px; border-radius: 10px; color: #fff; background: #16a34a; font-size: 21px; font-weight: 800; }
.file-card { margin: 18px; padding: 18px; display: flex; flex-direction: column; gap: 5px; border-radius: 12px; color: var(--gray-700); background: #f0fdf4; }
.file-card span { color: var(--gray-500); font-size: 12px; }
.sheet-select { margin: 0 18px; display: flex; align-items: center; gap: 10px; color: var(--gray-600); font-size: 13px; }
.sheet-select select { flex: 1; min-width: 0; padding: 8px 10px; border: 1px solid var(--gray-200); border-radius: 8px; color: var(--gray-700); background: #fff; }
.upload-status { min-height: 340px; display: grid; place-items: center; color: var(--primary-600); }
.key-column-bar { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; padding: 10px 12px; border: 1px solid var(--gray-200); border-radius: 12px; background: #fff; color: var(--gray-600); font-size: 13px; }
.key-column-bar label { display: inline-flex; align-items: center; gap: 6px; }
.key-column-bar select { padding: 6px 8px; border: 1px solid var(--gray-200); border-radius: 8px; background: #fff; color: var(--gray-700); }
.key-column-bar small { color: var(--gray-400); }
.drop-mask { position: absolute; inset: 0; z-index: 3; display: grid; place-items: center; border: 2px dashed var(--primary-400); border-radius: 14px; color: var(--primary-700); background: rgba(239,246,255,.94); font-weight: 600; pointer-events: none; }
.compare-result { flex: 1 1 auto; min-height: 0; display: flex; flex-direction: column; overflow: hidden; border: 1px solid var(--gray-200); border-radius: 14px; background: #fff; }
.result-head { flex: 0 0 auto; display: grid; grid-template-columns: 1fr 1fr; border-bottom: 1px solid var(--gray-200); background: var(--gray-50); }
.result-head > div { min-width: 0; padding: 11px 14px; display: flex; align-items: center; gap: 8px; }
.result-head > div:first-child { border-right: 1px solid var(--gray-200); }
.result-head small { overflow: hidden; margin-left: auto; color: var(--gray-400); text-overflow: ellipsis; white-space: nowrap; }
.result-scroll { flex: 1 1 auto; min-height: 0; overflow: auto; }
.sheet-pair { min-width: max(900px, calc((var(--columns) * 130px + 44px) * 2)); display: grid; grid-template-columns: 1fr 1fr; align-items: start; }
.sheet-grid { display: grid; grid-template-columns: 44px repeat(var(--columns), minmax(130px, 1fr)); }
.sheet-grid:first-child { border-right: 1px solid var(--gray-300); }
.corner-cell, .column-head, .row-head { position: sticky; z-index: 2; display: flex; align-items: center; justify-content: center; color: var(--gray-500); background: #f8fafc; font: 11px/1.2 ui-monospace, SFMono-Regular, Consolas, monospace; }
.corner-cell, .column-head { top: 0; height: 30px; border-bottom: 1px solid var(--gray-200); }
.corner-cell, .row-head { left: 0; border-right: 1px solid var(--gray-200); }
.row-head { min-height: 34px; border-bottom: 1px solid var(--gray-100); }
.data-cell { min-width: 0; min-height: 34px; padding: 7px 9px; overflow: hidden; border-right: 1px solid var(--gray-100); border-bottom: 1px solid var(--gray-100); color: var(--gray-700); background: #fff; font-size: 12px; line-height: 20px; text-overflow: ellipsis; white-space: nowrap; }
.sheet-grid:first-child .diff-removed { color: #b91c1c; background: #fee2e2; text-decoration: line-through; }
.sheet-grid:last-child .diff-added { color: #15803d; background: #dcfce7; }
.diff-modified { background: #fef9c3; }
.sheet-grid:first-child .diff-added, .sheet-grid:last-child .diff-removed { background: repeating-linear-gradient(-45deg, transparent, transparent 6px, rgba(148,163,184,.08) 6px, rgba(148,163,184,.08) 12px); }
.summary { display: flex; gap: 12px; color: var(--gray-400); font-size: 13px; }
.summary-modified { color: #ca8a04; }
.summary-removed { color: #dc2626; }
.summary-added { color: #16a34a; }
.footer-actions { display: flex; gap: 8px; }
.secondary-btn, .fullscreen-btn, .compare-btn { padding: 9px 16px; border-radius: 9px; font-size: 13px; font-weight: 600; cursor: pointer; }
.secondary-btn { border: 1px solid var(--gray-200); color: var(--gray-600); background: #fff; }
.fullscreen-btn { display: inline-flex; align-items: center; gap: 6px; border: 1px solid var(--primary-200); color: var(--primary-700); background: var(--primary-50); }
.fullscreen-btn:hover { border-color: var(--primary-300); background: var(--primary-100); }
.compare-btn { border: 0; color: #fff; background: linear-gradient(135deg, var(--primary-500), var(--primary-600)); box-shadow: 0 3px 10px rgba(59,130,246,.25); }
.compare-btn:disabled { opacity: .45; cursor: not-allowed; box-shadow: none; }
@media (max-width: 900px) {
  .upload-grid { grid-template-columns: 1fr; }
  .excel-intro, .excel-footer { align-items: flex-start; flex-direction: column; }
  .footer-actions { width: 100%; }
  .compare-btn { flex: 1; }
}
</style>

