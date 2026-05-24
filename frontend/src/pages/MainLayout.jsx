import { useState, useEffect, useRef, useCallback } from 'react'
import { useAuth } from '../hooks/useAuth'
import { sessions as sessApi, audit as auditApi, tools as toolsApi, streamExecution } from '../lib/api'
import Sidebar      from '../components/Sidebar'
import ChatArea     from '../components/ChatArea'
import AuditPane    from '../components/AuditPane'
import InputBar     from '../components/InputBar'
import Topbar       from '../components/Topbar'
import ToolsModal   from '../components/ToolsModal'
import s from './MainLayout.module.css'

const AGENTS = {
  analyst: {
    name: 'Analyst', badge: 'ANALYST',
    color: 'var(--accent)',
    sys: 'You are a research-focused AI analyst inside ShadowTrace. Synthesize information clearly, flag uncertainty, and be transparent about your reasoning. All actions are logged.'
  },
  coder: {
    name: 'Code Agent', badge: 'CODE AGENT',
    color: 'var(--purple)',
    sys: 'You are a code generation agent in ShadowTrace. Write clean, well-commented code. Acknowledge sandbox limitations. All actions are audited.'
  },
  critic: {
    name: 'Critic', badge: 'CRITIC',
    color: 'var(--red)',
    sys: 'You are a critical evaluation agent in ShadowTrace. Red-team ideas, stress-test assumptions, be direct about weaknesses. All actions are logged.'
  },
}

