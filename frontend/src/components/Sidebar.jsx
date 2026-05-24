import s from './Sidebar.module.css'

const AGENT_META = {
  analyst: { label:'Analyst',    role:'research / synthesis', color:'var(--accent)' },
  coder:   { label:'Code Agent', role:'code gen / debug',     color:'var(--purple)' },
  critic:  { label:'Critic',     role:'eval / red-team',      color:'var(--red)' },
}

export default function Sidebar({ sessions, activeSession, agent, onSelectSession, onNewSession, onDeleteSession, onSwitchAgent }) {
  return (
    <div className={s.sidebar}>
      {/* Agents */}
      <div className={s.section}>
        <div className={s.sectionLabel}>Agents</div>
        {Object.entries(AGENT_META).map(([key, meta]) => (
          <div
            key={key}
            className={`${s.agentCard} ${agent===key ? s.agentCardActive : ''}`}
            onClick={() => onSwitchAgent(key)}
            style={agent===key ? { borderColor: meta.color } : {}}
          >
            <div className={s.agentDotWrap}>
              <span className={s.agentDot} style={{ background: agent===key ? meta.color : 'var(--text3)' }} />
            </div>
            <div>
              <div className={s.agentName}>{meta.label}</div>
              <div className={s.agentRole}>{meta.role}</div>
            </div>
          </div>
        ))}
      </div>

      {/* Sessions */}
      <div className={s.section} style={{flex:1, overflow:'hidden', display:'flex', flexDirection:'column'}}>
        <div className={s.sectionHeader}>
          <div className={s.sectionLabel}>Sessions</div>
          <button className={s.newBtn} onClick={() => onNewSession(agent)} title="New session">
            <i className="ti ti-plus" />
          </button>
        </div>
        <div className={s.sessionList}>
          {sessions.length === 0 && (
            <div className={s.empty}>No sessions yet</div>
          )}
          {sessions.map(sess => (
            <div
              key={sess.id}
              className={`${s.sessCard} ${activeSession?.id===sess.id ? s.sessCardActive : ''}`}
              onClick={() => onSelectSession(sess)}
            >
              <div className={s.sessThread}>{sess.thread_id?.replace('thread://', '') || sess.id.slice(0,8)}</div>
              <div className={s.sessMeta}>
                <span className={s.sessAgent}>{sess.agent}</span>
                <span className={s.sessTok}>{sess.total_tokens?.toLocaleString() ?? 0}t</span>
                <span className={s.sessMsg}>{sess.message_count}msg</span>
              </div>
              <button
                className={s.delBtn}
                onClick={e => { e.stopPropagation(); onDeleteSession(sess.id) }}
                title="Delete session"
              >
                <i className="ti ti-x" />
              </button>
            </div>
          ))}
        </div>
      </div>

      {/* Tool legend */}
      <div className={s.toolLegend}>
        <div className={s.sectionLabel}>Sandbox Tools</div>
        {[
          { name:'web_search',   color:'var(--blue)',   ok:true },
          { name:'run_code',     color:'var(--purple)', ok:true },
          { name:'memory_store', color:'var(--accent)', ok:true },
          { name:'file_io',      color:'var(--amber)',  ok:true },
          { name:'network_raw',  color:'var(--red)',    ok:false },
        ].map(t => (
          <div key={t.name} className={s.toolRow}>
            <span className={s.toolDot} style={{ background: t.color }} />
            <span className={s.toolName}>{t.name}</span>
            <span className={s.toolStatus} style={{ color: t.ok ? 'var(--green)' : 'var(--red)' }}>
              {t.ok ? 'ALLOW' : 'BLOCK'}
            </span>
          </div>
        ))}
      </div>
    </div>
  )
}
