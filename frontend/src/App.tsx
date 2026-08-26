import { FormEvent, MouseEvent, useEffect, useMemo, useRef, useState } from 'react'
import {
  BookOpen,
  ChevronRight,
  CircleAlert,
  FileText,
  Menu,
  MessageSquareText,
  PanelRight,
  Plus,
  Send,
  Sparkles,
  Trash2,
  X,
} from 'lucide-react'
import { api, ApiError } from './api'
import { ArtifactViewer } from './components/ArtifactViewer'
import { SourceDrawer } from './components/SourceDrawer'
import { renderMarkdown } from './security'
import type {
  AppConfig,
  Artifact,
  ChatMode,
  Citation,
  Health,
  Message,
  SessionDetail,
  SessionSummary,
} from './types'

const prompts = [
  'How should a B2B product team find its first repeatable growth loop?',
  'What do the guests disagree about when measuring product-market fit?',
  'Turn the best onboarding advice into a Ship 30 essay for early-stage PMs.',
]

const modeLabels: Record<ChatMode, string> = {
  auto: 'Auto route',
  answer: 'Grounded answer',
  ship30: 'Ship 30 essay',
  markdown: 'Markdown artifact',
  html: 'HTML artifact',
}

function timeAgo(value: string) {
  const hasTimezone = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(value)
  const timestamp = new Date(hasTimezone ? value : `${value}Z`).getTime()
  const minutes = Math.max(0, Math.floor((Date.now() - timestamp) / 60000))
  if (minutes < 1) return 'now'
  if (minutes < 60) return `${minutes}m`
  const hours = Math.floor(minutes / 60)
  if (hours < 24) return `${hours}h`
  return `${Math.floor(hours / 24)}d`
}

