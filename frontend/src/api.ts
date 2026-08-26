import type { AppConfig, ChatMode, Health, MessageResult, SessionDetail, SessionSummary } from './types'

const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

export class ApiError extends Error {
  code: string
  retryable: boolean
  requestId?: string

  constructor(message: string, code = 'request_failed', retryable = false, requestId?: string) {
    super(message)
    this.name = 'ApiError'
    this.code = code
    this.retryable = retryable
    this.requestId = requestId
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${API_URL}${path}`, {
      ...init,
      headers: { 'Content-Type': 'application/json', ...init?.headers },
    })
  } catch {
    throw new ApiError('The API is unreachable. Check that the backend is running.', 'network_error', true)
  }
  if (!response.ok) {
    const payload = await response.json().catch(() => null)
    const error = payload?.error
    throw new ApiError(
      error?.message ?? `Request failed with status ${response.status}.`,
      error?.code,
      error?.retryable,
      error?.request_id,
    )
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

export const api = {
  config: () => request<AppConfig>('/api/config'),
  health: () => request<Health>('/api/health'),
  sessions: () => request<SessionSummary[]>('/api/sessions'),
  session: (id: string) => request<SessionDetail>(`/api/sessions/${id}`),
  createSession: () =>
    request<SessionSummary>('/api/sessions', { method: 'POST', body: JSON.stringify({}) }),
  deleteSession: (id: string) => request<void>(`/api/sessions/${id}`, { method: 'DELETE' }),
  send: (sessionId: string, content: string, mode: ChatMode) =>
    request<MessageResult>(`/api/sessions/${sessionId}/messages`, {
      method: 'POST',
      body: JSON.stringify({ content, mode }),
    }),
}
