<template>
  <div class="ask-card" :class="{ resolved: !pending }">
    <div class="ask-head">
      <span class="ask-icon">❓</span>
      <div class="ask-head-text">
        <div class="ask-title">
          {{ payloadTitle || 'AI 助手需要你补充信息' }}
          <span v-if="sourceLabel" class="source-badge">{{ sourceLabel }}</span>
        </div>
        <div class="ask-sub">
          {{ pending ? '选择或填写回答，也可以直接在下方输入框回复' : resolvedSub }}
        </div>
      </div>
      <div v-if="pending && questions.length" class="ask-progress">
        第 {{ currentIdx + 1 }} / {{ questions.length }} 题
      </div>
    </div>

    <!-- 待处理：向导卡 -->
    <template v-if="pending && questions.length">
      <div class="ask-tabs">
        <button
          v-for="(q, i) in questions"
          :key="q.id"
          type="button"
          class="ask-tab"
          :class="{ active: i === currentIdx, done: isAnswered(q) }"
          @click="currentIdx = i"
        >
          {{ q.header || `第 ${i + 1} 题` }}
        </button>
      </div>
      <div class="ask-body">
        <div class="ask-question">
          <span>{{ currentIdx + 1 }}. {{ current.title }}</span>
          <span v-if="current.type === 'multi'" class="ask-multi-tag">可多选</span>
        </div>
        <div v-if="current.description" class="ask-desc">{{ current.description }}</div>

        <div class="ask-options">
          <button
            v-for="opt in current.options"
            :key="opt.value"
            type="button"
            class="ask-option"
            :class="{ selected: isSelected(current.id, opt.value) }"
            :disabled="submitting"
            @click="toggleOption(current, opt.value)"
          >
            <span class="ask-control" :class="current.type === 'multi' ? 'checkbox' : 'radio'">
              <span v-if="isSelected(current.id, opt.value)" class="ask-control-dot" />
            </span>
            <span class="ask-option-text">
              <span class="ask-option-label">
                {{ opt.label }}
                <span v-if="opt.recommended" class="ask-recommend">推荐</span>
              </span>
              <span v-if="opt.description" class="ask-option-desc">{{ opt.description }}</span>
            </span>
          </button>
          <input
            v-if="current.allow_other !== false"
            class="ask-other"
            type="text"
            placeholder="其他（可选，自己填写）"
            :value="getAnswer(current.id).other"
            :disabled="submitting"
            @input="setOther(current.id, ($event.target as HTMLInputElement).value)"
          />
        </div>

        <div class="ask-footer">
          <div class="ask-skip-wrap">
            <button type="button" class="ask-skip" :disabled="submitting" @click="skipAll">全部跳过</button>
            <span class="ask-skip-hint">跳过后 AI 助手会按合理假设继续</span>
          </div>
          <div class="ask-nav">
            <el-button v-if="currentIdx > 0" :disabled="submitting" @click="currentIdx--">上一题</el-button>
            <el-button v-if="currentIdx < questions.length - 1" type="primary" :disabled="submitting" @click="currentIdx++">
              下一题
            </el-button>
            <el-button v-else type="primary" :loading="submitting" @click="submit">提交</el-button>
          </div>
        </div>
      </div>
    </template>

    <!-- 已解决：只读摘要 -->
    <div v-else-if="!pending" class="ask-resolved-body">
      <template v-if="resolvedMode === 'skip'">
        <div class="resolved-line">已跳过全部问题（AI 助手按合理默认假设继续）</div>
      </template>
      <template v-else-if="resolvedMode === 'text'">
        <div class="resolved-line">用户直接回复：{{ response?.text || '' }}</div>
      </template>
      <template v-else>
        <div v-for="q in questions" :key="q.id" class="resolved-line">
          <span class="resolved-q">{{ q.header || q.title }}：</span>{{ answerSummary(q) }}
        </div>
      </template>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import type { AskPayload, AskQuestion, Interaction } from '@/types/agent'

const props = defineProps<{ interaction: Interaction }>()
const emit = defineEmits<{
  (e: 'submit', answers: Record<string, { selected: string[]; other: string }>): void
  (e: 'skip'): void
}>()

const submitting = ref(false)
const currentIdx = ref(0)
const answers = reactive<Record<string, { selected: string[]; other: string }>>({})

