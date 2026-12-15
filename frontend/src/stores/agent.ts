import { defineStore } from 'pinia'
import router from '@/router'
import { aiPointsApi } from '@/api'
import { agentApi } from '@/api/agent'
import { AgentApiError } from '@/utils/sse'
import type {
  ActiveRun,
  Artifact,
  Block,
  ChatMessage,
  Citation,
  Interaction,
  MemoryItem,
  PreviewTab,
  SSEEvent,
  ThreadDetailResponse,
  ThreadSummary,
} from '@/types/agent'

const AGENT_NAMES: Record<string, string> = {
  survey_builder: '问卷创建',
  webpage_builder: '网页生成',
  report_analyst: '报告分析',
}

function sleep(ms: number) {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

function idleStreaming() {
  return {
    runId: null as string | null,
    messageId: null as string | null,
    status: 'idle' as 'idle' | 'streaming' | 'waiting_input',
    stopping: false,
    lastSeq: 0,
    controller: null as AbortController | null,
    reconnectCount: 0,
  }
}

export const useAgentStore = defineStore('agent', {
  state: () => ({
    threads: [] as ThreadSummary[],
    threadsLoading: false,
    threadsHasMore: false,
    activeThreadId: null as string | null,
    thread: null as ThreadSummary | null,
    messages: [] as ChatMessage[],
    messagesLoading: false,
    hasMoreMessages: false,
    streaming: idleStreaming(),
    pendingInteraction: null as Interaction | null,
    balance: null as number | null,
    artifacts: [] as Artifact[],
    preview: {
      open: false,
      tabs: [] as PreviewTab[],
      activeKey: null as string | null,
      device: 'desktop' as 'desktop' | 'mobile',
    },
    sidebarCollapsed: localStorage.getItem('agent_sidebar_collapsed') === '1',
    notice: null as { type: 'info' | 'warning' | 'error' | 'success'; text: string } | null,
    memory: {
      items: [] as MemoryItem[],
      enabled: true,
      loading: false,
    },
  }),

  getters: {
    isStreaming: (s) => s.streaming.status === 'streaming',
    insufficientPoints: (s) => s.balance !== null && s.balance < 1,
    activePreviewTab(s): PreviewTab | null {
      return s.preview.tabs.find((t) => t.key === s.preview.activeKey) || null
    },
  },

  actions: {
    // ---------------- 基础 ----------------
    setNotice(text: string, type: 'info' | 'warning' | 'error' | 'success' = 'info') {
      this.notice = { type, text }
      if (type === 'success' || type === 'info') {
        setTimeout(() => {
          if (this.notice?.text === text) this.notice = null
        }, 3500)
      }
    },
    clearNotice() {
      this.notice = null
    },
    toggleSidebar() {
      this.sidebarCollapsed = !this.sidebarCollapsed
      localStorage.setItem('agent_sidebar_collapsed', this.sidebarCollapsed ? '1' : '0')
    },
    agentLabel(agent?: string) {
      if (!agent || agent === 'main') return ''
      return AGENT_NAMES[agent] || agent
    },

    resetStreaming() {
      this.streaming = idleStreaming()
    },

    // ---------------- 会话列表 ----------------
    async loadThreads(reset = true) {
      if (this.threadsLoading && !reset) return
      this.threadsLoading = true
      try {
        const params: any = { limit: 30 }
        if (!reset && this.threads.length) {
          const last = this.threads[this.threads.length - 1]
          if (last.updated_at) params.before_updated_at = last.updated_at
        }
        const data = await agentApi.listThreads(params)
        if (reset) this.threads = data.items || []
        else {
          const seen = new Set(this.threads.map((t) => t.id))
          this.threads.push(...(data.items || []).filter((t) => !seen.has(t.id)))
        }
        this.threadsHasMore = !!data.has_more
      } catch (e: any) {
        if (e?.name !== 'AbortError') this.setNotice(e?.message || '加载会话列表失败', 'error')
      } finally {
        this.threadsLoading = false
      }
    },

    async loadMoreThreads() {
      if (this.threadsLoading || !this.threadsHasMore) return
      await this.loadThreads(false)
    },

    async createThread(): Promise<ThreadSummary | null> {
      try {
        const t = await agentApi.createThread()
        if (!this.threads.some((x) => x.id === t.id)) this.threads.unshift(t)
        this.activeThreadId = t.id
        this.thread = t
        this.messages = []
        this.artifacts = []
        this.pendingInteraction = null
        this.preview.tabs = []
        this.preview.activeKey = null
        this.preview.open = false
        this.resetStreaming()
        await router.replace(`/agent/${t.id}`)
        return t
      } catch (e: any) {
        this.setNotice(e?.message || '创建会话失败', 'error')
        return null
      }
    },

    async renameThread(id: string, title: string) {
      try {
        const updated = await agentApi.patchThread(id, { title })
        const item = this.threads.find((t) => t.id === id)
        if (item) item.title = updated.title
        if (this.thread?.id === id) this.thread.title = updated.title
        return true
      } catch (e: any) {
        this.setNotice(e?.message || '重命名失败', 'error')
        return false
      }
    },

    async deleteThread(id: string) {
      try {
        await agentApi.deleteThread(id)
        this.threads = this.threads.filter((t) => t.id !== id)
        if (this.activeThreadId === id) {
          this.streaming.controller?.abort()
          this.activeThreadId = null
          this.thread = null
          this.messages = []
          this.artifacts = []
          this.pendingInteraction = null
          this.preview.tabs = []
          this.preview.activeKey = null
          this.preview.open = false
          this.resetStreaming()
          await router.replace('/agent')
        }
        return true
      } catch (e: any) {
        this.setNotice(e?.message || '删除会话失败', 'error')
        return false
      }
    },

    // ---------------- 会话详情/消息 ----------------
    async reloadThreadMessages(threadId?: string) {
      const id = threadId || this.activeThreadId
      if (!id) return
      try {
        const data = await agentApi.listMessages(id, { limit: 50 })
        if (this.activeThreadId !== id) return
        this.messages = (data.items || []).map((m) => ({ ...m }))
        this.hasMoreMessages = !!data.has_more
      } catch (e: any) {
        if (e?.name !== 'AbortError') this.setNotice(e?.message || '加载消息失败', 'error')
      }
    },

    async loadOlderMessages() {
      const id = this.activeThreadId
      if (!id || this.messagesLoading || !this.hasMoreMessages) return
      const first = this.messages.find((m) => typeof m.position === 'number')
      if (!first) return
      this.messagesLoading = true
      try {
        const data = await agentApi.listMessages(id, {
          limit: 30,
          before_position: first.position,
        })
        if (this.activeThreadId !== id) return
        const seen = new Set(this.messages.map((m) => m.id))
        const older = (data.items || []).filter((m) => !seen.has(m.id))
        this.messages = [...older, ...this.messages]
        this.hasMoreMessages = !!data.has_more
      } catch (e: any) {
        if (e?.name !== 'AbortError') this.setNotice(e?.message || '加载历史消息失败', 'error')
      } finally {
        this.messagesLoading = false
      }
    },

    async refreshThreadMeta(threadId?: string): Promise<ThreadDetailResponse | null> {
      const id = threadId || this.activeThreadId
      if (!id) return null
      try {
        const detail = await agentApi.getThread(id)
        if (this.activeThreadId !== id) return detail
        this.thread = detail.thread
        const idx = this.threads.findIndex((t) => t.id === id)
        if (idx >= 0) {
          this.threads[idx] = { ...this.threads[idx], title: detail.thread.title, updated_at: detail.thread.updated_at }
        }
        this.artifacts = detail.artifacts || []
        this.pendingInteraction = detail.pending_interaction || null
        return detail
      } catch (e: any) {
        if (e?.name !== 'AbortError') this.setNotice(e?.message || '加载会话失败', 'error')
        return null
      }
    },

    async selectThread(id?: string) {
      // 中止上一个会话的流（后台任务仍会继续）
      this.streaming.controller?.abort()
      this.resetStreaming()
      this.pendingInteraction = null
      this.notice = null
      this.messages = []
      this.artifacts = []
      this.thread = null
      this.preview.tabs = []
      this.preview.activeKey = null
      this.preview.open = false
      if (!id) {
        this.activeThreadId = null
        this.messagesLoading = false
        return
      }
      this.activeThreadId = id
      const known = this.threads.find((t) => t.id === id)
      if (known) this.thread = known
      this.messagesLoading = true
      try {
        const [detail, msgData] = await Promise.all([
          agentApi.getThread(id),
          agentApi.listMessages(id, { limit: 50 }),
        ])
        if (this.activeThreadId !== id) return
        this.thread = detail.thread
        this.artifacts = detail.artifacts || []
        this.pendingInteraction = detail.pending_interaction || null
        this.messages = (msgData.items || []).map((m) => ({ ...m }))
        this.hasMoreMessages = !!msgData.has_more
        this.messagesLoading = false
        if (detail.active_run && detail.active_run.status === 'running') {
          await this.attachActiveRun(id, detail.active_run)
        }
      } catch (e: any) {
        if (this.activeThreadId === id) this.messagesLoading = false
        if (e?.name !== 'AbortError') this.setNotice(e?.message || '加载会话失败', 'error')
      }
    },

    async attachActiveRun(threadId: string, run: ActiveRun) {
      this.streaming = {
        ...idleStreaming(),
        status: 'streaming',
        runId: run.id,
        messageId: run.message_id,
        lastSeq: run.last_seq || 0,
        controller: new AbortController(),
      }
      const ctrl = this.streaming.controller!
      try {
        await agentApi.reattachStream(
          threadId,
          { run_id: run.id, after_seq: run.last_seq || 0 },
          { signal: ctrl.signal, onEvent: (evt) => this.onStreamEvent(evt) },
        )
      } catch (e: any) {
        if (e?.name !== 'AbortError') {
          // 忽略：下面统一刷新权威状态
        }
      }
      if (this.activeThreadId !== threadId) return
      // 流结束（完成/暂停/断开）后刷新数据库中的权威消息与交互状态
      this.resetStreaming()
      await this.refreshThreadMeta(threadId)
      await this.reloadThreadMessages(threadId)
    },

    // ---------------- 流式事件处理 ----------------
    currentAssistantMessage(): ChatMessage | null {
      if (this.streaming.messageId) {
        const m = this.messages.find((x) => x.id === this.streaming.messageId && x.role === 'assistant')
        if (m) return m
      }
      for (let i = this.messages.length - 1; i >= 0; i--) {
        if (this.messages[i].role === 'assistant') return this.messages[i]
      }
      return null
    },

    ensureAssistantMessage(): ChatMessage {
      if (this.streaming.messageId) {
        const m = this.messages.find((x) => x.id === this.streaming.messageId && x.role === 'assistant')
        if (m) return m
      }
      // 取最后一个 assistant 消息（可能还是临时占位）
      for (let i = this.messages.length - 1; i >= 0; i--) {
        const m = this.messages[i]
        if (m.role === 'assistant' && m.status === 'streaming') return m
      }
      const temp: ChatMessage = {
        id: this.streaming.messageId || `temp-${Date.now()}`,
        role: 'assistant',
        blocks: [],
        status: 'streaming',
      }
      this.messages.push(temp)
      this.streaming.messageId = temp.id
      return temp
    },

    rebindAssistantId(newId: string) {
      if (!newId) return
      const current = this.streaming.messageId
      const byNew = this.messages.find((m) => m.id === newId && m.role === 'assistant')
      if (byNew) {
        // 已存在正式消息（例如 resume），更新目标
        this.streaming.messageId = newId
        return
      }
      const placeholder = current ? this.messages.find((m) => m.id === current) : null
      if (placeholder && placeholder.role === 'assistant') {
        placeholder.id = newId
        this.streaming.messageId = newId
      } else {
        this.streaming.messageId = newId
        const temp: ChatMessage = { id: newId, role: 'assistant', blocks: [], status: 'streaming' }
        this.messages.push(temp)
      }
    },

    finishThinking(msg: ChatMessage) {
      for (let i = msg.blocks.length - 1; i >= 0; i--) {
        const b = msg.blocks[i]
        if (b.type === 'thinking') {
          if (!b.done) b.done = true
          break
        }
      }
    },

    onStreamEvent(evt: SSEEvent) {
      const seq = Number(evt.id)
      if (!Number.isNaN(seq) && seq > 0) this.streaming.lastSeq = Math.max(this.streaming.lastSeq, seq)
      try {
        this.handleEvent(evt.event, evt.data || {})
      } catch (e) {
        console.warn('[agent] handle event error', evt.event, e)
      }
    },

    handleEvent(event: string, data: any) {
      if (event === 'run_start') {
        this.streaming.runId = data.run_id || this.streaming.runId
        if (data.message_id) this.rebindAssistantId(data.message_id)
        return
      }
      if (event === 'message_start') {
        if (data.message_id) this.rebindAssistantId(data.message_id)
        return
      }
      if (event === 'title') {
        if (data.thread_id) {
          const t = this.threads.find((x) => x.id === data.thread_id)
          if (t) t.title = data.title
          if (this.thread && this.thread.id === data.thread_id) this.thread.title = data.title
        }
        return
      }
      if (event === 'thinking_delta') {
        const msg = this.ensureAssistantMessage()
        const delta = String(data.delta || '')
        if (!delta) return
        const last = msg.blocks[msg.blocks.length - 1]
        if (last && last.type === 'thinking' && !last.done) {
          last.text += delta
        } else {
          this.finishThinking(msg)
          msg.blocks.push({ type: 'thinking', text: delta, done: false })
        }
        return
      }
      if (event === 'text_delta') {
        const msg = this.ensureAssistantMessage()
        const delta = String(data.delta || '')
        if (!delta) return
        this.finishThinking(msg)
        const last = msg.blocks[msg.blocks.length - 1]
        if (last && last.type === 'text') {
          last.text += delta
        } else {
          msg.blocks.push({ type: 'text', text: delta })
        }
        return
      }
      if (event === 'tool_start') {
        const msg = this.ensureAssistantMessage()
        this.finishThinking(msg)
        msg.blocks.push({
          type: 'tool',
          id: data.tool_call_id,
          name: data.name,
          displayName: data.display_name,
          agent: data.agent || 'main',
          argsSummary: data.args_summary || '',
          args: data.args,
          status: 'running',
        })
        return
      }
      if (event === 'tool_end') {
        const msg = this.ensureAssistantMessage()
        for (let i = msg.blocks.length - 1; i >= 0; i--) {
          const b = msg.blocks[i]
          if (b.type === 'tool' && b.id === data.tool_call_id) {
            b.status = data.status === 'ok' ? 'ok' : 'error'
            b.durationMs = data.duration_ms
            b.resultSummary = data.result_summary || ''
            if (data.result !== undefined) b.result = data.result
            if (data.error) b.error = data.error
            break
          }
        }
        return
      }
      if (event === 'artifact') {
        const msg = this.ensureAssistantMessage()
        const artifact: Artifact = data.artifact
        if (!artifact) return
        const existingBlock = msg.blocks.find(
          (b) => b.type === 'artifact' && b.artifact.survey_id === artifact.survey_id,
        )
        if (existingBlock && existingBlock.type === 'artifact') {
          existingBlock.artifact = artifact
        } else {
          msg.blocks.push({ type: 'artifact', artifact })
        }
        const idx = this.artifacts.findIndex((a) => a.survey_id === artifact.survey_id)
        const isNew = idx < 0
        const statusChanged = !isNew && this.artifacts[idx].status !== artifact.status
        if (isNew) this.artifacts.unshift(artifact)
        else this.artifacts[idx] = artifact
        // 自动打开预览：创建/编辑问卷、考试、网页成功后无需再手动点「预览」
        const lastTool = [...msg.blocks]
          .reverse()
          .find((b) => b.type === 'tool') as any
        const autoPreviewTools = new Set([
          'create_survey',
          'create_webpage',
          'save_webpage_html',
          'save_design',
          'update_survey',
          'duplicate_survey',
        ])
        if (
          lastTool &&
          autoPreviewTools.has(lastTool.name) &&
          (isNew || statusChanged)
        ) {
          this.openArtifact(artifact)
        }
        return
      }
      if (event === 'citation') {
        const msg = this.ensureAssistantMessage()
        const citations: Citation[] = data.citations || []
        if (citations.length) msg.blocks.push({ type: 'citation', citations })
        return
      }
      if (event === 'interaction_request') {
        const msg = this.ensureAssistantMessage()
        const inter: Interaction = {
          id: data.interaction_id,
          kind: data.kind,
          source_agent: data.source_agent || 'main',
          status: 'pending',
          payload: data.payload || {},
          message_id: msg.id,
        }
        msg.blocks.push({ type: 'interaction', interaction: inter })
        this.pendingInteraction = inter
        return
      }
      if (event === 'interaction_resolved') {
        if (data.run_id) this.streaming.runId = data.run_id
        for (const m of this.messages) {
          for (const b of m.blocks) {
            if (b.type === 'interaction' && b.interaction.id === data.interaction_id) {
              b.interaction.status = data.status
              if (data.response) b.interaction.response = data.response
            }
          }
        }
        if (this.pendingInteraction?.id === data.interaction_id) this.pendingInteraction = null
        return
      }
      if (event === 'run_paused') {
        const msg = this.currentAssistantMessage()
        if (msg) {
          msg.status = 'waiting_input'
          // 兜底：从 blocks 恢复 pending interaction
          if (!this.pendingInteraction) {
            for (let i = msg.blocks.length - 1; i >= 0; i--) {
              const b = msg.blocks[i]
              if (b.type === 'interaction' && b.interaction.status === 'pending') {
                this.pendingInteraction = { ...b.interaction, message_id: msg.id }
                break
              }
            }
          }
        }
        this.streaming.status = 'waiting_input'
        this.streaming.runId = null
        this.streaming.messageId = null
        this.streaming.controller = null
        this.streaming.stopping = false
        return
      }
      if (event === 'run_done') {
        const msg =
          (data.message_id && this.messages.find((m) => m.id === data.message_id)) ||
          this.currentAssistantMessage()
        if (msg) {
          msg.status =
            data.status === 'completed' ? 'done' : data.status === 'stopped' ? 'stopped' : 'error'
          if (data.usage) msg.usage = data.usage
          if (data.points !== undefined) msg.points = data.points
          if (data.billing_warning) msg.billing_warning = data.billing_warning
          if (data.error) msg.error = data.error
        }
        if (data.balance !== undefined && data.balance !== null) this.balance = data.balance
        if (data.billing_warning) this.setNotice(data.billing_warning, 'warning')
        this.pendingInteraction = null
        this.resetStreaming()
        const now = new Date().toISOString()
        if (this.thread) this.thread.updated_at = now
        const item = this.threads.find((t) => t.id === this.activeThreadId)
        if (item) {
          item.updated_at = now
          // 当前会话置顶
          this.threads = [item, ...this.threads.filter((t) => t.id !== item.id)]
        }
        return
      }
      if (event === 'error') {
        const msg = this.ensureAssistantMessage()
        msg.blocks.push({ type: 'error', code: data.code, message: data.message || '发生错误' })
        if (data.code === 'insufficient_points') this.setNotice(data.message || 'AI 点数不足', 'error')
        return
      }
    },

    async reconnectActive(): Promise<boolean> {
      const threadId = this.activeThreadId
      const runId = this.streaming.runId
      if (!threadId || !runId) return false
      for (let attempt = 1; attempt <= 3; attempt++) {
        this.streaming.reconnectCount = attempt
        await sleep([1000, 2000, 4000][attempt - 1])
        try {
          const ctrl = new AbortController()
          this.streaming.controller = ctrl
          await agentApi.reattachStream(
            threadId,
            { run_id: runId, after_seq: this.streaming.lastSeq },
            { signal: ctrl.signal, onEvent: (evt) => this.onStreamEvent(evt) },
          )
          return true
        } catch (e: any) {
          if (e?.name === 'AbortError') return true
          if (e instanceof AgentApiError && (e.status === 404 || e.status === 409)) return false
        }
      }
      return false
    },

    async afterStreamClosed() {
      if (this.streaming.status !== 'streaming') return
      // 流在没有 run_done / run_paused 的情况下结束：尝试续读一次，否则刷新权威状态
      if (this.streaming.runId) {
        const okay = await this.reconnectActive()
        if (okay && this.streaming.status !== 'streaming') return
      }
      this.resetStreaming()
      if (this.activeThreadId) {
        await this.refreshThreadMeta(this.activeThreadId)
        await this.reloadThreadMessages(this.activeThreadId)
      }
    },

    async handleStreamFailure(err: any) {
      if (err?.name === 'AbortError') return
      const isHttp = err instanceof AgentApiError && err.status >= 400
      if (!isHttp && this.streaming.status === 'streaming' && this.streaming.runId) {
        const okay = await this.reconnectActive()
        if (okay) {
          this.resetStreaming()
          if (this.activeThreadId) {
            await this.refreshThreadMeta(this.activeThreadId)
            await this.reloadThreadMessages(this.activeThreadId)
          }
          return
        }
      }
      const text = err?.message || '生成中断，请重试'
      if (!isHttp) {
        const msg = this.currentAssistantMessage()
        if (msg) {
          msg.status = 'error'
          msg.blocks.push({ type: 'error', code: err?.code, message: text })
        }
      }
      this.setNotice(text, err instanceof AgentApiError && err.status === 402 ? 'error' : 'error')
      this.resetStreaming()
      if (this.activeThreadId) {
        await this.refreshThreadMeta(this.activeThreadId)
        await this.reloadThreadMessages(this.activeThreadId)
      }
    },

    // ---------------- 发送/停止/重新生成/交互 ----------------
    async sendMessage(text: string) {
      const content = text.trim()
      if (!content) return
      if (this.streaming.status !== 'idle') {
        this.setNotice('当前正在生成中，请稍候', 'info')
        return
      }
      if (this.insufficientPoints) {
        this.setNotice('AI 点数不足，请查看点数余额', 'error')
        return
      }
      this.clearNotice()
      let threadId = this.activeThreadId
      if (!threadId) {
        let t = null
        try {
          t = await agentApi.createThread()
        } catch (e: any) {
          this.setNotice(e?.message || '创建会话失败', 'error')
          return
        }
        this.threads.unshift(t)
        this.activeThreadId = t.id
        this.thread = t
        this.messages = []
        await router.replace(`/agent/${t.id}`)
        threadId = t.id
      }
      const now = Date.now()
      this.messages.push({
        id: `local-user-${now}`,
        role: 'user',
        blocks: [{ type: 'text', text: content }],
        status: 'done',
      })
      const tempId = `temp-${now}`
      this.messages.push({ id: tempId, role: 'assistant', blocks: [], status: 'streaming' })
      this.streaming = {
        ...idleStreaming(),
        status: 'streaming',
        messageId: tempId,
        controller: new AbortController(),
      }
      const ctrl = this.streaming.controller!
      try {
        await agentApi.chat(
          threadId,
          { message: content, client_msg_id: `c-${now}` },
          { signal: ctrl.signal, onEvent: (evt) => this.onStreamEvent(evt) },
        )
        await this.afterStreamClosed()
      } catch (e: any) {
        await this.handleStreamFailure(e)
      }
    },

    async resumeInteraction(action: string, extra?: { answers?: any; text?: string }) {
      const inter = this.pendingInteraction
      const threadId = this.activeThreadId
      if (!inter || !threadId) return
      if (this.streaming.status === 'streaming') {
        this.setNotice('当前正在生成中，请稍候', 'info')
        return
      }
      this.clearNotice()
      const target =
        this.messages.find(
          (m) =>
            m.role === 'assistant' &&
            m.blocks.some((b) => b.type === 'interaction' && b.interaction.id === inter.id),
        ) || this.messages[this.messages.length - 1]
      if (target) {
        target.status = 'streaming'
        this.streaming.messageId = target.id
      }
      this.streaming = {
        ...this.streaming,
        status: 'streaming',
        stopping: false,
        controller: new AbortController(),
        reconnectCount: 0,
      }
      const ctrl = this.streaming.controller!
      if (action === 'text' && extra?.text && target) {
        target.blocks.push({ type: 'user_reply', text: extra.text })
      }
      const body: any = { interaction_id: inter.id, action }
      if (extra?.answers !== undefined) body.answers = extra.answers
      if (extra?.text !== undefined) body.text = extra.text
      try {
        await agentApi.resume(threadId, body, {
          signal: ctrl.signal,
          onEvent: (evt) => this.onStreamEvent(evt),
        })
        await this.afterStreamClosed()
      } catch (e: any) {
        await this.handleStreamFailure(e)
      }
    },

    async regenerate() {
      const threadId = this.activeThreadId
      if (!threadId) return
      if (this.streaming.status !== 'idle') return
      if (this.insufficientPoints) {
        this.setNotice('AI 点数不足，请查看点数余额', 'error')
        return
      }
      let lastIdx = -1
      for (let i = this.messages.length - 1; i >= 0; i--) {
        if (this.messages[i].role === 'assistant') {
          lastIdx = i
          break
        }
      }
      if (lastIdx < 0) return
      this.clearNotice()
      this.messages.splice(lastIdx, 1)
      const tempId = `temp-${Date.now()}`
      this.messages.push({ id: tempId, role: 'assistant', blocks: [], status: 'streaming' })
      this.streaming = {
        ...idleStreaming(),
        status: 'streaming',
        messageId: tempId,
        controller: new AbortController(),
      }
      const ctrl = this.streaming.controller!
      try {
        await agentApi.regenerate(threadId, {
          signal: ctrl.signal,
          onEvent: (evt) => this.onStreamEvent(evt),
        })
        await this.afterStreamClosed()
      } catch (e: any) {
        await this.handleStreamFailure(e)
      }
    },

    async stopRun() {
      const threadId = this.activeThreadId
      if (!threadId || this.streaming.status !== 'streaming' || this.streaming.stopping) return
      this.streaming.stopping = true
      try {
        await agentApi.stop(threadId)
      } catch (e: any) {
        this.streaming.stopping = false
        if (e instanceof AgentApiError && e.status === 409) {
          await this.reloadThreadMessages(threadId)
          this.resetStreaming()
        } else {
          this.setNotice(e?.message || '停止失败', 'error')
        }
      }
    },

    // ---------------- 点数 ----------------
    async loadBalance() {
      try {
        const data = await aiPointsApi.account()
        this.balance = Number(data?.balance ?? 0)
      } catch {
        /* 忽略点数加载失败 */
      }
    },

    // ---------------- 预览面板 ----------------
    openArtifact(artifact: Artifact) {
      const kind: PreviewTab['kind'] =
        artifact.type === 'webpage' ? 'webpage' : artifact.type === 'exam' ? 'exam' : 'survey'
      const key = `survey-${artifact.survey_id}`
      if (!this.preview.tabs.some((t) => t.key === key)) {
        if (this.preview.tabs.length >= 6) this.preview.tabs.shift()
        this.preview.tabs.push({
          key,
          kind,
          surveyId: artifact.survey_id,
          title: artifact.title,
        })
      } else {
        const tab = this.preview.tabs.find((t) => t.key === key)
        if (tab) tab.title = artifact.title
      }
      this.preview.activeKey = key
      this.preview.open = true
    },

    openPreviewTab(tab: PreviewTab) {
      const existing = this.preview.tabs.find((t) => t.key === tab.key)
      if (!existing) {
        if (this.preview.tabs.length >= 6) this.preview.tabs.shift()
        this.preview.tabs.push(tab)
      } else if (tab.title) {
        existing.title = tab.title
      }
      this.preview.activeKey = tab.key
      this.preview.open = true
    },

    openHelpCitation(citation: Citation) {
      const slug = citation.doc_id || citation.slug.replace(/^\/help\//, '')
      this.openPreviewTab({
        key: `help-${slug}`,
        kind: 'help',
        slug,
        title: citation.title || slug,
      })
    },

    closePreviewTab(key: string) {
      const idx = this.preview.tabs.findIndex((t) => t.key === key)
      if (idx < 0) return
      this.preview.tabs.splice(idx, 1)
      if (this.preview.activeKey === key) {
        const next = this.preview.tabs[idx] || this.preview.tabs[idx - 1] || null
        this.preview.activeKey = next ? next.key : null
      }
      if (!this.preview.tabs.length) this.preview.open = false
    },

    closePreview() {
      this.preview.open = false
    },
    togglePreviewPanel() {
      this.preview.open = !this.preview.open
    },
    setPreviewDevice(device: 'desktop' | 'mobile') {
      this.preview.device = device
    },

    // ---------------- 长期记忆 ----------------
    async loadMemory() {
      this.memory.loading = true
      try {
        const data = await agentApi.getMemory()
        this.memory.items = data.items || []
        this.memory.enabled = data.enabled !== false
      } catch (e: any) {
        this.setNotice(e?.message || '加载记忆失败', 'error')
      } finally {
        this.memory.loading = false
      }
    },
    async deleteMemoryItem(key: string) {
      try {
        await agentApi.deleteMemoryItem(key)
        this.memory.items = this.memory.items.filter((i) => i.key !== key)
      } catch (e: any) {
        this.setNotice(e?.message || '删除记忆失败', 'error')
      }
    },
    async clearMemory() {
      try {
        await agentApi.clearMemory()
        this.memory.items = []
      } catch (e: any) {
        this.setNotice(e?.message || '清空记忆失败', 'error')
      }
    },
  },
})
