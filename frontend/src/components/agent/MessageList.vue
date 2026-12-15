<template>
  <div ref="scrollEl" class="msg-list" @scroll="onScroll">
    <div class="msg-list-inner">
      <div v-if="hasMore" class="load-more">
        <el-button size="small" text :loading="loadingMore" @click="$emit('load-older')">加载更早的消息</el-button>
      </div>
      <div v-if="loading && !messages.length" class="msg-skeleton">
        <el-skeleton :rows="5" animated />
      </div>
      <MessageItem
        v-for="(m, idx) in messages"
        :key="m.id"
        :message="m"
        :is-last-assistant="isLastAssistant(m, idx)"
        :is-active-streaming="!!streamingMessageId && m.id === streamingMessageId"
        :can-regenerate="canRegenerate && isLastAssistant(m, idx)"
        @regenerate="$emit('regenerate')"
        @open-artifact="(a) => $emit('open-artifact', a)"
        @open-citation="(c) => $emit('open-citation', c)"
        @interaction-action="(id, action, payload) => $emit('interaction-action', id, action, payload)"
      />
    </div>
    <transition name="fade">
      <button v-if="!atBottom && messages.length" type="button" class="to-bottom" @click="scrollToBottom(true)">
        <el-icon><ArrowDown /></el-icon>
        <span>回到底部</span>
      </button>
    </transition>
  </div>
</template>

<script setup lang="ts">
import { nextTick, onMounted, ref, watch } from 'vue'
import MessageItem from './MessageItem.vue'
import type { ChatMessage } from '@/types/agent'

const props = defineProps<{
  messages: ChatMessage[]
  loading?: boolean
  hasMore?: boolean
  loadingMore?: boolean
  streamingMessageId?: string | null
  canRegenerate?: boolean
}>()

defineEmits<{
  (e: 'load-older'): void
  (e: 'regenerate'): void
  (e: 'open-artifact', artifact: any): void
  (e: 'open-citation', citation: any): void
  (e: 'interaction-action', interactionId: string, action: string, payload?: any): void
}>()

const scrollEl = ref<HTMLElement | null>(null)
const atBottom = ref(true)
let rafPending = false
let initialScrolled = false

function isNearBottom() {
  const el = scrollEl.value
  if (!el) return true
  return el.scrollHeight - el.scrollTop - el.clientHeight < 100
}

function onScroll() {
  atBottom.value = isNearBottom()
}

function scrollToBottom(smooth = false) {
  const el = scrollEl.value
  if (!el) return
  el.scrollTo({ top: el.scrollHeight, behavior: smooth ? 'smooth' : 'auto' })
  atBottom.value = true
}

function scheduleAutoScroll() {
  if (rafPending) return
  rafPending = true
  requestAnimationFrame(() => {
    rafPending = false
    if (atBottom.value) scrollToBottom(false)
  })
}

function isLastAssistant(m: ChatMessage, idx: number) {
  if (m.role !== 'assistant') return false
  for (let i = idx + 1; i < props.messages.length; i++) {
    if (props.messages[i].role === 'assistant') return false
  }
  // 排除 superseded 之外的状态由后端过滤
  return true
}

watch(
  () => props.messages,
  () => {
    scheduleAutoScroll()
  },
  { deep: true },
)

watch(
  () => props.messages.length,
  async (len) => {
    if (len && !initialScrolled) {
      initialScrolled = true
      await nextTick()
      scrollToBottom(false)
    }
  },
)

onMounted(async () => {
  await nextTick()
  if (props.messages.length) {
    initialScrolled = true
    scrollToBottom(false)
  }
})

defineExpose({ scrollToBottom })
</script>

<style scoped>
.msg-list {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  position: relative;
  padding: 8px 20px 12px;
  scroll-behavior: auto;
}
.msg-list-inner {
  max-width: 820px;
  margin: 0 auto;
}
.load-more {
  text-align: center;
  padding: 4px 0 8px;
}
.msg-skeleton {
  padding: 16px 0;
}
.to-bottom {
  position: sticky;
  bottom: 8px;
  left: 50%;
  transform: translateX(-50%);
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 6px 12px;
  border-radius: 999px;
  border: 1px solid var(--border-color);
  background: #fff;
  color: var(--brand-600);
  font-size: 12px;
  cursor: pointer;
  box-shadow: 0 4px 12px rgba(31, 36, 48, 0.1);
  float: right;
}
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.15s;
}
.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
</style>