const payload = computed<AskPayload>(() => (props.interaction.payload || { questions: [] }) as AskPayload)
const payloadTitle = computed(() => payload.value.title || '')
const questions = computed<AskQuestion[]>(() => payload.value.questions || [])
const pending = computed(() => props.interaction.status === 'pending')
const response = computed<any>(() => props.interaction.response || null)
const resolvedMode = computed(() => response.value?.mode || (props.interaction.status === 'skipped' ? 'skip' : 'form'))
const current = computed<AskQuestion>(() => {
  const qs = questions.value
  return qs[Math.min(currentIdx.value, Math.max(qs.length - 1, 0))] || { id: '', title: '', type: 'single', options: [] }
})
const sourceLabel = computed(() => {
  const map: Record<string, string> = {
    survey_builder: '问卷创建子代理',
    webpage_builder: '网页生成子代理',
    report_analyst: '报告分析子代理',
  }
  const a = props.interaction.source_agent || 'main'
  return a === 'main' ? '' : map[a] || a
})
const resolvedSub = computed(() => {
  if (resolvedMode.value === 'skip') return '已跳过'
  if (resolvedMode.value === 'text') return '已在输入框回复'
  return '已提交补充信息'
})

function resetState() {
  currentIdx.value = 0
  submitting.value = false
  Object.keys(answers).forEach((k) => delete answers[k])
  for (const q of questions.value) {
    answers[q.id] = { selected: [], other: '' }
  }
  // 已解决时从 response 还原（用于只读摘要）
  const resp = response.value
  if (resp && resp.mode === 'form' && resp.answers) {
    for (const q of questions.value) {
      const a = resp.answers[q.id]
      if (a) {
        answers[q.id] = { selected: Array.isArray(a.selected) ? a.selected : [], other: String(a.other || '') }
      }
    }
  }
}

watch(
  () => [props.interaction.id, props.interaction.status],
  () => resetState(),
  { immediate: true },
)

function getAnswer(qid: string) {
  if (!answers[qid]) answers[qid] = { selected: [], other: '' }
  return answers[qid]
}
function isSelected(qid: string, value: string) {
  return getAnswer(qid).selected.includes(value)
}
function toggleOption(q: AskQuestion, value: string) {
  const a = getAnswer(q.id)
  if (q.type === 'multi') {
    const idx = a.selected.indexOf(value)
    if (idx >= 0) a.selected.splice(idx, 1)
    else a.selected.push(value)
  } else {
    a.selected = a.selected[0] === value ? [] : [value]
  }
}
function setOther(qid: string, val: string) {
  getAnswer(qid).other = val
}
function isAnswered(q: AskQuestion) {
  const a = answers[q.id]
  return !!a && ((a.selected && a.selected.length) || (a.other && a.other.trim()))
}

function answerSummary(q: AskQuestion) {
  const a = getAnswer(q.id)
  const map = Object.fromEntries(q.options.map((o) => [o.value, o.label]))
  const parts: string[] = []
  if (a.selected.length) parts.push(a.selected.map((v) => map[v] || v).join('、'))
  if (a.other.trim()) parts.push(`其他：${a.other.trim()}`)
  return parts.length ? parts.join('；') : '（未回答）'
}

function buildPayload() {
  const out: Record<string, { selected: string[]; other: string }> = {}
  for (const q of questions.value) {
    const a = answers[q.id] || { selected: [], other: '' }
    out[q.id] = { selected: [...a.selected], other: (a.other || '').trim() }
  }
  return out
}

function submit() {
  if (submitting.value) return
  submitting.value = true
  emit('submit', buildPayload())
}
function skipAll() {
  if (submitting.value) return
  submitting.value = true
  emit('skip')
}
</script>

