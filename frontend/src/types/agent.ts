export interface ThreadSummary {
  id: string
  title: string
  title_source?: string
  created_at: string | null
  updated_at: string | null
}

export interface ActiveRun {
  id: string
  status: string
  kind?: string
  message_id: string | null
  last_seq: number
  started_at?: string | null
}

export interface Artifact {
  id: string
  survey_id: number
  type: string
  title: string
  status: string
  slug?: string | null
  public_url?: string | null
  question_count?: number | null
  updated_at?: string | null
}

export interface Citation {
  doc_id: string
  title: string
  section: string
  slug: string
  snippet: string
  score?: number
}

export interface AskOption {
  value: string
  label: string
  description?: string
  recommended?: boolean
}

export interface AskQuestion {
  id: string
  header?: string
  title: string
  description?: string
  type: 'single' | 'multi'
  options: AskOption[]
  allow_other?: boolean
  required?: boolean
}

export interface ApprovalPayload {
  title?: string
  action?: string
  action_label?: string
  summary?: string[]
  args?: Record<string, unknown>
  details?: Record<string, unknown>
}

export interface AskPayload {
  title?: string
  questions: AskQuestion[]
  allow_skip_all?: boolean
}

export interface Interaction {
  id: string
  kind: 'approval' | 'ask_user' | string
  status: string
  source_agent?: string
  payload: ApprovalPayload | AskPayload | any
  response?: any
  message_id?: string | null
  created_at?: string | null
}

export interface ThinkingBlock {
  type: 'thinking'
  text: string
  done?: boolean
}

export interface TextBlock {
  type: 'text'
  text: string
}

export interface ToolBlock {
  type: 'tool'
  id: string
  name: string
  displayName?: string
  agent?: string
  argsSummary?: string
  args?: any
  resultSummary?: string
  result?: any
  status: 'running' | 'ok' | 'error'
  durationMs?: number
  error?: string
}

export interface ArtifactBlock {
  type: 'artifact'
  artifact: Artifact
}

export interface CitationBlock {
  type: 'citation'
  citations: Citation[]
}

export interface InteractionBlock {
  type: 'interaction'
  interaction: Interaction
}

export interface ErrorBlock {
  type: 'error'
  code?: string
  message: string
}

export interface UserReplyBlock {
  type: 'user_reply'
  text: string
}

export type Block =
  | ThinkingBlock
  | TextBlock
  | ToolBlock
  | ArtifactBlock
  | CitationBlock
  | InteractionBlock
  | ErrorBlock
  | UserReplyBlock

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  blocks: Block[]
  status: string
  usage?: any
  error?: any
  position?: number
  created_at?: string | null
  // 本地附加字段（非后端返回）
  points?: number | null
  billing_warning?: string | null
}

export interface ThreadDetailResponse {
  thread: ThreadSummary
  active_run: ActiveRun | null
  pending_interaction: Interaction | null
  artifacts: Artifact[]
}

export interface MemoryItem {
  key: string
  text: string
  updated_at?: string | null
}

export interface SSEEvent {
  id?: string
  event: string
  data: any
}

export interface PreviewTab {
  key: string
  kind: 'survey' | 'exam' | 'webpage' | 'help'
  surveyId?: number
  slug?: string
  title: string
}
