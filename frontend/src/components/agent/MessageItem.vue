<template>
  <!-- 用户消息 -->
  <div v-if="message.role === 'user'" class="msg-row user">
    <div class="user-bubble">
      <div class="user-text">{{ userText }}</div>
      <button type="button" class="mini-btn" title="复制" @click="copyText(userText)">
        <el-icon><CopyDocument /></el-icon>
      </button>
    </div>
  </div>

  <!-- 助手消息 -->
  <div v-else class="msg-row assistant">
    <div class="assistant-body">
      <template v-for="item in renderItems" :key="item.key">
        <ThinkingBlock
          v-if="item.kind === 'thinking'"
          :block="item.block"
          :active="isActiveStreaming && isLastBlock(item.index)"
        />
        <TextBlock
          v-else-if="item.kind === 'text'"
          :text="item.block.text"
          :streaming="isActiveStreaming && isLastBlock(item.index)"
        />
        <ToolStepsBlock v-else-if="item.kind === 'tools'" :tools="item.tools || []" />
        <ArtifactCard
          v-else-if="item.kind === 'artifact'"
          :artifact="item.block.artifact"
          @preview="$emit('open-artifact', item.block.artifact)"
        />
        <CitationList
          v-else-if="item.kind === 'citation'"
          :citations="item.block.citations"
          @open="(c) => $emit('open-citation', c)"
        />
        <template v-else-if="item.kind === 'interaction'">
          <ApprovalCard
            v-if="item.block.interaction.kind === 'approval'"
            :interaction="item.block.interaction"
            @approve="$emit('interaction-action', item.block.interaction.id, 'approve')"
            @reject="$emit('interaction-action', item.block.interaction.id, 'reject')"
          />
          <AskUserCard
            v-else
            :interaction="item.block.interaction"
            @submit="(answers) => $emit('interaction-action', item.block.interaction.id, 'submit', { answers })"
            @skip="$emit('interaction-action', item.block.interaction.id, 'skip')"
          />
        </template>
        <div v-else-if="item.kind === 'user_reply'" class="inline-user-reply">
          <div class="user-bubble">
            <div class="user-text">{{ item.block.text }}</div>
          </div>
        </div>
        <ErrorBlock v-else-if="item.kind === 'error'" :block="item.block" />
      </template>

      <!-- 模型未在正文内写帮助链接时的兜底：自动展示参考链接 -->
      <div v-if="fallbackHelpRefs.length" class="answer-ref-links">
        <span class="ref-label">参考链接：</span>
        <template v-for="(c, i) in fallbackHelpRefs" :key="c.doc_id + c.section">
          <router-link :to="c.slug || '/help/' + c.doc_id" class="ref-link">
            {{ c.title }}<template v-if="c.section"> · {{ c.section.split('>').slice(-1)[0].trim() }}</template>
          </router-link>
          <span v-if="i < fallbackHelpRefs.length - 1" class="ref-sep">|</span>
        </template>
      </div>

      <!-- 正在等待首个输出时的占位 -->
      <div v-if="isActiveStreaming && !message.blocks.length" class="stream-placeholder">
        <span class="dot" /><span class="dot" /><span class="dot" />
      </div>

      <!-- 状态与操作栏 -->
      <div v-if="!isActiveStreaming" class="msg-foot">
        <span v-if="statusLabel" class="msg-status" :class="message.status">{{ statusLabel }}</span>
        <span v-if="message.points != null" class="msg-usage">本轮消耗 {{ message.points }} 点</span>
        <span class="msg-spacer" />
        <div class="msg-actions">
          <button type="button" class="mini-btn" :title="copied ? '已复制' : '复制 Markdown'" @click="copyAssistant">
            <el-icon><component :is="copied ? 'Check' : 'CopyDocument'" /></el-icon>
          </button>
          <button
            v-if="isLastAssistant && canRegenerate"
            type="button"
            class="mini-btn text"
            title="重新生成"
            @click="$emit('regenerate')"
          >
            <el-icon><RefreshRight /></el-icon>
            <span>重新生成</span>
          </button>
        </div>
      </div>
      <div v-if="message.billing_warning" class="billing-warning">
        <el-icon><Warning /></el-icon>{{ message.billing_warning }}
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import ThinkingBlock from './blocks/ThinkingBlock.vue'
import TextBlock from './blocks/TextBlock.vue'
import ToolStepsBlock from './blocks/ToolStepsBlock.vue'
import ArtifactCard from './blocks/ArtifactCard.vue'
import CitationList from './blocks/CitationList.vue'
import ApprovalCard from './blocks/ApprovalCard.vue'
import AskUserCard from './blocks/AskUserCard.vue'
import ErrorBlock from './blocks/ErrorBlock.vue'
import type { ChatMessage } from '@/types/agent'

