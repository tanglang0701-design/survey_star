<template>
  <div class="approval-card" :class="{ resolved: !pending }">
    <div class="approval-head">
      <span class="approval-shield">🛡</span>
      <span class="approval-title">需要你的审批</span>
      <span class="approval-sub">以下操作执行前需要确认</span>
      <span v-if="sourceLabel" class="source-badge">{{ sourceLabel }}</span>
    </div>
    <div class="approval-inner">
      <div class="approval-q">{{ payload.title || '是否确认执行该操作？' }}</div>
      <div v-for="(line, i) in summaryLines" :key="i" class="approval-line">{{ line }}</div>
      <details v-if="argsKeys.length" class="approval-args">
        <summary>查看调用参数</summary>
        <pre>{{ prettyArgs }}</pre>
      </details>
      <div class="approval-actions">
        <template v-if="pending">
          <button type="button" class="btn-reject" :disabled="submitting" @click="decide('reject')">
            拒绝
          </button>
          <button type="button" class="btn-approve" :disabled="submitting" @click="decide('approve')">
            {{ submitting ? '处理中…' : '批准' }}
          </button>
        </template>
        <template v-else>
          <span class="status-tag" :class="statusClass">{{ statusText }}</span>
        </template>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import type { ApprovalPayload, Interaction } from '@/types/agent'

const props = defineProps<{ interaction: Interaction }>()
const emit = defineEmits<{ (e: 'approve'): void; (e: 'reject'): void }>()

const submitting = ref(false)
watch(
  () => props.interaction.status,
  () => {
    submitting.value = false
  },
)

const payload = computed<ApprovalPayload>(() => (props.interaction.payload || {}) as ApprovalPayload)
const pending = computed(() => props.interaction.status === 'pending')
const summaryLines = computed(() => {
  const s = payload.value.summary
  return Array.isArray(s) ? s : []
})
const argsKeys = computed(() => Object.keys(payload.value.args || {}))
const prettyArgs = computed(() => {
  try {
    return JSON.stringify(payload.value.args || {}, null, 2)
  } catch {
    return ''
  }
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
const statusText = computed(() => {
  const map: Record<string, string> = {
    approved: '已批准',
    rejected: '已拒绝',
    cancelled: '已取消',
    expired: '已超时失效',
  }
  return map[props.interaction.status] || props.interaction.status
})
const statusClass = computed(() => (props.interaction.status === 'approved' ? 'ok' : 'no'))

function decide(action: 'approve' | 'reject') {
  if (submitting.value || !pending.value) return
  submitting.value = true
  if (action === 'approve') emit('approve')
  else emit('reject')
}
</script>

<style scoped>
.approval-card {
  margin: 10px 0;
  padding: 13px 14px;
  background: #fffaf0;
  border: 1px solid #f3d9a4;
  border-radius: 14px;
}
.approval-card.resolved {
  background: #fafbfe;
  border-color: var(--border-color);
  opacity: 0.92;
}
.approval-head {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  margin-bottom: 10px;
  font-size: 13px;
}
.approval-shield {
  font-size: 15px;
}
.approval-title {
  font-weight: 600;
  color: #b45309;
}
.approval-sub {
  font-size: 11.5px;
  color: #b98a4a;
}
.source-badge {
  margin-left: auto;
  font-size: 11px;
  padding: 1px 7px;
  border-radius: 999px;
  background: #eef2ff;
  color: #4f46e5;
}
.approval-inner {
  background: #fff;
  border-radius: 10px;
  padding: 12px 14px;
  border: 1px solid #f5e6c8;
}
.approval-q {
  font-weight: 600;
  font-size: 13.5px;
  margin-bottom: 6px;
  color: var(--text-main);
}
.approval-line {
  font-size: 12.5px;
  color: #475467;
  line-height: 1.65;
}
.approval-args {
  margin-top: 8px;
  font-size: 12px;
  color: #667085;
}
.approval-args summary {
  cursor: pointer;
  user-select: none;
}
.approval-args pre {
  margin: 6px 0 0;
  padding: 8px;
  background: #f6f7fb;
  border-radius: 6px;
  font-size: 11.5px;
  max-height: 160px;
  overflow: auto;
  white-space: pre-wrap;
  word-break: break-all;
}
.approval-actions {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  gap: 8px;
  margin-top: 12px;
}
.btn-reject,
.btn-approve {
  height: 32px;
  padding: 0 16px;
  border-radius: 8px;
  font-size: 12.5px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.15s;
}
.btn-reject {
  background: #fff;
  border: 1px solid #e2e5ee;
  color: #d64545;
}
.btn-reject:hover:not(:disabled) {
  background: #fff5f5;
  border-color: #f3b8b8;
}
.btn-approve {
  background: #16a34a;
  border: 1px solid #16a34a;
  color: #fff;
}
.btn-approve:hover:not(:disabled) {
  background: #15803d;
}
.btn-reject:disabled,
.btn-approve:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
.status-tag {
  font-size: 12px;
  font-weight: 600;
  padding: 3px 10px;
  border-radius: 999px;
}
.status-tag.ok {
  background: #e8f8ee;
  color: #15803d;
}
.status-tag.no {
  background: #f3f4f6;
  color: #6b7280;
}
</style>
