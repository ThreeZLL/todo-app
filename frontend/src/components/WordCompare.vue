<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { diffWordsWithSpace } from 'diff'
import { showToast } from '@/composables/useToast'
import * as mammoth from 'mammoth'

type Side = 'left' | 'right'
type SegmentType = 'same' | 'added' | 'removed'
type RowType = 'same' | 'changed' | 'added' | 'removed'

interface DiffSegment {
  value: string
  type: SegmentType
}

interface CompareRow {
  left: DiffSegment[]
  right: DiffSegment[]
  leftLine: number | null
  rightLine: number | null
  type: RowType
}

const leftText = ref('')
const rightText = ref('')
const leftFileName = ref('')
const rightFileName = ref('')
const leftDragging = ref(false)
const rightDragging = ref(false)
const leftLoading = ref(false)
const rightLoading = ref(false)
const compared = ref(false)
const compareRows = ref<CompareRow[]>([])
const leftInput = ref<HTMLInputElement | null>(null)
const rightInput = ref<HTMLInputElement | null>(null)
const isFullscreen = ref(false)

const canCompare = computed(() => leftText.value.trim().length > 0 && rightText.value.trim().length > 0)
const addedCount = computed(() => compareRows.value.filter((row) => row.type === 'added').length)
const removedCount = computed(() => compareRows.value.filter((row) => row.type === 'removed').length)
const changedCount = computed(() => compareRows.value.filter((row) => row.type === 'changed').length)

watch([leftText, rightText], () => {
  compared.value = false
  compareRows.value = []
})

function triggerFile(side: Side) {
  ;(side === 'left' ? leftInput.value : rightInput.value)?.click()
}

function setDragging(side: Side, value: boolean) {
  if (side === 'left') leftDragging.value = value
  else rightDragging.value = value
}

function setLoading(side: Side, value: boolean) {
  if (side === 'left') leftLoading.value = value
  else rightLoading.value = value
}

function setContent(side: Side, text: string, fileName = '') {
  if (side === 'left') {
    leftText.value = text
    leftFileName.value = fileName
  } else {
    rightText.value = text
    rightFileName.value = fileName
  }
}

async function readFile(file: File, side: Side) {
  const ext = '.' + (file.name.split('.').pop() ?? '').toLowerCase()
  if (ext === '.doc') {
    showToast('旧版 .doc 暂不支持，请先用 Word/WPS 另存为 .docx')
    return
  }
  if (!['.docx', '.txt'].includes(ext)) {
    showToast('仅支持 .docx 或 .txt 文件')
    return
  }

  setLoading(side, true)
  try {
    let text: string
    if (ext === '.docx') {
      const result = await mammoth.extractRawText({ arrayBuffer: await file.arrayBuffer() })
      text = result.value
    } else {
      text = await file.text()
    }
    setContent(side, text.replace(/\r\n/g, '\n').trim(), file.name)
    showToast(file.name + ' 读取成功')
  } catch (error) {
    showToast('文件读取失败：' + (error instanceof Error ? error.message : String(error)))
  } finally {
    setLoading(side, false)
  }
}

function onFileSelect(event: Event, side: Side) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (file) void readFile(file, side)
  input.value = ''
}

function onDrop(event: DragEvent, side: Side) {
  event.preventDefault()
  setDragging(side, false)
  const file = event.dataTransfer?.files?.[0]
  if (file) void readFile(file, side)
}

function onDragLeave(event: DragEvent, side: Side) {
  const target = event.currentTarget as HTMLElement
  if (!target.contains(event.relatedTarget as Node)) setDragging(side, false)
}

function clearSide(side: Side) {
  setContent(side, '')
}

function compareLine(left: string, right: string): Pick<CompareRow, 'left' | 'right'> {
  const changes = diffWordsWithSpace(left, right)
  return {
    left: changes
      .filter((change) => !change.added)
      .map((change) => ({ value: change.value, type: change.removed ? 'removed' : 'same' })),
    right: changes
      .filter((change) => !change.removed)
      .map((change) => ({ value: change.value, type: change.added ? 'added' : 'same' })),
  }
}

interface AlignedLine {
  left?: string
  right?: string
}

