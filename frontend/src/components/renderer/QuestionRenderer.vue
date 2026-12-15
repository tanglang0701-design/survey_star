<template>
  <!-- 展示类区块 -->
  <div v-if="q.type === 'paragraph'" class="qr-paragraph" v-html="sanitizeHtml(q.title)"></div>
  <h1 v-else-if="q.type === 'heading'" class="qr-heading" :class="'h' + (q.config?.level || 2)">{{ q.title }}</h1>
  <div v-else-if="q.type === 'richtext'" class="qr-richtext" v-html="sanitizeHtml(q.title)"></div>
  <figure v-else-if="q.type === 'image'" class="qr-image">
    <img v-if="q.config?.url" :src="q.config.url" :alt="q.config?.alt || ''" />
    <div v-else class="qr-placeholder">图片地址未设置</div>
  </figure>
  <div v-else-if="q.type === 'button'" class="qr-button-wrap">
    <a
      class="qr-button"
      :href="q.config?.url || 'javascript:void(0)'"
      :target="q.config?.new_window ? '_blank' : '_self'"
      rel="noopener noreferrer"
    >
      {{ q.title || '按钮' }}
    </a>
  </div>
  <hr v-else-if="q.type === 'divider'" class="qr-divider" />

  <!-- 作答类题目 -->
  <div v-else class="qr-item" :class="{ disabled }">
    <div class="qr-head">
      <span class="qr-index">{{ index }}</span>
      <div class="qr-title">{{ q.title }}</div>
      <span v-if="q.required" class="qr-required">*</span>
      <span v-if="showScore && q.score > 0" class="qr-score">{{ fmtScore(q.score) }} 分</span>
    </div>
    <div v-if="q.description" class="qr-desc">{{ q.description }}</div>

    <div class="qr-body">
      <!-- 单选 / 判断 -->
      <el-radio-group
        v-if="q.type === 'single_choice' || q.type === 'true_false'"
        class="choice-list"
        :model-value="modelValue"
        :disabled="disabled"
        @update:model-value="setVal"
      >
        <el-radio v-for="o in options" :key="o.id" :value="o.id">{{ o.label }}</el-radio>
      </el-radio-group>

      <!-- 多选 -->
      <el-checkbox-group
        v-else-if="q.type === 'multi_choice'"
        class="choice-list"
        :model-value="Array.isArray(modelValue) ? modelValue : []"
        :disabled="disabled"
        @update:model-value="setVal"
      >
        <el-checkbox v-for="o in options" :key="o.id" :value="o.id">{{ o.label }}</el-checkbox>
      </el-checkbox-group>

      <!-- 下拉选择 -->
      <el-select
        v-else-if="q.type === 'dropdown'"
        :model-value="modelValue ?? ''"
        placeholder="请选择"
        :disabled="disabled"
        style="width: 100%; max-width: 360px"
        @update:model-value="setVal"
      >
        <el-option v-for="o in options" :key="o.id" :label="o.label" :value="o.id" />
      </el-select>

      <!-- 填空（考试多空） -->
      <template v-else-if="q.type === 'fill_blank' && isExamBlank">
        <div v-for="(b, i) in blanks" :key="b.id" class="blank-row">
          <span class="blank-label">第 {{ i + 1 }} 空</span>
          <el-input
            :model-value="blankVal(b.id)"
            :placeholder="b.placeholder || `请输入第 ${i + 1} 空答案`"
            :disabled="disabled"
            maxlength="500"
            @update:model-value="(v: string) => setBlank(b.id, v)"
          />
        </div>
      </template>

      <!-- 普通填空 / 单行文本 -->
      <el-input
        v-else-if="q.type === 'fill_blank' || q.type === 'text_input'"
        :model-value="modelValue ?? ''"
        :placeholder="q.config?.placeholder || '请输入'"
        :maxlength="Number(q.config?.max_length || 500)"
        show-word-limit
        :disabled="disabled"
        @update:model-value="setVal"
      />

      <!-- 多行文本 / 简答 -->
      <el-input
        v-else-if="q.type === 'textarea' || q.type === 'essay'"
        type="textarea"
        :model-value="modelValue ?? ''"
        :placeholder="q.config?.placeholder || '请输入'"
        :maxlength="Number(q.config?.max_length || 2000)"
        :rows="q.type === 'essay' ? 5 : 4"
        show-word-limit
        :disabled="disabled"
        @update:model-value="setVal"
      />

      <!-- 排序 -->
      <div v-else-if="q.type === 'ranking'" class="ranking-list">
        <div
          v-for="(oid, idx) in rankIds"
          :key="oid"
          class="rank-item"
          :draggable="!disabled"
          @dragstart="dragIndex = idx"
          @dragover.prevent
          @drop="onDrop(idx)"
        >
          <span class="rank-handle"><el-icon><Rank /></el-icon></span>
          <span class="rank-num">{{ idx + 1 }}</span>
          <span class="rank-label">{{ optLabel(oid) }}</span>
          <span class="rank-actions">
            <el-button size="small" text :disabled="disabled || idx === 0" @click="moveRank(idx, -1)">
              <el-icon><ArrowUp /></el-icon>
            </el-button>
            <el-button size="small" text :disabled="disabled || idx === rankIds.length - 1" @click="moveRank(idx, 1)">
              <el-icon><ArrowDown /></el-icon>
            </el-button>
          </span>
        </div>
        <div class="rank-tip muted">拖拽或点击箭头调整顺序，越靠前表示越优先</div>
      </div>

      <!-- NPS -->
      <div v-else-if="q.type === 'nps'" class="nps-wrap">
        <div class="nps-scale">
          <button
            v-for="n in 11"
            :key="n"
            type="button"
            class="nps-btn"
            :class="{ active: modelValue === n - 1 }"
            :disabled="disabled"
            @click="setVal(n - 1)"
          >
            {{ n - 1 }}
          </button>
        </div>
        <div class="nps-labels muted">
          <span>{{ q.config?.min_label || '完全不推荐' }}</span>
          <span>{{ q.config?.max_label || '非常推荐' }}</span>
        </div>
      </div>

      <!-- 日期时间 -->
      <template v-else-if="q.type === 'datetime'">
        <el-time-picker
          v-if="dtMode === 'time'"
          :model-value="modelValue ?? ''"
          value-format="HH:mm"
          format="HH:mm"
          placeholder="选择时间"
          :disabled="disabled"
          @update:model-value="(v: any) => setVal(v ?? '')"
        />
        <el-date-picker
          v-else
          :model-value="modelValue ?? ''"
          :type="dtMode === 'date' ? 'date' : 'datetime'"
          :value-format="dtMode === 'date' ? 'YYYY-MM-DD' : 'YYYY-MM-DDTHH:mm'"
          :format="dtMode === 'date' ? 'YYYY-MM-DD' : 'YYYY-MM-DD HH:mm'"
          :placeholder="dtMode === 'date' ? '选择日期' : '选择日期时间'"
          :disabled="disabled"
          style="width: 100%; max-width: 280px"
          @update:model-value="(v: any) => setVal(v ?? '')"
        />
      </template>

      <!-- 矩阵填空 / 表格填空 -->
      <div v-else-if="q.type === 'matrix_fill' || q.type === 'table_fill'" class="matrix-scroll">
        <table class="matrix-table">
          <thead>
            <tr>
              <th class="corner">{{ q.type === 'table_fill' ? '行 / 列' : '' }}</th>
              <th v-for="c in columns" :key="c.id">{{ c.label }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in rows" :key="r.id">
              <th class="row-head">{{ r.label }}</th>
              <td v-for="c in columns" :key="c.id">
                <el-input
                  size="small"
                  :model-value="cellVal(r.id, c.id)"
                  :disabled="disabled"
                  maxlength="500"
                  @update:model-value="(v: string) => setCell(r.id, c.id, v)"
                />
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- 矩阵单选 / 矩阵多选 -->
      <div v-else-if="q.type === 'matrix_single' || q.type === 'matrix_multi'" class="matrix-scroll">
        <table class="matrix-table matrix-grid">
          <thead>
            <tr>
              <th class="corner"></th>
              <th v-for="o in options" :key="o.id">{{ o.label }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in rows" :key="r.id">
              <th class="row-head">{{ r.label }}</th>
              <td v-for="o in options" :key="o.id">
                <input
                  v-if="q.type === 'matrix_single'"
                  type="radio"
                  :name="'mq-' + getQKey(q) + '-' + r.id"
                  :checked="matrixSingleVal(r.id) === o.id"
                  :disabled="disabled"
                  @change="setRow(r.id, o.id)"
                />
                <input
                  v-else
                  type="checkbox"
                  :checked="matrixMultiHas(r.id, o.id)"
                  :disabled="disabled"
                  @change="toggleMatrixMulti(r.id, o.id)"
                />
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- 表格下拉框 -->
      <div v-else-if="q.type === 'table_dropdown'" class="matrix-scroll">
        <table class="matrix-table">
          <thead>
            <tr>
              <th class="corner">行 / 列</th>
              <th v-for="c in columns" :key="c.id">{{ c.label }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in rows" :key="r.id">
              <th class="row-head">{{ r.label }}</th>
              <td v-for="c in columns" :key="c.id">
                <el-select
                  size="small"
                  :model-value="cellVal(r.id, c.id)"
                  placeholder="请选择"
                  :disabled="disabled"
                  @update:model-value="(v: any) => setCell(r.id, c.id, v ?? '')"
                >
                  <el-option v-for="o in visibleItems(c.options)" :key="o.id" :label="o.label" :value="o.id" />
                </el-select>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import type { Question } from '@/types'
import { fmtScore, getQKey, sanitizeHtml } from '@/utils/helpers'
import type { QItem } from '@/types'

const props = withDefaults(
  defineProps<{
    question: Question
    modelValue?: any
    disabled?: boolean
    showScore?: boolean
    index?: number | string
  }>(),
  { modelValue: undefined, disabled: false, showScore: false, index: '' },
)

const emit = defineEmits<{ (e: 'update:modelValue', v: any): void }>()

const q = computed(() => props.question)
const cfg = computed<Record<string, any>>(() => props.question.config || {})

function visibleItems(items: any): any[] {
  return ((items || []) as any[]).filter((it) => it && !it.is_hidden)
}

const options = computed<any[]>(() => visibleItems(cfg.value.options))
const rows = computed<any[]>(() => visibleItems(cfg.value.rows))
const columns = computed<any[]>(() => visibleItems(cfg.value.columns))
const blanks = computed<any[]>(() => (Array.isArray(cfg.value.blanks) ? cfg.value.blanks : []))
const isExamBlank = computed(() => q.value.type === 'fill_blank' && Array.isArray(cfg.value.blanks))

const dtMode = computed(() => cfg.value.mode || 'date')

function setVal(v: any) {
  emit('update:modelValue', v)
}

function optLabel(id: string): string {
  return options.value.find((o) => o.id === id)?.label ?? id
}

// ---------- 考试填空 ----------
function blankVal(id: string): string {
  const m = props.modelValue
  if (m && typeof m === 'object') return m[id] ?? ''
  return ''
}
function setBlank(id: string, v: string) {
  const m: Record<string, string> = { ...(props.modelValue && typeof props.modelValue === 'object' ? props.modelValue : {}) }
  if (v) m[id] = v
  else delete m[id]
  emit('update:modelValue', Object.keys(m).length ? m : null)
}

// ---------- 排序 ----------
const rankIds = computed<string[]>(() => {
  const ids = options.value.map((o) => o.id)
  const cur = Array.isArray(props.modelValue)
    ? (props.modelValue as string[]).filter((id) => ids.includes(id))
    : []
  const missing = ids.filter((id) => !cur.includes(id))
  return [...cur, ...missing]
})
watch(
  () => [options.value.map((o) => o.id).join(','), props.modelValue],
  () => {
    if (q.value.type !== 'ranking') return
    const ids = options.value.map((o) => o.id)
    const cur = Array.isArray(props.modelValue) ? props.modelValue : null
    const complete = cur && cur.length === ids.length && ids.every((id) => cur.includes(id))
    if (!complete && ids.length) emit('update:modelValue', rankIds.value)
  },
  { immediate: true },
)
const dragIndex = ref<number | null>(null)
function applyRank(list: string[]) {
  emit('update:modelValue', list)
}
function moveRank(idx: number, delta: number) {
  const list = [...rankIds.value]
  const target = idx + delta
  if (target < 0 || target >= list.length) return
  ;[list[idx], list[target]] = [list[target], list[idx]]
  applyRank(list)
}
function onDrop(idx: number) {
  if (dragIndex.value === null || dragIndex.value === idx) return
  const list = [...rankIds.value]
  const [moved] = list.splice(dragIndex.value, 1)
  list.splice(idx, 0, moved)
  dragIndex.value = null
  applyRank(list)
}

// ---------- 矩阵 / 表格 ----------
function cellVal(rid: string, cid: string): string {
  const m = props.modelValue
  if (m && typeof m === 'object' && m[rid] && typeof m[rid] === 'object') return m[rid][cid] ?? ''
  return ''
}
function setCell(rid: string, cid: string, v: string) {
  const m: Record<string, any> = JSON.parse(JSON.stringify(props.modelValue && typeof props.modelValue === 'object' ? props.modelValue : {}))
  if (!m[rid]) m[rid] = {}
  if (v) m[rid][cid] = v
  else delete m[rid][cid]
  if (!Object.keys(m[rid]).length) delete m[rid]
  emit('update:modelValue', Object.keys(m).length ? m : null)
}
function matrixSingleVal(rid: string): string {
  const m = props.modelValue
  if (m && typeof m === 'object') return m[rid] ?? ''
  return ''
}
function setRow(rid: string, val: string) {
  const m: Record<string, any> = { ...(props.modelValue && typeof props.modelValue === 'object' ? props.modelValue : {}) }
  m[rid] = val
  emit('update:modelValue', m)
}
function matrixMultiHas(rid: string, oid: string): boolean {
  const m = props.modelValue
  return !!(m && typeof m === 'object' && Array.isArray(m[rid]) && m[rid].includes(oid))
}
function toggleMatrixMulti(rid: string, oid: string) {
  const m: Record<string, any[]> = JSON.parse(JSON.stringify(props.modelValue && typeof props.modelValue === 'object' ? props.modelValue : {}))
  const arr: string[] = Array.isArray(m[rid]) ? m[rid] : []
  const idx = arr.indexOf(oid)
  if (idx >= 0) arr.splice(idx, 1)
  else arr.push(oid)
  if (arr.length) m[rid] = arr
  else delete m[rid]
  emit('update:modelValue', Object.keys(m).length ? m : null)
}
</script>

<style scoped>
.qr-item {
  width: 100%;
}
.qr-item.disabled {
  opacity: 0.85;
}
.qr-head {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-bottom: 8px;
}
.qr-index {
  flex: none;
  min-width: 24px;
  height: 24px;
  padding: 0 5px;
  border-radius: 7px;
  background: var(--brand-100);
  color: var(--brand-600);
  font-size: 12px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  margin-top: 1px;
}
.qr-index:empty {
  display: none;
}
.qr-title {
  font-size: 16px;
  font-weight: 600;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-word;
  flex: 1;
}
.qr-required {
  color: #f56c6c;
  font-weight: 700;
  font-size: 16px;
  line-height: 1.6;
}
.qr-score {
  flex: none;
  font-size: 12px;
  color: #b45309;
  background: #fef3c7;
  border-radius: 6px;
  padding: 2px 8px;
  margin-top: 2px;
  font-weight: 600;
}
.qr-desc {
  font-size: 13px;
  color: var(--text-sub);
  margin: 0 0 10px 32px;
  line-height: 1.6;
  white-space: pre-wrap;
}
.qr-body {
  margin-left: 32px;
}
.qr-paragraph {
  font-size: 15px;
  line-height: 1.8;
  color: #3f4658;
  margin-bottom: 20px;
  word-break: break-word;
}
.qr-paragraph :deep(p) {
  margin: 0 0 8px;
}
.qr-heading {
  margin: 8px 0 16px;
  line-height: 1.4;
  color: var(--text-main);
}
.qr-heading.h1 {
  font-size: 30px;
}
.qr-heading.h2 {
  font-size: 24px;
}
.qr-heading.h3 {
  font-size: 19px;
}
.qr-richtext {
  font-size: 15px;
  line-height: 1.8;
  color: #3f4658;
  margin-bottom: 16px;
  word-break: break-word;
}
.qr-richtext :deep(img) {
  max-width: 100%;
  border-radius: 10px;
}
.qr-image {
  margin: 0 0 16px;
  text-align: center;
}
.qr-image img {
  max-width: 100%;
  border-radius: 12px;
  display: inline-block;
}
.qr-placeholder {
  border: 1px dashed #cbd5e1;
  border-radius: 12px;
  padding: 40px 16px;
  color: #94a3b8;
  background: #f8fafc;
}
.qr-button-wrap {
  margin: 8px 0 20px;
  text-align: center;
}
.qr-button {
  display: inline-block;
  padding: 12px 32px;
  border-radius: 999px;
  color: #fff;
  font-weight: 600;
  font-size: 15px;
  background: linear-gradient(120deg, #5452d6, #7c3aed);
  box-shadow: 0 6px 16px rgba(84, 82, 214, 0.3);
  transition: transform 0.15s, box-shadow 0.15s;
}
.qr-button:hover {
  transform: translateY(-1px);
  box-shadow: 0 8px 20px rgba(84, 82, 214, 0.38);
}
.qr-divider {
  border: none;
  border-top: 1px solid var(--border-color);
  margin: 20px 0;
}
.blank-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;
}
.blank-label {
  flex: none;
  font-size: 14px;
  color: var(--text-sub);
  min-width: 54px;
}
.ranking-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-width: 560px;
}
.rank-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  border: 1px solid var(--border-color);
  border-radius: 10px;
  background: #fff;
  cursor: grab;
  user-select: none;
}
.rank-item:active {
  cursor: grabbing;
}
.rank-handle {
  color: #a0a8bd;
  display: inline-flex;
}
.rank-num {
  width: 24px;
  height: 24px;
  border-radius: 50%;
  background: var(--brand-100);
  color: var(--brand-600);
  font-size: 12px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}
.rank-label {
  flex: 1;
  font-size: 15px;
}
.rank-actions {
  display: inline-flex;
}
.rank-tip {
  font-size: 12px;
  margin-top: 2px;
}
.nps-wrap {
  max-width: 640px;
}
.nps-scale {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}
.nps-btn {
  width: 42px;
  height: 42px;
  border-radius: 10px;
  border: 1px solid var(--border-color);
  background: #fff;
  font-size: 15px;
  font-weight: 600;
  color: var(--text-main);
  cursor: pointer;
  transition: all 0.15s;
}
.nps-btn:hover:not(:disabled) {
  border-color: var(--brand-400);
  color: var(--brand-600);
}
.nps-btn.active {
  background: var(--brand-500);
  border-color: var(--brand-500);
  color: #fff;
}
.nps-btn:disabled {
  cursor: not-allowed;
  opacity: 0.7;
}
.nps-labels {
  display: flex;
  justify-content: space-between;
  margin-top: 8px;
  font-size: 12px;
  max-width: 522px;
}
.matrix-scroll {
  overflow-x: auto;
  max-width: 100%;
}
.matrix-table {
  border-collapse: collapse;
  min-width: 320px;
  max-width: 100%;
}
.matrix-table th,
.matrix-table td {
  border: 1px solid var(--border-color);
  padding: 8px 10px;
  font-size: 14px;
  text-align: center;
  background: #fff;
}
.matrix-table thead th {
  background: #f6f7fc;
  font-weight: 600;
  color: #475069;
  white-space: nowrap;
}
.matrix-table .row-head,
.matrix-table .corner {
  text-align: left;
  background: #fafbff;
  font-weight: 500;
  white-space: nowrap;
  color: #475069;
}
.matrix-table td .el-input,
.matrix-table td .el-select {
  min-width: 110px;
}
.matrix-grid td {
  min-width: 90px;
}
.matrix-grid input[type='radio'],
.matrix-grid input[type='checkbox'] {
  width: 17px;
  height: 17px;
  accent-color: var(--brand-500);
  cursor: pointer;
}
@media (max-width: 640px) {
  .qr-body,
  .qr-desc {
    margin-left: 0;
  }
  .qr-title {
    font-size: 15px;
  }
  .nps-btn {
    width: 36px;
    height: 36px;
    font-size: 14px;
  }
}
</style>
