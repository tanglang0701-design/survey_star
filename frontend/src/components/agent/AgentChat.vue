<template>
  <section class="agent-chat">
    <header class="chat-header">
      <button type="button" class="mobile-side-btn" title="会话列表" @click="$emit('toggle-sidebar')">
        <el-icon><Expand /></el-icon>
      </button>
      <div class="chat-title" :title="store.thread?.title || 'AI 助手'">
        {{ store.thread?.title || '新会话' }}
      </div>
      <div class="chat-header-actions">
        <el-dropdown trigger="click" :disabled="!store.artifacts.length" @command="onArtifactCommand">
          <button type="button" class="header-btn" :disabled="!store.artifacts.length" title="本会话产物">
            <el-icon><Files /></el-icon>
            <span>产物</span>
            <span v-if="store.artifacts.length" class="count">{{ store.artifacts.length }}</span>
          </button>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item v-for="a in store.artifacts" :key="a.id" :command="a.survey_id">
                <el-icon><Document /></el-icon>{{ a.title }}
              </el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
        <button
          v-if="store.preview.tabs.length"
          type="button"
          class="header-btn"
          :class="{ active: store.preview.open }"
          :title="store.preview.open ? '收起预览面板' : '打开预览面板'"
          @click="store.togglePreviewPanel()"
        >
          <el-icon><View /></el-icon>
          <span>预览</span>
        </button>
      </div>
    </header>

    <div v-if="store.notice" class="notice-bar" :class="store.notice.type">
      <el-icon><Warning /></el-icon>
      <span class="notice-text">{{ store.notice.text }}</span>
      <button type="button" class="notice-close" @click="store.clearNotice()">
        <el-icon><Close /></el-icon>
      </button>
    </div>
    <div v-if="reconnecting" class="reconnect-bar">
      <el-icon class="spin"><Loading /></el-icon>
      连接中断，正在重连（第 {{ store.streaming.reconnectCount }} 次）…
    </div>

    <!-- 空态 -->
    <AgentEmptyState
      v-if="showEmpty"
      :disabled="store.streaming.status === 'streaming'"
      :insufficient="store.insufficientPoints"
      @send="onEmptySend"
    />

    <!-- 消息列表 -->
    <MessageList
      v-else
      ref="messageListRef"
      :messages="store.messages"
      :loading="store.messagesLoading"
      :has-more="store.hasMoreMessages"
      :loading-more="store.messagesLoading"
      :streaming-message-id="activeStreamingMessageId"
      :can-regenerate="canRegenerate"
      @load-older="store.loadOlderMessages()"
      @regenerate="store.regenerate()"
      @open-artifact="(a) => store.openArtifact(a)"
      @open-citation="(c) => store.openHelpCitation(c)"
      @interaction-action="onInteractionAction"
    />

    <!-- 输入区 -->
    <AgentComposer
      v-if="!showEmpty"
      v-model="inputText"
      :streaming="store.streaming.status === 'streaming'"
      :stopping="store.streaming.stopping"
      :disabled="composerDisabled"
      :disabled-placeholder="disabledPlaceholder"
      :placeholder="composerPlaceholder"
      :insufficient-points="store.insufficientPoints && !composerDisabled"
      @send="onSend"
      @stop="store.stopRun()"
    />
    <div class="chat-disclaimer">内容由 AI 生成，请仔细甄别生成结果</div>
  </section>
</template>

<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useAgentStore } from '@/stores/agent'
import AgentEmptyState from './AgentEmptyState.vue'
import AgentComposer from './AgentComposer.vue'
import MessageList from './MessageList.vue'

defineEmits<{ (e: 'toggle-sidebar'): void }>()

const store = useAgentStore()
const inputText = ref('')
const messageListRef = ref<any>(null)

const showEmpty = computed(
  () =>
    !store.messages.length &&
    !store.messagesLoading &&
    store.streaming.status !== 'streaming' &&
    !store.pendingInteraction,
)

const activeStreamingMessageId = computed(() =>
  store.streaming.status === 'streaming' ? store.streaming.messageId : null,
)

const approvalPending = computed(
  () => !!store.pendingInteraction && store.pendingInteraction.kind === 'approval',
)
const askPending = computed(
  () => !!store.pendingInteraction && store.pendingInteraction.kind === 'ask_user',
)

const composerDisabled = computed(() => {
  if (store.streaming.status === 'streaming') return true
  if (approvalPending.value) return true
  return false
})