<style scoped>
.ask-card {
  margin: 10px 0;
  border: 1px solid #d9e4ff;
  background: #f6f9ff;
  border-radius: 14px;
  padding: 14px 16px;
}
.ask-card.resolved {
  background: #fafbfe;
  border-color: var(--border-color);
}
.ask-head {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-bottom: 10px;
}
.ask-icon {
  font-size: 16px;
  line-height: 1.3;
}
.ask-head-text {
  flex: 1;
  min-width: 0;
}
.ask-title {
  font-size: 14px;
  font-weight: 600;
  color: #1e3a8a;
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}
.source-badge {
  font-size: 11px;
  font-weight: 500;
  padding: 1px 7px;
  border-radius: 999px;
  background: #eef2ff;
  color: #4f46e5;
}
.ask-sub {
  margin-top: 3px;
  font-size: 11.5px;
  color: #7a869a;
}
.ask-progress {
  font-size: 11.5px;
  color: #4f63d2;
  white-space: nowrap;
  padding-top: 3px;
}
.ask-tabs {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
  margin-bottom: 10px;
}
.ask-tab {
  padding: 4px 12px;
  border-radius: 999px;
  border: 1px solid #dbe2f5;
  background: #fff;
  color: #5b6478;
  font-size: 12px;
  cursor: pointer;
}
.ask-tab.active {
  background: #2563eb;
  border-color: #2563eb;
  color: #fff;
}
.ask-tab.done:not(.active) {
  background: #e8f8ee;
  border-color: #b7e4c7;
  color: #15803d;
}
.ask-body {
  background: #fff;
  border-radius: 12px;
  padding: 14px 16px;
  border: 1px solid #e4ebf7;
}
.ask-question {
  font-size: 13.5px;
  font-weight: 500;
  color: var(--text-main);
  line-height: 1.6;
  margin-bottom: 6px;
}
.ask-multi-tag {
  margin-left: 6px;
  font-size: 11.5px;
  font-weight: 400;
  color: #98a2b3;
}
.ask-desc {
  font-size: 12px;
  color: #667085;
  margin-bottom: 8px;
}
.ask-options {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 8px;
}
.ask-option {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  text-align: left;
  padding: 10px 12px;
  border: 1px solid #e2e6f0;
  border-radius: 10px;
  background: #fff;
  cursor: pointer;
  transition: all 0.15s;
}
.ask-option:hover {
  border-color: var(--brand-400);
  background: #f8f9ff;
}
.ask-option.selected {
  border-color: var(--brand-500);
  background: var(--brand-50);
}
.ask-control {
  width: 16px;
  height: 16px;
  border: 1.5px solid #b9c1d4;
  margin-top: 2px;
  flex: none;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: #fff;
}
.ask-control.radio {
  border-radius: 50%;
}
.ask-control.checkbox {
  border-radius: 4px;
}
.ask-control-dot {
  width: 8px;
  height: 8px;
  border-radius: 2px;
  background: var(--brand-600);
}
.ask-control.radio .ask-control-dot {
  border-radius: 50%;
}
.ask-option-text {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}
.ask-option-label {
  font-size: 13px;
  color: var(--text-main);
  font-weight: 400;
}
.ask-recommend {
  margin-left: 6px;
  font-size: 11px;
  font-weight: 500;
  padding: 0 6px;
  border-radius: 999px;
  background: #eef2ff;
  color: #4f46e5;
}
.ask-option-desc {
  font-size: 11.5px;
  color: #8a94a6;
  line-height: 1.55;
}
.ask-other {
  width: 100%;
  height: 34px;
  padding: 0 12px;
  border: 1px solid #e2e6f0;
  border-radius: 10px;
  font-size: 12.5px;
  color: var(--text-main);
  outline: none;
  background: #fff;
}
.ask-other:focus {
  border-color: var(--brand-400);
}
.ask-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-top: 14px;
  flex-wrap: wrap;
}
.ask-skip-wrap {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.ask-skip {
  border: none;
  background: transparent;
  color: var(--text-main);
  font-size: 12.5px;
  cursor: pointer;
  padding: 4px 0;
  font-weight: 500;
}
.ask-skip:hover {
  color: var(--brand-600);
}
.ask-skip-hint {
  font-size: 12px;
  color: #98a2b3;
}
.ask-nav {
  display: flex;
  gap: 8px;
}
.ask-resolved-body {
  background: #fff;
  border: 1px solid #eef0f6;
  border-radius: 10px;
  padding: 10px 12px;
}
.resolved-line {
  font-size: 12.5px;
  color: #475467;
  line-height: 1.7;
}
.resolved-q {
  color: #5b6478;
  font-weight: 500;
}
</style>
