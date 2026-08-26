export type ChatMode = 'auto' | 'answer' | 'ship30' | 'markdown' | 'html'

export interface Citation {
  id: string
  source_id: string
  guest: string
  title: string
  publish_date: string | null
  url: string | null
  repository_path: string
  excerpt: string
  ordinal: number
  score: number
}

export interface Artifact {
  id: string
  kind: 'markdown' | 'html'
  title: string
  content: string
  created_at: string
}

export interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
  mode: string
  citations: Citation[]
  grounded: boolean | null
  latency_ms: number | null
  error_code: string | null
  created_at: string
  artifact: Artifact | null
}

export interface SessionSummary {
  id: string
  title: string
  provider: string
  model: string
  created_at: string
  updated_at: string
}

export interface SessionDetail extends SessionSummary {
  user_metadata: Record<string, unknown>
  messages: Message[]
  artifacts: Artifact[]
}

export interface AppConfig {
  provider: string
  model: string
  local: boolean
  corpus_limit: number | null
  available_modes: string[]
}

export interface Health {
  status: 'ready' | 'degraded'
  components: Record<string, { status: string; detail: string | number | null }>
}

export interface MessageResult {
  user_message: Message
  assistant_message: Message
  artifact: Artifact | null
}

export interface ApiErrorShape {
  error: {
    code: string
    message: string
    retryable: boolean
    request_id?: string
    details?: Record<string, unknown>
  }
}