function lineSimilarity(left: string, right: string) {
  const normalize = (value: string) => value.replace(/\s+/g, ' ').trim()
  const leftValue = normalize(left)
  const rightValue = normalize(right)
  if (leftValue === rightValue) return 1
  if (!leftValue || !rightValue) return 0

  const grams = (value: string) => {
    if (value.length < 2) return new Set(value)
    const result = new Set<string>()
    for (let index = 0; index < value.length - 1; index += 1) {
      result.add(value.slice(index, index + 2))
    }
    return result
  }

  const leftGrams = grams(leftValue)
  const rightGrams = grams(rightValue)
  let common = 0
  for (const gram of leftGrams) {
    if (rightGrams.has(gram)) common += 1
  }
  return (2 * common) / (leftGrams.size + rightGrams.size)
}

/**
 * 以左侧基准行顺序为主，通过文本相似度做全局对齐。新增和删除行会生成空位，避免后续内容整体错行。
 */
function alignChangedLines(leftLines: string[], rightLines: string[]): AlignedLine[] {
  const leftCount = leftLines.length
  const rightCount = rightLines.length
  const gapPenalty = 0.65
  const scores = Array.from({ length: leftCount + 1 }, () => Array(rightCount + 1).fill(0))
  const traces = Array.from(
    { length: leftCount + 1 },
    () => Array<'diag' | 'up' | 'left' | null>(rightCount + 1).fill(null),
  )

  for (let leftIndex = 1; leftIndex <= leftCount; leftIndex += 1) {
    scores[leftIndex]![0] = -leftIndex * gapPenalty
    traces[leftIndex]![0] = 'up'
  }
  for (let rightIndex = 1; rightIndex <= rightCount; rightIndex += 1) {
    scores[0]![rightIndex] = -rightIndex * gapPenalty
    traces[0]![rightIndex] = 'left'
  }

  for (let leftIndex = 1; leftIndex <= leftCount; leftIndex += 1) {
    for (let rightIndex = 1; rightIndex <= rightCount; rightIndex += 1) {
      const similarity = lineSimilarity(leftLines[leftIndex - 1]!, rightLines[rightIndex - 1]!)
      const matchScore = similarity >= 0.16 ? similarity * 2 - 0.35 : -1.4
      const diagonal = scores[leftIndex - 1]![rightIndex - 1]! + matchScore
      const up = scores[leftIndex - 1]![rightIndex]! - gapPenalty
      const left = scores[leftIndex]![rightIndex - 1]! - gapPenalty

      if (diagonal >= up && diagonal >= left) {
        scores[leftIndex]![rightIndex] = diagonal
        traces[leftIndex]![rightIndex] = 'diag'
      } else if (up >= left) {
        scores[leftIndex]![rightIndex] = up
        traces[leftIndex]![rightIndex] = 'up'
      } else {
        scores[leftIndex]![rightIndex] = left
        traces[leftIndex]![rightIndex] = 'left'
      }
    }
  }

  const aligned: AlignedLine[] = []
  let leftIndex = leftCount
  let rightIndex = rightCount
  while (leftIndex > 0 || rightIndex > 0) {
    const trace = traces[leftIndex]![rightIndex]
    if (trace === 'diag') {
      aligned.push({ left: leftLines[leftIndex - 1], right: rightLines[rightIndex - 1] })
      leftIndex -= 1
      rightIndex -= 1
    } else if (trace === 'up') {
      aligned.push({ left: leftLines[leftIndex - 1] })
      leftIndex -= 1
    } else {
      aligned.push({ right: rightLines[rightIndex - 1] })
      rightIndex -= 1
    }
  }

  return aligned.reverse()
}

function compareDocuments() {
  if (!canCompare.value) return

  const leftLines = leftText.value.split('\n')
  const rightLines = rightText.value.split('\n')
  const alignedLines = alignChangedLines(leftLines, rightLines)
  const rows: CompareRow[] = []
  let leftLine = 1
  let rightLine = 1

  for (const alignedLine of alignedLines) {
    const leftValue = alignedLine.left
    const rightValue = alignedLine.right

    if (leftValue !== undefined && rightValue !== undefined) {
      const normalizedLeft = leftValue.replace(/\s+/g, ' ').trim()
      const normalizedRight = rightValue.replace(/\s+/g, ' ').trim()
      const unchanged = normalizedLeft === normalizedRight

      rows.push({
        ...(unchanged
          ? {
              left: [{ value: leftValue, type: 'same' as const }],
              right: [{ value: rightValue, type: 'same' as const }],
            }
          : compareLine(leftValue, rightValue)),
        leftLine: leftLine++,
        rightLine: rightLine++,
        type: unchanged ? 'same' : 'changed',
      })
    } else if (leftValue !== undefined) {
      rows.push({
        left: [{ value: leftValue, type: 'removed' }],
        right: [],
        leftLine: leftLine++,
        rightLine: null,
        type: 'removed',
      })
    } else if (rightValue !== undefined) {
      rows.push({
        left: [],
        right: [{ value: rightValue, type: 'added' }],
        leftLine: null,
        rightLine: rightLine++,
        type: 'added',
      })
    }
  }

  compareRows.value = rows
  compared.value = true
}