const props = defineProps<{
  message: ChatMessage
  isLastAssistant?: boolean
  isActiveStreaming?: boolean
  canRegenerate?: boolean
}>()

defineEmits<{
  (e: 'regenerate'): void
  (e: 'open-artifact', artifact: any): void
  (e: 'open-citation', citation: any): void
  (e: 'interaction-action', interactionId: string, action: string, payload?: any): void
}>()

const copied = ref(false)

interface RenderItem {
  kind: string
  block?: any
  tools?: any[]
  index: number
  key: string
}

const renderItems = computed<RenderItem[]>(() => {
  const blocks: any[] = props.message.blocks || []
  const items: RenderItem[] = []
  const artifactItems: RenderItem[] = []
  // 产物卡片不按事件出现位置穿插在消息中间，而是统一展示在本轮助手消息末尾（方便点击预览）
  const latestArtifacts = new Map<number, any>()
  for (const b of blocks) {
    if (b.type === 'artifact' && b.artifact) latestArtifacts.set(b.artifact.survey_id, b)
  }
  let i = 0
  while (i < blocks.length) {
    const b = blocks[i]
    if (b.type === 'tool') {
      const tools: any[] = []
      let j = i
      while (j < blocks.length && blocks[j].type === 'tool') {
        tools.push(blocks[j])
        j++
      }
      items.push({ kind: 'tools', tools, index: i, key: `tools-${i}` })
      i = j
      continue
    }
    if (b.type !== 'artifact') {
      items.push({ kind: b.type, block: b, index: i, key: `${b.type}-${i}` })
    }
    i++
  }
  for (const [surveyId, b] of latestArtifacts) {
    artifactItems.push({
      kind: 'artifact',
      block: b,
      index: blocks.indexOf(b),
      key: `artifact-${surveyId}`,
    })
  }
  return [...items, ...artifactItems]
})

function isLastBlock(index: number) {
  return index >= (props.message.blocks?.length || 0) - 1
}

const userText = computed(() => {
  const b = props.message.blocks?.find((x: any) => x.type === 'text')
  return b && b.type === 'text' ? b.text : ''
})

