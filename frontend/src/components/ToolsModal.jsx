import { useState, useEffect } from 'react'
import { tools as toolsApi } from '../lib/api'
import s from './ToolsModal.module.css'

const TOOL_META = {
  web_search:   { icon:'ti-search',      color:'var(--blue)',   desc:'Live web search via Anthropic API' },
  run_code:     { icon:'ti-terminal-2',  color:'var(--purple)', desc:'Sandboxed code execution (Docker/restricted)' },
  memory_store: { icon:'ti-database',    color:'var(--accent)', desc:'Session-scoped key-value memory' },
  file_io:      { icon:'ti-file-code',   color:'var(--amber)',  desc:'Sandboxed file read / write (temp workspace)' },
  network_raw:  { icon:'ti-world-off',   color:'var(--red)',    desc:'Raw network access — permanently blocked' },
}

export default function ToolsModal({ onClose }) {
  const [policies, setPolicies] = useState([])
  const [stats,    setStats]    = useState({})
  const [saving,   setSaving]   = useState(null)
  const [error,    setError]    = useState('')

  useEffect(() => {
    toolsApi.policies().then(setPolicies).catch(e => setError(e.message))
    toolsApi.stats().then(setStats).catch(() => {})
  }, [])

  async function toggle(tool_name, current) {
    if (tool_name === 'network_raw') return
    setSaving(tool_name)
    try {
      await toolsApi.update({ tool_name, allowed: !current, max_calls: 100, require_approval: false })
      setPolicies(prev => prev.map(p => p.tool_name === tool_name ? { ...p, allowed: !current } : p))
    } catch(e) { setError(e.message) }
    setSaving(null)
  }

  return (
    <div className={s.overlay} onClick={e => e.target === e.currentTarget && onClose()}>
      <div className={s.modal}>
        <div className={s.header}>
          <i className="ti ti-shield-cog" style={{fontSize:16,color:'var(--accent)'}} />
          <span className={s.title}>Sandbox Tool Policies</span>
          <button className={s.closeBtn} onClick={onClose}><i className="ti ti-x" /></button>
        </div>

        {error && <div className={s.error}>{error}</div>}

        <div className={s.toolList}>
          {policies.map(p => {
            const meta = TOOL_META[p.tool_name] || {}
            const stat = stats[p.tool_name] || { calls: 0, blocked: 0 }
            const locked = p.tool_name === 'network_raw'
            return (
              <div key={p.tool_name} className={s.toolRow}>
                <div className={s.toolIcon} style={{ background: meta.color + '18', color: meta.color }}>
                  <i className={`ti ${meta.icon}`} />
                </div>
                <div className={s.toolInfo}>
                  <div className={s.toolName}>{p.tool_name}</div>
                  <div className={s.toolDesc}>{meta.desc}</div>
                  <div className={s.toolStatRow}>
                    <span className={s.toolStat}>{stat.calls} calls</span>
                    {stat.blocked > 0 && <span className={s.toolStat} style={{color:'var(--red)'}}>{stat.blocked} blocked</span>}
                  </div>
                </div>
                <div className={s.toggleWrap}>
                  {locked ? (
                    <div className={s.lockedBadge}>LOCKED</div>
                  ) : (
                    <button
                      className={`${s.toggle} ${p.allowed ? s.toggleOn : s.toggleOff}`}
                      onClick={() => toggle(p.tool_name, p.allowed)}
                      disabled={saving === p.tool_name}
                    >
                      <span className={s.toggleThumb} />
                    </button>
                  )}
                  <div className={s.toggleLabel} style={{ color: locked ? 'var(--red)' : p.allowed ? 'var(--green)' : 'var(--text3)' }}>
                    {locked ? 'BLOCKED' : p.allowed ? 'ALLOW' : 'DENY'}
                  </div>
                </div>
              </div>
            )
          })}
        </div>

        <div className={s.footer}>
          <span className={s.footNote}>Changes take effect on next execution. network_raw is always blocked.</span>
          <button className={s.doneBtn} onClick={onClose}>Done</button>
        </div>
      </div>
    </div>
  )
}