function toggleFullscreen() {
  isFullscreen.value = !isFullscreen.value
}

function resetAll() {
  leftText.value = ''
  rightText.value = ''
  leftFileName.value = ''
  rightFileName.value = ''
  compared.value = false
  compareRows.value = []
}
</script>

<template>
  <section class="ui-page ui-rollout word-compare" :class="{ 'is-compared': compared, 'is-fullscreen': isFullscreen }">
    <div class="compare-intro ui-page-header">
      <div>
        <h3>Word 文档比对</h3>
        <p>左侧为主版本（基准），对应内容将会在同一横行显示。</p>
      </div>
      <div class="compare-legend">
        <span><i class="legend-dot removed"></i>删除</span>
        <span><i class="legend-dot added"></i>新增</span>
      </div>
    </div>

    <div v-if="!compared" class="compare-grid">
      <article
        class="compare-pane"
        :class="{ dragging: leftDragging }"
        @dragenter.prevent="setDragging('left', true)"
        @dragover.prevent
        @dragleave="onDragLeave($event, 'left')"
        @drop="onDrop($event, 'left')"
      >
        <header class="pane-header">
          <div>
            <span class="pane-index">1</span>
            <strong>主版本</strong>
            <span class="primary-badge">基准</span>
          </div>
          <div class="pane-actions">
            <button type="button" @click="triggerFile('left')">选择文件</button>
            <button type="button" @click="clearSide('left')">清空</button>
          </div>
        </header>
        <input ref="leftInput" type="file" hidden accept=".docx,.doc,.txt" @change="onFileSelect($event, 'left')" />
        <div v-if="leftFileName" class="file-chip">{{ leftFileName }}</div>
        <div v-if="leftLoading" class="pane-loading">正在读取文档...</div>
        <textarea class="ui-field" v-else v-model="leftText" placeholder="拖入 .docx 文件，或在此粘贴主版本文字" spellcheck="false"></textarea>
        <div v-if="leftDragging" class="drop-mask">松开以读取文档</div>
      </article>

      <article
        class="compare-pane"
        :class="{ dragging: rightDragging }"
        @dragenter.prevent="setDragging('right', true)"
        @dragover.prevent
        @dragleave="onDragLeave($event, 'right')"
        @drop="onDrop($event, 'right')"
      >
        <header class="pane-header">
          <div><span class="pane-index">2</span><strong>对比版本</strong></div>
          <div class="pane-actions">
            <button type="button" @click="triggerFile('right')">选择文件</button>
            <button type="button" @click="clearSide('right')">清空</button>
          </div>
        </header>
        <input ref="rightInput" type="file" hidden accept=".docx,.doc,.txt" @change="onFileSelect($event, 'right')" />
        <div v-if="rightFileName" class="file-chip">{{ rightFileName }}</div>
        <div v-if="rightLoading" class="pane-loading">正在读取文档...</div>
        <textarea class="ui-field" v-else v-model="rightText" placeholder="拖入 .docx 文件，或在此粘贴需要对比的文字" spellcheck="false"></textarea>
        <div v-if="rightDragging" class="drop-mask">松开以读取文档</div>
      </article>
    </div>

    <div v-else class="aligned-results">
      <div class="aligned-table">
        <div class="aligned-header">
          <div><strong>主版本</strong><span class="primary-badge">基准</span><small>{{ leftFileName || '粘贴文本' }}</small></div>
          <div><strong>对比版本</strong><small>{{ rightFileName || '粘贴文本' }}</small></div>
        </div>
        <div class="aligned-body">
          <div
            v-for="(row, rowIndex) in compareRows"
            :key="rowIndex"
            class="aligned-row"
            :class="'row-' + row.type"
          >
            <div class="aligned-cell">
              <span class="line-number">{{ row.leftLine ?? '' }}</span>
              <div class="line-content" :class="{ empty: row.leftLine === null }">
                <template v-for="(segment, segmentIndex) in row.left" :key="segmentIndex">
                  <mark v-if="segment.type === 'removed'" class="diff-removed">{{ segment.value }}</mark>
                  <span v-else>{{ segment.value }}</span>
                </template>
              </div>
            </div>
            <div class="aligned-cell">
              <span class="line-number">{{ row.rightLine ?? '' }}</span>
              <div class="line-content" :class="{ empty: row.rightLine === null }">
                <template v-for="(segment, segmentIndex) in row.right" :key="segmentIndex">
                  <mark v-if="segment.type === 'added'" class="diff-added">{{ segment.value }}</mark>
                  <span v-else>{{ segment.value }}</span>
                </template>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div class="compare-footer">
      <div class="compare-summary">
        <template v-if="compared">
          <span class="summary-changed">修改 {{ changedCount }} 行</span>
          <span class="summary-removed">删除 {{ removedCount }} 行</span>
          <span class="summary-added">新增 {{ addedCount }} 行</span>
        </template>
        <span v-else>支持 .docx、.txt 和直接粘贴文字</span>
      </div>
      <div class="footer-actions">
        <button v-if="compared" class="fullscreen-btn ui-button" type="button" @click="toggleFullscreen">
          <svg v-if="!isFullscreen" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M8 3H5a2 2 0 0 0-2 2v3" /><path d="M16 3h3a2 2 0 0 1 2 2v3" />
            <path d="M8 21H5a2 2 0 0 1-2-2v-3" /><path d="M16 21h3a2 2 0 0 0 2-2v-3" />
          </svg>
          <svg v-else xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M4 14h6v6" /><path d="M20 10h-6V4" /><path d="M14 10l7-7" /><path d="M3 21l7-7" />
          </svg>
          {{ isFullscreen ? '退出全屏' : '全屏对比' }}
        </button>
        <button v-if="compared" class="secondary-btn ui-button" type="button" @click="compared = false">继续编辑</button>
        <button class="secondary-btn ui-button" type="button" @click="resetAll">全部清空</button>
        <button class="compare-btn ui-button ui-button-primary" type="button" :disabled="!canCompare" @click="compareDocuments">开始比对</button>
      </div>
    </div>
  </section>
