import { TOKEN_KEY } from '@/api/http'
import type { SSEEvent } from '@/types/agent'

export const AGENT_BASE = '/agent-api'

export class AgentApiError extends Error {
  status: number
  code: string
  body: any

  constructor(status: number, message: string, code = '', body: any = null) {
    super(message)
    this.status = status
    this.code = code
    this.body = body
  }
}

function authHeaders(): Record<string, string> {
  const token = localStorage.getItem(TOKEN_KEY)
  return token ? { Authorization: `Bearer ${token}` } : {}
}

function handleUnauthorized(): void {
  localStorage.removeItem(TOKEN_KEY)
  if (!location.pathname.startsWith('/login') && !location.pathname.startsWith('/register')) {
    const redirect = encodeURIComponent(location.pathname + location.search)
    location.href = `/login?redirect=${redirect}`
  }
}

async function parseError(resp: Response): Promise<AgentApiError> {
  let body: any = null
  let message = '请求失败，请稍后重试'
  try {
    body = await resp.json()
    const detail = body?.detail
    if (typeof detail === 'string') message = detail
    else if (detail) message = JSON.stringify(detail)
    else if (typeof body?.message === 'string') message = body.message
  } catch {
    try {
      message = (await resp.text()) || message
    } catch {
      /* ignore */
    }
  }
  if (resp.status === 401) {
    handleUnauthorized()
  }
  return new AgentApiError(resp.status, message, body?.code || '', body)
}

export async function agentFetch<T = any>(
  path: string,
  options: { method?: string; body?: any; params?: Record<string, any>; signal?: AbortSignal } = {},
): Promise<T> {
  let url = AGENT_BASE + path
  if (options.params) {
    const qs = new URLSearchParams()
    Object.entries(options.params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '') qs.append(k, String(v))
    })
    const s = qs.toString()
    if (s) url += (url.includes('?') ? '&' : '?') + s
  }
  const headers: Record<string, string> = { Accept: 'application/json', ...authHeaders() }
  let body: string | undefined
  if (options.body !== undefined) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(options.body)
  }
  let resp: Response
  try {
    resp = await fetch(url, {
      method: options.method || 'GET',
      headers,
      body,
      signal: options.signal,
    })
  } catch (e: any) {
    if (e?.name === 'AbortError') throw e
    throw new AgentApiError(0, '无法连接 AI 助手服务，请确认服务已启动', 'network_error')
  }
  if (!resp.ok) throw await parseError(resp)
  if (resp.status === 204) return undefined as T
  const contentType = resp.headers.get('content-type') || ''
  if (contentType.includes('application/json')) return (await resp.json()) as T
  return (await resp.text()) as unknown as T
}

export interface StreamSSEOptions {
  method?: 'GET' | 'POST'
  body?: any
  signal?: AbortSignal
  onEvent: (evt: SSEEvent) => void
}

/** 使用 fetch + ReadableStream 解析 text/event-stream（支持 POST 与 Authorization 头）。 */
export async function streamSSE(path: string, options: StreamSSEOptions): Promise<void> {
  const headers: Record<string, string> = {
    Accept: 'text/event-stream',
    ...authHeaders(),
  }
  let body: string | undefined
  if (options.body !== undefined) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(options.body)
  }
  let resp: Response
  try {
    resp = await fetch(AGENT_BASE + path, {
      method: options.method || 'POST',
      headers,
      body,
      signal: options.signal,
    })
  } catch (e: any) {
    if (e?.name === 'AbortError') throw e
    throw new AgentApiError(0, '无法连接 AI 助手服务，请确认服务已启动', 'network_error')
  }
  if (!resp.ok) throw await parseError(resp)
  if (!resp.body) throw new AgentApiError(0, '响应不支持流式读取', 'stream_error')

  const reader = resp.body.getReader()
  const decoder = new TextDecoder('utf-8')
  let buffer = ''
  let eventType = 'message'
  let dataLines: string[] = []
  let eventId: string | undefined

  const dispatch = () => {
    if (!dataLines.length) {
      eventType = 'message'
      eventId = undefined
      return
    }
    const raw = dataLines.join('\n')
    let data: any = raw
    try {
      data = JSON.parse(raw)
    } catch {
      /* 保留字符串 */
    }
    const evt: SSEEvent = { id: eventId, event: eventType || 'message', data }
    eventType = 'message'
    dataLines = []
    eventId = undefined
    try {
      options.onEvent(evt)
    } catch (e) {
      console.warn('[sse] onEvent error', e)
    }
  }

  const processFrame = (frame: string) => {
    const lines = frame.split('\n')
    for (const rawLine of lines) {
      const line = rawLine.replace(/\r$/, '')
      if (!line) continue
      if (line.startsWith(':')) continue // 注释/心跳
      const idx = line.indexOf(':')
      const field = idx >= 0 ? line.slice(0, idx) : line
      let value = idx >= 0 ? line.slice(idx + 1) : ''
      if (value.startsWith(' ')) value = value.slice(1)
      if (field === 'event') eventType = value
      else if (field === 'data') dataLines.push(value)
      else if (field === 'id') eventId = value
      else if (field === 'retry') {
        /* ignore */
      }
    }
    dispatch()
  }

  try {
    while (true) {
      const { value, done } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      let idx = buffer.indexOf('\n\n')
      while (idx >= 0) {
        const frame = buffer.slice(0, idx)
        buffer = buffer.slice(idx + 2)
        processFrame(frame)
        idx = buffer.indexOf('\n\n')
      }
    }
    buffer += decoder.decode()
    if (buffer.trim()) {
      processFrame(buffer)
    }
  } finally {
    try {
      reader.releaseLock()
    } catch {
      /* ignore */
    }
  }
}
