import { useState } from 'react'
import s from './AuditPane.module.css'

const ACTION_COLORS = {
  llm_call:              'var(--accent)',
  model_response:        'var(--accent)',
  user_msg:              'var(--blue)',
  tool_call:             'var(--amber)',
  tool_result:           'var(--green)',
  tool_blocked:          'var(--red)',
  prompt_inject_blocked: 'var(--red)',
  prompt_check:          'var(--purple)',
  sys_prompt:            'var(--purple)',
  error:                 'var(--red)',
  http_request:          'var(--text3)',
  user_login:            'var(--blue)',
  user_registered:       'var(--blue)',
}

const SEV_COLORS = {
  debug:    'var(--text3)',
  info:     'var(--text2)',
  warning:  'var(--amber)',
  error:    'var(--red)',
  critical: 'var(--red)',
}

function AuditEntry({ entry, seq }) {
  const [open, setOpen] = useState(false)
  const col = ACTION_COLORS[entry.action] || 'var(--text2)'
  const sevCol = SEV_COLORS[entry.severity] || 'var(--text2)'
  const meta = entry.meta || {}

  return (
    <div className={`${s.entry} ${open ? s.entryOpen : ''}`}>
      <div className={s.entryHead} onClick={() => setOpen(v => !v)}>
        <span className={s.seq}>#{String(seq).padStart(3,'0')}</span>
        <span className={s.action} style={{ color: col }}>{entry.label}</span>
        <span className={s.sev} style={{ color: sevCol }}>
          {entry.severity !== 'info' ? entry.severity.toUpperCase() : ''}
        </span>
        <span className={s.ts}>{entry.ts}</span>
      </div>
      {open && (
        <div className={s.entryBody}>
          {entry.detail && <div className={s.detail}>{entry.detail}</div>}
          {(meta.tokens_in || meta.tokens_out || meta.latency_ms || meta.model) && (
            <div className={s.metaRow}>
              {meta.tokens_in  && <span className={s.metaTag} style={{background:'rgba(0,217,172,.1)',color:'var(--accent)',borderColor:'rgba(0,217,172,.2)'}}>↑{meta.tokens_in}t</span>}
              {meta.tokens_out && <span className={s.metaTag} style={{background:'rgba(0,217,172,.1)',color:'var(--accent)',borderColor:'rgba(0,217,172,.2)'}}>↓{meta.tokens_out}t</span>}
              {meta.latency_ms && <span className={s.metaTag} style={{background:'rgba(74,158,255,.1)',color:'var(--blue)',borderColor:'rgba(74,158,255,.2)'}}>{meta.latency_ms}ms</span>}
              {meta.model      && <span className={s.metaTag} style={{background:'rgba(155,135,245,.1)',color:'var(--purple)',borderColor:'rgba(155,135,245,.2)'}}>{meta.model?.replace('claude-','').slice(0,12)}</span>}
              {meta.risk_score != null && <span className={s.metaTag} style={{background:'rgba(255,64,96,.1)',color:'var(--red)',borderColor:'rgba(255,64,96,.2)'}}>risk:{meta.risk_score}</span>}
            </div>
          )}
        </div>
      )}
    </div>
  )
}

export default function AuditPane({ log, stats, execStats, avgLatency, onClear }) {
  return (
    <div className={s.pane}>
      <div className={s.header}>
        <i className="ti ti-shield-check" style={{fontSize:12,color:'var(--accent)'}} />
        <span className={s.title}>Audit Log</span>
        <span className={s.count}>{log.length}</span>
        <button className={s.clearBtn} onClick={onClear} title="Clear display">
          <i className="ti ti-x" />
        </button>
      </div>

      <div className={s.list}>
        {log.length === 0 && (
          <div className={s.empty}>
            <i className="ti ti-shield" style={{fontSize:22,opacity:.2}} />
            <div style={{fontSize:9,marginTop:4}}>Audit entries appear here</div>
          </div>
        )}
        {[...log].map((entry, i) => (
          <AuditEntry key={entry.id} entry={entry} seq={log.length - i} />
        ))}
      </div>

      <div className={s.stats}>
        <div className={s.statBox}>
          <div className={s.statLabel}>API Calls</div>
          <div className={s.statVal} style={{color:'var(--accent)'}}>{execStats?.calls ?? 0}</div>
        </div>
        <div className={s.statBox}>
          <div className={s.statLabel}>In Tokens</div>
          <div className={s.statVal} style={{color:'var(--blue)'}}>{(execStats?.inTok ?? 0).toLocaleString()}</div>
        </div>
        <div className={s.statBox}>
          <div className={s.statLabel}>Out Tokens</div>
          <div className={s.statVal} style={{color:'var(--amber)'}}>{(execStats?.outTok ?? 0).toLocaleString()}</div>
        </div>
        <div className={s.statBox}>
          <div className={s.statLabel}>Avg Latency</div>
          <div className={s.statVal} style={{color:'var(--purple)'}}>{avgLatency}</div>
        </div>
        <div className={s.statBox}>
          <div className={s.statLabel}>Blocked</div>
          <div className={s.statVal} style={{color:'var(--red)'}}>{stats?.tool_blocked ?? 0}</div>
        </div>
        <div className={s.statBox}>
          <div className={s.statLabel}>Injections</div>
          <div className={s.statVal} style={{color:'var(--red)'}}>{stats?.injections_blocked ?? 0}</div>
        </div>
      </div>
    </div>
  )
}
