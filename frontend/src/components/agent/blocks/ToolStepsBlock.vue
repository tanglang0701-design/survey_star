<template>
  <div class="tool-steps">
    <button type="button" class="tool-steps-head" :aria-expanded="expanded" @click="expanded = !expanded">
      <el-icon v-if="running" class="spin"><Loading /></el-icon>
      <el-icon v-else class="done-icon"><CircleCheck /></el-icon>
      <span v-if="running" class="tool-steps-summary">
        正在调用{{ runningTool ? `「${runningTool.displayName || runningTool.name}」` : `${tools.length} 个工具` }}…
      </span>
      <template v-else>
        <span class="tool-steps-summary">调用 {{ tools.length }} 个工具 · 用时 {{ durationText }}</span>
        <span v-if="agentLabel" class="subagent-badge">子代理 · {{ agentLabel }}</span>
        <span v-if="hasError" class="err-count">{{ errorCount }} 个失败</span>
      </template>
      <el-icon class="arrow" :class="{ open: expanded }"><ArrowRight /></el-icon>
    </button>
    <div v-show="expanded" class="tool-steps-body">
      <div v-for="t in tools" :key="t.id" class="tool-step" :class="t.status">
        <div class="tool-step-row">
          <el-icon v-if="t.status === 'running'" class="spin"><Loading /></el-icon>
          <el-icon v-else-if="t.status === 'ok'" class="ok-icon"><Select /></el-icon>
          <el-icon v-else class="err-icon"><CloseBold /></el-icon>
          <span class="tool-name">{{ t.displayName || t.name }}</span>
          <span v-if="t.agent && t.agent !== 'main'" class="subagent-badge small">子代理 · {{ agentName(t.agent) }}</span>
          <span class="tool-args">{{ t.argsSummary }}</span>
          <span class="tool-duration">{{ t.durationMs != null ? `${(t.durationMs / 1000).toFixed(1)} 秒` : '' }}</span>
        </div>
        <div v-if="t.error" class="tool-error">{{ t.error }}</div>
        <div v-if="t.resultSummary && !t.error" class="tool-result">{{ t.resultSummary }}</div>
        <details v-if="t.args && Object.keys(t.args).length" class="tool-detail">
          <summary>查看调用参数</summary>
          <pre>{{ pretty(t.args) }}</pre>
        </details>
        <details v-if="t.result !== undefined" class="tool-detail">
          <summary>查看结果</summary>
          <pre>{{ pretty(t.result) }}</pre>
        </details>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'

const props = defineProps<{
  tools: any[]
}>()

const expanded = ref(false)

const running = computed(() => props.tools.some((t) => t.status === 'running'))
const runningTool = computed(() => props.tools.find((t) => t.status === 'running'))
const hasError = computed(() => props.tools.some((t) => t.status === 'error'))
const errorCount = computed(() => props.tools.filter((t) => t.status === 'error').length)
const agentLabel = computed(() => {
  const agents = new Set(props.tools.map((t) => t.agent || 'main'))
  if (agents.size === 1) {
    const a = [...agents][0]
    return a !== 'main' ? agentName(a) : ''
  }
  return ''
})
const durationText = computed(() => {
  const total = props.tools.reduce((acc, t) => acc + (Number(t.durationMs) || 0), 0)
  if (!total) return '不足 1 秒'
  return total >= 1000 ? `${(total / 1000).toFixed(1)} 秒` : `${total} 毫秒`
})

const AGENT_NAMES: Record<string, string> = {
  survey_builder: '问卷创建',
  webpage_builder: '网页生成',
  report_analyst: '报告分析',
}
function agentName(a: string) {
  return AGENT_NAMES[a] || a
}

function pretty(v: any) {
  try {
    const s = typeof v === 'string' ? v : JSON.stringify(v, null, 2)
    return s.length > 1600 ? s.slice(0, 1600) + '\n…（已截断）' : s
  } catch {
    return String(v)
  }
}
</script>

<style scoped>
.tool-steps {
  margin: 10px 0;
  font-size: 13px;
}
.tool-steps-head {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 10px 5px 4px;
  border: none;
  background: transparent;
  color: #667085;
  cursor: pointer;
  border-radius: 8px;
  font-size: 12.5px;
}
.tool-steps-head:hover {
  background: #f5f7fb;
}
.tool-steps-summary {
  color: #5b6478;
  font-weight: 500;
}
.subagent-badge {
  display: inline-block;
  font-size: 10.5px;
  font-weight: 400;
  padding: 1px 7px;
  border-radius: 999px;
  background: #eef2ff;
  color: #4f46e5;
  white-space: nowrap;
}
.subagent-badge.small {
  font-size: 10.5px;
  padding: 0 6px;
}
.err-count {
  color: #dc2626;
  font-size: 12px;
}
.arrow {
  font-size: 11px;
  transition: transform 0.15s;
  color: #98a2b3;
}
.arrow.open {
  transform: rotate(90deg);
}
.tool-steps-body {
  margin-top: 6px;
  background: #fafbfe;
  border: 1px solid #eef1f6;
  border-radius: 12px;
  padding: 8px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.tool-step {
  background: #fff;
  border: 1px solid #eef0f5;
  border-radius: 9px;
  padding: 8px 11px;
}
.tool-step-row {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}
.tool-name {
  font-weight: 500;
  color: #344054;
  font-size: 12px;
}
.tool-args {
  color: #667085;
  font-size: 11.5px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 280px;
}
.tool-duration {
  margin-left: auto;
  color: #98a2b3;
  font-size: 11.5px;
  font-variant-numeric: tabular-nums;
}
.tool-result {
  margin-top: 4px;
  color: #667085;
  font-size: 11.5px;
  word-break: break-word;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.tool-error {
  margin-top: 4px;
  color: #dc2626;
  font-size: 12px;
  word-break: break-word;
}
.tool-detail {
  margin-top: 4px;
  font-size: 11.5px;
  color: #7a8599;
}
.tool-detail summary {
  cursor: pointer;
  user-select: none;
  outline: none;
}
.tool-detail pre {
  margin: 6px 0 0;
  padding: 8px 10px;
  background: #f5f7fb;
  border-radius: 7px;
  white-space: pre-wrap;
  word-break: break-all;
  max-height: 180px;
  overflow: auto;
  font-size: 11.5px;
  color: #5b6478;
}
.spin {
  animation: spin 1s linear infinite;
  color: var(--brand-500);
}
@keyframes spin {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}
.ok-icon,
.done-icon {
  color: #16a34a;
}
.err-icon {
  color: #dc2626;
}
@media (prefers-reduced-motion: reduce) {
  .spin {
    animation: none;
  }
}
</style>