export default function MainLayout() {
  const { user, logout } = useAuth()

  // ── Session state ──────────────────────────────────────────────────────────
  const [sessions,    setSessions]    = useState([])
  const [activeSession, setActiveSession] = useState(null)
  const [agent,       setAgent]       = useState('analyst')
  const [sysPrompt,   setSysPrompt]   = useState(AGENTS.analyst.sys)

  // ── Chat state ─────────────────────────────────────────────────────────────
  const [messages,  setMessages]  = useState([])
  const [busy,      setBusy]      = useState(false)

  // ── Audit state ────────────────────────────────────────────────────────────
  const [auditLog,  setAuditLog]  = useState([])
  const [auditStats,setAuditStats] = useState({ total:0, errors:0, tool_blocked:0, injections_blocked:0 })

  // ── Exec config ───────────────────────────────────────────────────────────
  const [temperature, setTemperature] = useState(0.7)
  const [maxTokens,   setMaxTokens]   = useState(1024)
  const [model,       setModel]       = useState('claude-sonnet-4-20250514')

  // ── Tool modal ────────────────────────────────────────────────────────────
  const [showTools, setShowTools] = useState(false)

  // ── Stats ─────────────────────────────────────────────────────────────────
  const [stats, setStats] = useState({ calls:0, inTok:0, outTok:0, latencies:[] })

  const abortRef = useRef(null)

  // ── Load sessions on mount ─────────────────────────────────────────────────
  useEffect(() => {
    sessApi.list().then(list => {
      setSessions(list)
      if (list.length) loadSession(list[0])
    }).catch(() => {})
  }, [])

  // ── Load audit stats ───────────────────────────────────────────────────────
  useEffect(() => {
    if (!activeSession) return
    auditApi.stats(activeSession.id).then(setAuditStats).catch(() => {})
    auditApi.list({ session_id: activeSession.id, limit: 200 }).then(entries => {
      setAuditLog(entries.map(e => ({
        id: e.id,
        action: e.action,
        label: e.label,
        detail: e.detail,
        severity: e.severity,
        meta: e.metadata || {},
        ts: new Date(e.created_at * 1000).toLocaleTimeString('en-US', { hour12:false })
      })))
    }).catch(() => {})
  }, [activeSession])

  async function loadSession(sess) {
    setActiveSession(sess)
    setAgent(sess.agent || 'analyst')
    setSysPrompt(AGENTS[sess.agent || 'analyst']?.sys || '')
    // Load messages from session
    try {
      const full = await sessApi.get(sess.id)
      const msgs = (full.messages || []).map(m => ({
        id: m.id,
        role: m.role,
        content: m.content,
        type: m.block_type === 'text' ? m.role : m.block_type,
        ts: new Date(m.created_at * 1000).toLocaleTimeString('en-US', { hour12:false }),
        tokens: m.tokens,
      }))
      setMessages(msgs)
    } catch { setMessages([]) }
  }

  async function createSession(agentKey = agent) {
    try {
      const sess = await sessApi.create({ agent: agentKey })
      setSessions(prev => [sess, ...prev])
      setActiveSession(sess)
      setAgent(agentKey)
      setSysPrompt(AGENTS[agentKey]?.sys || '')
      setMessages([])
      setAuditLog([])
      pushAuditLocal({ action:'sys_prompt', label:'New session created', detail:`Agent: ${agentKey}\nThread: ${sess.thread_id}`, severity:'info', meta:{} })
      return sess
    } catch(e) { console.error(e) }
  }

  function switchAgent(key) {
    setAgent(key)
    setSysPrompt(AGENTS[key]?.sys || '')
    pushAuditLocal({ action:'sys_prompt', label:`Agent switched → ${key}`, detail:`System prompt updated for agent: ${key}`, severity:'info', meta:{} })
  }

  function pushAuditLocal(entry) {
    setAuditLog(prev => [{
      id: Math.random().toString(36).slice(2),
      ts: new Date().toLocaleTimeString('en-US', { hour12:false }),
      ...entry
    }, ...prev])
  }

  function pushMessage(msg) {
    setMessages(prev => [...prev, {
      id: Math.random().toString(36).slice(2),
      ts: new Date().toLocaleTimeString('en-US', { hour12:false }),
      ...msg
    }])
  }

  // ── Main execution ─────────────────────────────────────────────────────────
  const runExecution = useCallback(async (prompt) => {
    if (busy || !prompt.trim()) return
    setBusy(true)

    let sess = activeSession
    if (!sess) sess = await createSession(agent)
    if (!sess) { setBusy(false); return }

    pushMessage({ role:'user', content: prompt, type:'user' })
    pushAuditLocal({ action:'user_msg', label:'User input', detail: prompt.slice(0,200), severity:'info', meta:{} })

    const ctrl = new AbortController()
    abortRef.current = ctrl

    try {
      const gen = streamExecution({
        session_id:    sess.id,
        prompt,
        system_prompt: sysPrompt,
        model,
        temperature,
        max_tokens:    maxTokens,
        agent,
      }, ctrl.signal)

      for await (const event of gen) {
        if (event.type === 'audit') {
          pushAuditLocal({
            action:   event.action,
            label:    event.label,
            detail:   event.detail,
            severity: event.severity,
            meta:     event.meta || {},
          })
          if (event.meta?.tokens_in || event.meta?.tokens_out) {
            setStats(prev => {
              const lats = event.meta.latency_ms
                ? [...prev.latencies, event.meta.latency_ms] : prev.latencies
              return {
                calls:     prev.calls + (event.action === 'model_response' ? 1 : 0),
                inTok:     prev.inTok  + (event.meta.tokens_in  || 0),
                outTok:    prev.outTok + (event.meta.tokens_out || 0),
                latencies: lats,
              }
            })
          }
        }
        if (event.type === 'message') {
          pushMessage({ role:'assistant', content: event.content, type:'assistant', tokens: event.tokens })
        }
        if (event.type === 'tool') {
          pushMessage({
            role: 'assistant',
            content: `[TOOL USE: ${event.tool_name}]\n${JSON.stringify(event.input, null, 2)}`,
            type: 'tool_use',
            blocked: event.blocked,
          })
        }
        if (event.type === 'tool_result') {
          pushMessage({
            role: 'assistant',
            content: `[TOOL RESULT: ${event.tool_name}]\n${typeof event.result === 'string' ? event.result : JSON.stringify(event.result, null, 2)}`,
            type: 'tool_result',
          })
        }
        if (event.type === 'error') {
          pushMessage({ role:'system', content:`Error: ${event.message}`, type:'error' })
          pushAuditLocal({ action:'error', label:'Execution error', detail: event.message, severity:'error', meta:{} })
        }
      }
    } catch (e) {
      if (e.name !== 'AbortError') {
        pushMessage({ role:'system', content:`Connection error: ${e.message}`, type:'error' })
        pushAuditLocal({ action:'error', label:'Stream error', detail: e.message, severity:'error', meta:{} })
      }
    } finally {
      setBusy(false)
      abortRef.current = null
      // Refresh session list
      sessApi.list().then(setSessions).catch(() => {})
    }
  }, [busy, activeSession, agent, sysPrompt, model, temperature, maxTokens])

  function stopExecution() {
    abortRef.current?.abort()
    setBusy(false)
  }

  function clearChat() {
    setMessages([])
    pushAuditLocal({ action:'sys_prompt', label:'Chat cleared', detail:'Message display cleared. Session history preserved in DB.', severity:'info', meta:{} })
  }

  async function deleteSession(id) {
    await sessApi.delete(id).catch(() => {})
    setSessions(prev => prev.filter(s => s.id !== id))
    if (activeSession?.id === id) {
      setActiveSession(null); setMessages([]); setAuditLog([])
    }
  }

  const avgLatency = stats.latencies.length
    ? Math.round(stats.latencies.reduce((a,b)=>a+b,0)/stats.latencies.length) + 'ms'
    : '—'

  return (
    <div className={s.shell}>
      <Topbar
        user={user}
        onLogout={logout}
        onShowTools={() => setShowTools(true)}
        stats={stats}
        avgLatency={avgLatency}
      />
      <div className={s.body}>
        <Sidebar
          sessions={sessions}
          activeSession={activeSession}
          agent={agent}
          onSelectSession={loadSession}
          onNewSession={createSession}
          onDeleteSession={deleteSession}
          onSwitchAgent={switchAgent}
        />
        <div className={s.main}>
          <ChatArea messages={messages} busy={busy} agent={agent} agents={AGENTS} />
          <InputBar
            busy={busy}
            sysPrompt={sysPrompt}
            onSysPromptChange={setSysPrompt}
            temperature={temperature}
            onTemperatureChange={setTemperature}
            maxTokens={maxTokens}
            onMaxTokensChange={setMaxTokens}
            model={model}
            onModelChange={setModel}
            agent={agent}
            agents={AGENTS}
            onSubmit={runExecution}
            onStop={stopExecution}
            onClear={clearChat}
            hasSession={!!activeSession}
          />
        </div>
        <AuditPane
          log={auditLog}
          stats={auditStats}
          execStats={stats}
          avgLatency={avgLatency}
          onClear={() => setAuditLog([])}
        />
      </div>
      {showTools && <ToolsModal onClose={() => setShowTools(false)} />}
    </div>
  )
}