const fallbackHelpRefs = computed<any[]>(() => {
  const blocks: any[] = props.message.blocks || []
  if (props.message.status === 'streaming') return []
  const text = blocks
    .filter((b) => b.type === 'text')
    .map((b) => b.text || '')
    .join('\n')
  // 正文里已经包含帮助链接时无需兜底
  if (/\/help\//.test(text)) return []
  const seen = new Set<string>()
  const list: any[] = []
  for (const b of blocks) {
    if (b.type !== 'citation') continue
    for (const c of b.citations || []) {
      const key = `${c.doc_id}`
      if (seen.has(key)) continue
      seen.add(key)
      list.push(c)
    }
  }
  return list
})

const statusLabel = computed(() => {
  switch (props.message.status) {
    case 'streaming':
      return ''
    case 'waiting_input':
      return '等待你的回复'
    case 'stopped':
      return '已停止'
    case 'error':
      return '生成失败'
    case 'done':
      return ''
    default:
      return ''
  }
})

async function copyText(text: string) {
  try {
    await navigator.clipboard.writeText(text || '')
  } catch {
    const ta = document.createElement('textarea')
    ta.value = text || ''
    document.body.appendChild(ta)
    ta.select()
    document.execCommand('copy')
    ta.remove()
  }
}

async function copyAssistant() {
  const parts: string[] = []
  const sources: string[] = []
  for (const b of props.message.blocks || []) {
    if (b.type === 'text') parts.push(b.text)
    else if (b.type === 'citation') {
      for (const c of b.citations || []) {
        const line = `- [${c.title}](${c.slug || '/help/' + c.doc_id})`
        if (!sources.includes(line)) sources.push(line)
      }
    }
  }
  let md = parts.join('\n\n')
  if (sources.length) md += '\n\n参考来源：\n' + sources.join('\n')
  await copyText(md)
  copied.value = true
  setTimeout(() => (copied.value = false), 1500)
}
</script>

<style scoped>
.msg-row {
  display: flex;
  margin: 16px 0;
}
.msg-row.user {
  justify-content: flex-end;
}
.msg-row.assistant {
  justify-content: flex-start;
}
.user-bubble {
  max-width: 78%;
  background: #eef1ff;
  border: 1px solid #e0e5ff;
  color: #1d2433;
  border-radius: 16px 16px 4px 16px;
  padding: 9px 13px;
  font-size: 14px;
  line-height: 1.65;
  position: relative;
  display: flex;
  align-items: flex-start;
  gap: 8px;
}
.user-text {
  white-space: pre-wrap;
  word-break: break-word;
}
.inline-user-reply {
  display: flex;
  justify-content: flex-end;
  margin: 10px 0;
}
.inline-user-reply .user-bubble {
  border-radius: 16px 16px 4px 16px;
}
.assistant-body {
  width: 100%;
  min-width: 0;
}
.stream-placeholder {
  display: flex;
  gap: 5px;
  padding: 8px 2px;
}
.stream-placeholder .dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #818cf8;
  animation: msg-blink 1.2s infinite ease-in-out;
}
.stream-placeholder .dot:nth-child(2) {
  animation-delay: 0.2s;
}
.stream-placeholder .dot:nth-child(3) {
  animation-delay: 0.4s;
}
@keyframes msg-blink {
  0%,
  80%,
  100% {
    opacity: 0.25;
  }
  40% {
    opacity: 1;
  }
}
.answer-ref-links {
  margin: 10px 0 4px;
  padding: 8px 11px;
  border-radius: 10px;
  background: #f7f9ff;
  border: 1px solid #e5eaff;
  font-size: 12.5px;
  line-height: 1.65;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 6px;
}
.ref-label {
  color: #667085;
  font-weight: 600;
}
.ref-link {
  color: var(--brand-600);
  text-decoration: underline;
  text-underline-offset: 2px;
  word-break: break-all;
}
.ref-link:hover {
  color: #4338ca;
}
.ref-sep {
  color: #c7d0df;
}
.msg-foot {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 6px;
  min-height: 20px;
  color: #98a2b3;
  font-size: 11.5px;
}
.msg-status.stopped {
  color: #b45309;
}
.msg-status.error {
  color: #dc2626;
}
.msg-status.waiting_input {
  color: var(--brand-600);
}
.msg-spacer {
  flex: 1;
}
.msg-actions {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  opacity: 0.5;
  transition: opacity 0.15s;
}
.msg-row.assistant:hover .msg-actions {
  opacity: 1;
}
.mini-btn {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  border: none;
  background: transparent;
  color: #8a94a6;
  cursor: pointer;
  padding: 3px 6px;
  border-radius: 6px;
  font-size: 11.5px;
}
.mini-btn:hover {
  background: #f1f3f9;
  color: var(--brand-600);
}
.billing-warning {
  display: flex;
  align-items: center;
  gap: 5px;
  margin-top: 6px;
  font-size: 12px;
  color: #b45309;
  background: #fffaf0;
  border: 1px solid #f3d9a4;
  border-radius: 8px;
  padding: 5px 9px;
}
@media (prefers-reduced-motion: reduce) {
  .stream-placeholder .dot {
    animation: none;
  }
}
</style>
