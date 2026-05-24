import { useEffect, useRef } from 'react'
import s from './ChatArea.module.css'

const TYPE_CONFIG = {
  user:        { label:'USER',        border:'var(--blue)',   bg:'rgba(74,158,255,.06)' },
  assistant:   { label:'ASSISTANT',   border:'var(--accent)', bg:'rgba(0,217,172,.05)' },
  system:      { label:'SYSTEM',      border:'var(--purple)', bg:'rgba(155,135,245,.06)' },
  tool_use:    { label:'TOOL USE',    border:'var(--amber)',  bg:'rgba(255,170,0,.06)' },
  tool_result: { label:'TOOL RESULT', border:'var(--green)',  bg:'rgba(34,217,122,.05)' },
  error:       { label:'ERROR',       border:'var(--red)',    bg:'rgba(255,64,96,.06)' },
}

function Message({ msg }) {
  const cfg = TYPE_CONFIG[msg.type] || TYPE_CONFIG.assistant
  return (
    <div className={s.msg}>
      <div className={s.msgHeader}>
        <span className={s.roleTag} style={{ color: cfg.border, borderColor: cfg.border + '44', background: cfg.bg }}>
          {cfg.label}
        </span>
        {msg.tokens > 0 && <span className={s.tokBadge}>{msg.tokens}t</span>}
        <span className={s.ts}>{msg.ts}</span>
      </div>
      <div className={s.msgBody} style={{ borderLeftColor: cfg.border, background: cfg.bg }}>
        {msg.content}
      </div>
    </div>
  )
}

function ThinkingDots() {
  return (
    <div className={s.thinking}>
      <span className={s.thinkLabel}>claude</span>
      <span className={s.dots}><span/><span/><span/></span>
      <span className={s.thinkSub}>reasoning</span>
    </div>
  )
}

export default function ChatArea({ messages, busy, agent, agents }) {
  const bottomRef = useRef(null)
  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior:'smooth' }) }, [messages, busy])

  return (
    <div className={s.area}>
      {messages.length === 0 && !busy && (
        <div className={s.empty}>
          <div className={s.emptyIcon}>
            <i className="ti ti-terminal-2" style={{fontSize:32,color:'var(--accent)',opacity:.25}} />
          </div>
          <div className={s.emptyTitle}>ShadowTrace is ready</div>
          <div className={s.emptySub}>
            Running <strong style={{color:agents[agent]?.color}}>{agents[agent]?.name}</strong> agent
            · every action traced and logged →
          </div>
          <div className={s.chipRow}>
            <span className={s.chip} style={{color:'var(--amber)',borderColor:'rgba(255,170,0,.3)'}}>Sandboxed</span>
            <span className={s.chip} style={{color:'var(--green)',borderColor:'rgba(34,217,122,.3)'}}>Injection Guard</span>
            <span className={s.chip} style={{color:'var(--blue)',borderColor:'rgba(74,158,255,.3)'}}>Token Tracking</span>
            <span className={s.chip} style={{color:'var(--red)',borderColor:'rgba(255,64,96,.3)'}}>Raw Net: BLOCKED</span>
          </div>
        </div>
      )}
      {messages.map(msg => <Message key={msg.id} msg={msg} />)}
      {busy && <ThinkingDots />}
      <div ref={bottomRef} />
    </div>
  )
}