export function App() {
  const [config, setConfig] = useState<AppConfig | null>(null)
  const [health, setHealth] = useState<Health | null>(null)
  const [sessions, setSessions] = useState<SessionSummary[]>([])
  const [activeId, setActiveId] = useState<string | null>(null)
  const [session, setSession] = useState<SessionDetail | null>(null)
  const [artifact, setArtifact] = useState<Artifact | null>(null)
  const [citation, setCitation] = useState<Citation | null>(null)
  const [draft, setDraft] = useState('')
  const [mode, setMode] = useState<ChatMode>('auto')
  const [sending, setSending] = useState(false)
  const [booting, setBooting] = useState(true)
  const [error, setError] = useState<ApiError | null>(null)
  const [railOpen, setRailOpen] = useState(false)
  const [mobileView, setMobileView] = useState<'chat' | 'artifact'>('chat')
  const messageEnd = useRef<HTMLDivElement>(null)

  useEffect(() => {
    void bootstrap()
  }, [])

  useEffect(() => {
    if (!activeId) {
      setSession(null)
      setArtifact(null)
      return
    }
    void loadSession(activeId)
  }, [activeId])

  useEffect(() => {
    messageEnd.current?.scrollIntoView({ behavior: 'smooth' })
  }, [session?.messages.length, sending])

  async function bootstrap() {
    try {
      const [nextConfig, nextHealth, nextSessions] = await Promise.all([
        api.config(),
        api.health(),
        api.sessions(),
      ])
      setConfig(nextConfig)
      setHealth(nextHealth)
      setSessions(nextSessions)
      setActiveId(nextSessions[0]?.id ?? null)
    } catch (caught) {
      setError(caught as ApiError)
    } finally {
      setBooting(false)
    }
  }

  async function loadSession(id: string) {
    try {
      const detail = await api.session(id)
      setSession(detail)
      setArtifact(detail.artifacts.at(-1) ?? null)
      setError(null)
    } catch (caught) {
      setError(caught as ApiError)
    }
  }

  async function newSession() {
    try {
      const created = await api.createSession()
      setSessions((current) => [created, ...current])
      setActiveId(created.id)
      setRailOpen(false)
      setMobileView('chat')
      setError(null)
      return created.id
    } catch (caught) {
      setError(caught as ApiError)
      return null
    }
  }

  async function removeSession(event: MouseEvent, id: string) {
    event.stopPropagation()
    try {
      await api.deleteSession(id)
      const remaining = sessions.filter((item) => item.id !== id)
      setSessions(remaining)
      if (activeId === id) setActiveId(remaining[0]?.id ?? null)
    } catch (caught) {
      setError(caught as ApiError)
    }
  }

  async function submit(event?: FormEvent, suggested?: string) {
    event?.preventDefault()
    const content = (suggested ?? draft).trim()
    if (!content || sending) return
    let sessionId = activeId
    if (!sessionId) sessionId = await newSession()
    if (!sessionId) return

    const optimistic: Message = {
      id: `pending-${Date.now()}`,
      role: 'user',
      content,
      mode,
      citations: [],
      grounded: null,
      latency_ms: null,
      error_code: null,
      created_at: new Date().toISOString(),
      artifact: null,
    }
    setSession((current) =>
      current ? { ...current, messages: [...current.messages, optimistic] } : current,
    )
    setDraft('')
    setSending(true)
    setError(null)
    try {
      const result = await api.send(sessionId, content, mode)
      const detail = await api.session(sessionId)
      const nextSessions = await api.sessions()
      setSession(detail)
      setSessions(nextSessions)
      if (result.artifact) {
        setArtifact(result.artifact)
        setMobileView('artifact')
      }
    } catch (caught) {
      setDraft(content)
      setError(caught as ApiError)
      await loadSession(sessionId)
    } finally {
      setSending(false)
    }
  }

  function handleCitationClick(event: MouseEvent<HTMLDivElement>, citations: Citation[]) {
    const target = (event.target as HTMLElement).closest<HTMLElement>('[data-citation]')
    const id = target?.dataset.citation
    if (id) setCitation(citations.find((item) => item.id === id) ?? null)
  }

  const activeArtifact = useMemo(
    () => artifact ?? session?.artifacts.at(-1) ?? null,
    [artifact, session],
  )

  return (
    <div className="app-shell">
      <aside className={`session-rail ${railOpen ? 'open' : ''}`}>
        <div className="brand-row">
          <div className="brand-mark">L</div>
          <div><strong>Lenny</strong><span>Growth Assistant</span></div>
          <button className="icon-button rail-close" onClick={() => setRailOpen(false)} title="Close sessions"><X size={18} /></button>
        </div>
        <button className="new-chat" onClick={newSession}><Plus size={17} /> New research</button>
        <div className="rail-section-label">Recent sessions</div>
        <nav className="session-list" aria-label="Chat sessions">
          {sessions.map((item) => (
            <button
              key={item.id}
              className={`session-item ${activeId === item.id ? 'active' : ''}`}
              onClick={() => { setActiveId(item.id); setRailOpen(false) }}
            >
              <MessageSquareText size={16} />
              <span><strong>{item.title}</strong><small>{timeAgo(item.updated_at)}</small></span>
              <span className="delete-session" role="button" tabIndex={0} title="Delete session" onClick={(event) => removeSession(event, item.id)}><Trash2 size={14} /></span>
            </button>
          ))}
          {!sessions.length && !booting && <p className="rail-empty">No research sessions yet.</p>}
        </nav>
        <div className="rail-status">
          <span className={`status-dot ${health?.status ?? 'unknown'}`} />
          <div><strong>{health?.status === 'ready' ? 'Knowledge ready' : 'Setup needs attention'}</strong><small>{health?.components.corpus?.detail ?? 0} indexed passages</small></div>
        </div>
      </aside>

      {railOpen && <button className="rail-scrim" onClick={() => setRailOpen(false)} aria-label="Close sessions" />}

      <div className="mobile-tabs" role="tablist" aria-label="Workspace view">
        <button className={mobileView === 'chat' ? 'active' : ''} onClick={() => setMobileView('chat')}><MessageSquareText size={16} /> Chat</button>
        <button className={mobileView === 'artifact' ? 'active' : ''} onClick={() => setMobileView('artifact')}><PanelRight size={16} /> Artifact{activeArtifact ? <span className="tab-dot" /> : null}</button>
      </div>

      <main className={`chat-workspace ${mobileView === 'chat' ? 'mobile-active' : ''}`}>
        <header className="workspace-header">
          <button className="icon-button mobile-menu" onClick={() => setRailOpen(true)} title="Open sessions"><Menu size={19} /></button>
          <div className="session-heading">
            <span className="eyebrow">Research session</span>
            <h1>{session?.title ?? 'Ask the archive'}</h1>
          </div>
          <div className="model-status" title="Configured model provider">
            <span className={`provider-light ${health?.components.model?.status ?? 'unknown'}`} />
            <div><strong>{config?.provider ?? '...'}</strong><span>{config?.model ?? 'loading'}</span></div>
          </div>
        </header>

        <section className="conversation" aria-live="polite">
          {booting ? (
            <div className="loading-state"><span className="loading-rule" /><p>Opening the archive...</p></div>
          ) : !session?.messages.length ? (
            <div className="welcome-state">
              <p className="eyebrow">Grounded in the podcast archive</p>
              <h2>What are you trying to decide?</h2>
              <p>Ask a precise product or growth question. You’ll get an answer you can trace, challenge, and turn into a working document.</p>
              <div className="prompt-list">
                {prompts.map((prompt) => (
                  <button key={prompt} onClick={() => void submit(undefined, prompt)}>
                    <span>{prompt}</span><ChevronRight size={17} />
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="message-list">
              {session.messages.map((message) => (
                <article key={message.id} className={`message ${message.role}`}>
                  <div className="message-label">
                    <span>{message.role === 'user' ? 'You' : 'Lenny assistant'}</span>
                    {message.role === 'assistant' && message.grounded !== null && (
                      <small className={message.grounded ? 'grounded' : 'limited'}>
                        {message.grounded ? 'Grounded' : 'Limited evidence'}
                      </small>
                    )}
                  </div>
                  {message.role === 'assistant' ? (
                    <div
                      className="message-content markdown"
                      onClick={(event) => handleCitationClick(event, message.citations)}
                      dangerouslySetInnerHTML={{ __html: renderMarkdown(message.content, true) }}
                    />
                  ) : (
                    <p className="message-content">{message.content}</p>
                  )}
                  {!!message.citations.length && (
                    <div className="source-chips">
                      {message.citations.map((item) => (
                        <button key={item.id} onClick={() => setCitation(item)}>
                          <BookOpen size={14} /><strong>{item.id}</strong><span>{item.guest}</span>
                        </button>
                      ))}
                    </div>
                  )}
                  {message.artifact && (
                    <button className="open-artifact" onClick={() => { setArtifact(message.artifact); setMobileView('artifact') }}>
                      <FileText size={16} /><span>{message.artifact.title}</span><ChevronRight size={16} />
                    </button>
                  )}
                </article>
              ))}
              {sending && (
                <div className="thinking-row"><Sparkles size={16} /><span>Retrieving evidence and shaping the response</span><i /><i /><i /></div>
              )}
              <div ref={messageEnd} />
            </div>
          )}
        </section>

        <div className="composer-region">
          {error && (
            <div className="error-banner" role="alert">
              <CircleAlert size={17} /><span><strong>{error.code.replaceAll('_', ' ')}</strong>{error.message}</span>
              <button onClick={() => setError(null)} title="Dismiss error"><X size={15} /></button>
            </div>
          )}
          <form className="composer" onSubmit={(event) => void submit(event)}>
            <textarea
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === 'Enter' && !event.shiftKey) {
                  event.preventDefault()
                  void submit()
                }
              }}
              placeholder="Ask about product, growth, or a decision you're making..."
              aria-label="Message"
              rows={3}
            />
            <div className="composer-actions">
              <label className="mode-select">
                <Sparkles size={15} />
                <select value={mode} onChange={(event) => setMode(event.target.value as ChatMode)} aria-label="Response mode">
                  {(Object.keys(modeLabels) as ChatMode[]).map((item) => <option key={item} value={item}>{modeLabels[item]}</option>)}
                </select>
              </label>
              <button className="send-button" disabled={!draft.trim() || sending} title="Send message"><Send size={17} /><span>Send</span></button>
            </div>
          </form>
        </div>
      </main>

      <div className={`artifact-workspace ${mobileView === 'artifact' ? 'mobile-active' : ''}`}>
        <ArtifactViewer artifact={activeArtifact} />
      </div>
      <SourceDrawer citation={citation} onClose={() => setCitation(null)} />
    </div>
  )
}