const disabledPlaceholder = computed(() => {
  if (approvalPending.value) return '请先处理上方的审批请求'
  if (store.streaming.status === 'streaming') return 'AI 助手正在生成…'
  return ''
})

const composerPlaceholder = computed(() => {
  if (askPending.value) return '继续对 AI 助手说…（也可直接在上方卡片中选择）'
  return '继续对 AI 助手说…'
})

const reconnecting = computed(
  () => store.streaming.status === 'streaming' && store.streaming.reconnectCount > 0,
)

const canRegenerate = computed(() => {
  if (store.streaming.status !== 'idle') return false
  if (store.pendingInteraction) return false
  return store.messages.some((m) => m.role === 'assistant' && m.status !== 'streaming')
})

async function onEmptySend(text: string) {
  await store.sendMessage(text)
}

async function onSend(text: string) {
  inputText.value = ''
  if (askPending.value) {
    await store.resumeInteraction('text', { text })
  } else {
    await store.sendMessage(text)
  }
  await nextTick()
  messageListRef.value?.scrollToBottom(false)
}

async function onInteractionAction(interactionId: string, action: string, payload?: any) {
  if (action === 'submit') {
    await store.resumeInteraction('submit', { answers: payload?.answers || {} })
  } else {
    await store.resumeInteraction(action, payload)
  }
}

function onArtifactCommand(surveyId: number) {
  const a = store.artifacts.find((x) => x.survey_id === surveyId)
  if (a) store.openArtifact(a)
}

watch(
  () => store.activeThreadId,
  () => {
    inputText.value = ''
  },
)
</script>

<style scoped>
.agent-chat {
  flex: 1;
  min-width: 0;
  height: 100%;
  min-height: 0;
  display: flex;
  flex-direction: column;
  background: #fff;
  position: relative;
}
.chat-header {
  height: 52px;
  flex: none;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 0 20px;
  border-bottom: 1px solid var(--border-color);
  background: #fff;
}
.mobile-side-btn {
  display: none;
  border: none;
  background: transparent;
  color: #475467;
  padding: 5px;
  border-radius: 7px;
  cursor: pointer;
}
.chat-title {
  flex: 1;
  min-width: 0;
  font-size: 14.5px;
  font-weight: 500;
  color: #1d2433;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.chat-header-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}
.header-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 30px;
  border: 1px solid #e3e7f1;
  background: #fff;
  color: #5b6478;
  font-size: 12px;
  font-weight: 400;
  padding: 0 10px;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.15s;
}
.header-btn:hover:not(:disabled) {
  border-color: #a5b4fc;
  color: var(--brand-600);
  background: #f7f8ff;
}
.header-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
.header-btn.active {
  border-color: #c7d2fe;
  color: #4338ca;
  background: #eef2ff;
}
.count {
  font-size: 11px;
  background: #e0e7ff;
  color: #4338ca;
  border-radius: 999px;
  padding: 0 5px;
  line-height: 16px;
}
.notice-bar,
.reconnect-bar {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 20px;
  font-size: 13px;
  border-bottom: 1px solid transparent;
}
.notice-bar.info {
  background: #eef2ff;
  color: #4338ca;
  border-color: #dfe5ff;
}
.notice-bar.success {
  background: #e8f8ee;
  color: #15803d;
  border-color: #c7ead5;
}
.notice-bar.warning {
  background: #fffaf0;
  color: #b45309;
  border-color: #f3d9a4;
}
.notice-bar.error {
  background: #fef2f2;
  color: #b91c1c;
  border-color: #fecaca;
}
.notice-text {
  flex: 1;
  min-width: 0;
}
.notice-close {
  border: none;
  background: transparent;
  color: inherit;
  cursor: pointer;
  padding: 2px;
  display: inline-flex;
  opacity: 0.7;
}
.reconnect-bar {
  background: #fffaf0;
  color: #b45309;
  border-color: #f3d9a4;
}
.chat-disclaimer {
  flex: none;
  text-align: center;
  font-size: 11px;
  color: #a8b0c0;
  padding: 4px 12px 8px;
  background: #fff;
}
.spin {
  animation: spin 1s linear infinite;
}
@keyframes spin {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}
@media (max-width: 768px) {
  .mobile-side-btn {
    display: inline-flex;
  }
  .chat-header {
    padding: 0 12px;
    height: 48px;
  }
}
</style>
