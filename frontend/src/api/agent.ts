import { agentFetch, streamSSE } from '@/utils/sse'
import type { Artifact, ChatMessage, MemoryItem, SSEEvent, ThreadDetailResponse, ThreadSummary } from '@/types/agent'

type StreamHandlers = { onEvent: (evt: SSEEvent) => void; signal?: AbortSignal }

export const agentApi = {
  listThreads: (params: { limit?: number; before_updated_at?: string } = {}) =>
    agentFetch<{ items: ThreadSummary[]; has_more: boolean }>('/threads', { params }),
  createThread: (body: { title?: string } = {}) =>
    agentFetch<ThreadSummary>('/threads', { method: 'POST', body }),
  getThread: (id: string) => agentFetch<ThreadDetailResponse>(`/threads/${id}`),
  patchThread: (id: string, body: { title: string }) =>
    agentFetch<ThreadSummary>(`/threads/${id}`, { method: 'PATCH', body }),
  deleteThread: (id: string) => agentFetch<{ ok: boolean }>(`/threads/${id}`, { method: 'DELETE' }),
  listMessages: (id: string, params: { limit?: number; before_position?: number } = {}) =>
    agentFetch<{ items: ChatMessage[]; has_more: boolean }>(`/threads/${id}/messages`, { params }),
  listArtifacts: (id: string) => agentFetch<{ items: Artifact[] }>(`/threads/${id}/artifacts`),

  chat: (id: string, body: { message: string; client_msg_id?: string }, h: StreamHandlers) =>
    streamSSE(`/threads/${id}/chat`, {
      method: 'POST',
      body,
      signal: h.signal,
      onEvent: h.onEvent,
    }),
  resume: (
    id: string,
    body: { interaction_id: string; action: string; answers?: any; text?: string },
    h: StreamHandlers,
  ) =>
    streamSSE(`/threads/${id}/resume`, {
      method: 'POST',
      body,
      signal: h.signal,
      onEvent: h.onEvent,
    }),
  regenerate: (id: string, h: StreamHandlers) =>
    streamSSE(`/threads/${id}/regenerate`, {
      method: 'POST',
      body: {},
      signal: h.signal,
      onEvent: h.onEvent,
    }),
  stop: (id: string) => agentFetch<{ ok: boolean; run_id: string }>(`/threads/${id}/stop`, { method: 'POST' }),
  reattachStream: (
    id: string,
    params: { run_id?: string; after_seq?: number },
    h: StreamHandlers,
  ) =>
    streamSSE(
      `/threads/${id}/stream?${new URLSearchParams({
        ...(params.run_id ? { run_id: params.run_id } : {}),
        after_seq: String(params.after_seq ?? 0),
      }).toString()}`,
      { method: 'GET', signal: h.signal, onEvent: h.onEvent },
    ),

  getMemory: () => agentFetch<{ items: MemoryItem[]; enabled: boolean }>('/memory'),
  deleteMemoryItem: (key: string) =>
    agentFetch<{ ok: boolean }>(`/memory/${encodeURIComponent(key)}`, { method: 'DELETE' }),
  clearMemory: () => agentFetch<{ ok: boolean }>('/memory', { method: 'DELETE' }),
}