</template>

<style scoped>
.word-compare { display: flex; flex-direction: column; gap: 18px; }
.word-compare.is-compared {
  height: clamp(506px, calc(100vh - 170px), 836px);
  min-height: 0;
  overflow: hidden;
}
.word-compare:fullscreen,
.word-compare.is-fullscreen {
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
.word-compare:fullscreen .aligned-results,
.word-compare.is-fullscreen .aligned-results {
  border-color: var(--gray-300);
  box-shadow: 0 8px 28px rgba(15,23,42,.1);
}
.word-compare.is-compared .compare-intro,
.word-compare.is-compared .compare-footer {
  flex: 0 0 auto;
}
.word-compare.is-compared .aligned-results {
  flex: 1 1 auto;
  min-height: 0;
}
.compare-intro { display: flex; align-items: center; justify-content: space-between; gap: 20px; }
.compare-intro h3 { margin: 0 0 5px; color: var(--gray-800); font-size: 18px; }
.compare-intro p { margin: 0; color: var(--gray-500); font-size: 13px; }
.compare-legend { display: flex; gap: 14px; color: var(--gray-600); font-size: 12px; white-space: nowrap; }
.compare-legend span { display: inline-flex; align-items: center; gap: 5px; }
.legend-dot { width: 10px; height: 10px; border-radius: 3px; }
.legend-dot.removed { border: 1px solid #f87171; background: #fecaca; }
.legend-dot.added { border: 1px solid #4ade80; background: #bbf7d0; }
.compare-grid { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 16px; }
.compare-pane { position: relative; min-height: 520px; display: flex; flex-direction: column; overflow: hidden; border: 1px solid var(--gray-200); border-radius: 14px; background: #fff; transition: 160ms ease; }
.compare-pane.dragging { border-color: var(--primary-400); box-shadow: 0 0 0 4px rgba(59,130,246,.12); }
.pane-header { display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 12px 14px; border-bottom: 1px solid var(--gray-100); background: var(--gray-50); }
.pane-header > div:first-child, .aligned-header > div { display: flex; align-items: center; gap: 8px; color: var(--gray-700); }
.pane-index { display: inline-flex; align-items: center; justify-content: center; width: 22px; height: 22px; border-radius: 50%; color: #fff; background: var(--primary-500); font-size: 12px; }
.primary-badge { padding: 2px 7px; border-radius: 999px; color: var(--primary-700); background: var(--primary-100); font-size: 11px; font-weight: 600; }
.pane-actions { display: flex; gap: 6px; }
.pane-actions button { padding: 5px 9px; border: 1px solid var(--gray-200); border-radius: 7px; color: var(--gray-600); background: #fff; font-size: 12px; cursor: pointer; }
.file-chip { margin: 10px 12px 0; padding: 7px 10px; overflow: hidden; border-radius: 8px; color: var(--primary-700); background: var(--primary-50); font-size: 12px; text-overflow: ellipsis; white-space: nowrap; }
.compare-pane textarea { flex: 1; width: 100%; min-height: 450px; padding: 16px; border: 0; outline: 0; resize: none; color: var(--gray-800); background: #fff; font: 14px/1.75 ui-monospace, SFMono-Regular, Consolas, monospace; white-space: pre-wrap; overflow-wrap: anywhere; overflow-y: auto; }
.pane-loading { flex: 1; display: grid; place-items: center; color: var(--primary-600); font-size: 14px; }
.drop-mask { position: absolute; inset: 0; z-index: 2; display: grid; place-items: center; border: 2px dashed var(--primary-400); border-radius: 14px; color: var(--primary-700); background: rgba(239,246,255,.94); font-weight: 600; pointer-events: none; }
.aligned-results { overflow-x: auto; border: 1px solid var(--gray-200); border-radius: 14px; background: #fff; }
.aligned-table { min-width: 760px; height: 100%; display: flex; flex-direction: column; }
.aligned-header, .aligned-row { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); }
.aligned-header { border-bottom: 1px solid var(--gray-200); background: var(--gray-50); }
.aligned-header > div { min-width: 0; padding: 12px 14px; }
.aligned-header > div:first-child, .aligned-cell:first-child { border-right: 1px solid var(--gray-200); }
.aligned-header small { overflow: hidden; margin-left: auto; color: var(--gray-400); font-size: 11px; text-overflow: ellipsis; white-space: nowrap; }
.aligned-body { flex: 1 1 auto; min-height: 0; overflow-y: auto; }
.aligned-row { min-height: 38px; border-bottom: 1px solid var(--gray-100); }
.aligned-row:last-child { border-bottom: 0; }
.aligned-cell { display: grid; grid-template-columns: 46px minmax(0, 1fr); min-width: 0; }
.line-number { padding: 8px 9px; border-right: 1px solid var(--gray-100); color: var(--gray-400); background: rgba(248,250,252,.8); font: 11px/1.7 ui-monospace, SFMono-Regular, Consolas, monospace; text-align: right; user-select: none; }
.line-content { min-height: 38px; padding: 8px 12px; color: var(--gray-800); font: 13px/1.7 ui-monospace, SFMono-Regular, Consolas, monospace; white-space: pre-wrap; overflow-wrap: anywhere; }
.line-content.empty { background: repeating-linear-gradient(-45deg, transparent, transparent 6px, rgba(148,163,184,.08) 6px, rgba(148,163,184,.08) 12px); }
.row-changed { background: rgba(254,249,195,.16); }
.row-removed .aligned-cell:first-child { background: rgba(254,226,226,.22); }
.row-added .aligned-cell:last-child { background: rgba(220,252,231,.22); }
.line-content mark { padding: 1px 0; border-radius: 2px; color: inherit; }
.diff-removed { background: #fecaca; text-decoration: line-through; text-decoration-color: #dc2626; }
.diff-added { background: #bbf7d0; }
.compare-footer { flex-shrink: 0; display: flex; align-items: center; justify-content: space-between; gap: 16px; padding-top: 2px; }
.compare-summary { display: flex; gap: 12px; color: var(--gray-400); font-size: 13px; }
.summary-changed { color: #ca8a04; }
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
  .compare-grid { grid-template-columns: 1fr; }
  .compare-pane { min-height: 400px; }
  .compare-pane textarea { min-height: 330px; }
  .compare-footer, .compare-intro { align-items: flex-start; flex-direction: column; }
  .footer-actions { width: 100%; flex-wrap: wrap; }
  .compare-btn { flex: 1; }
}
</style>

