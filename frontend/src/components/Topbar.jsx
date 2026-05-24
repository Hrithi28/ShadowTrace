import { useState, useEffect } from 'react'
import s from './Topbar.module.css'

export default function Topbar({ user, onLogout, onShowTools, stats, avgLatency }) {
  const [clock, setClock] = useState('')
  useEffect(() => {
    const tick = () => setClock(new Date().toLocaleTimeString('en-US', { hour12:false }))
    tick()
    const t = setInterval(tick, 1000)
    return () => clearInterval(t)
  }, [])

  return (
    <div className={s.bar}>
      <div className={s.left}>
        <span className={s.dot} />
        <span className={s.logo}><span className={s.logoAccent}>Shadow</span>Trace</span>
        <span className={s.slash}>/</span>
        <span className={s.sub}>Sandboxed AI Execution Environment</span>
      </div>
      <div className={s.center}>
        <div className={s.stat}><span className={s.sl}>CALLS</span><span className={s.sv}>{stats?.calls ?? 0}</span></div>
        <div className={s.stat}><span className={s.sl}>IN TOK</span><span className={s.sv} style={{color:'var(--blue)'}}>{(stats?.inTok ?? 0).toLocaleString()}</span></div>
        <div className={s.stat}><span className={s.sl}>OUT TOK</span><span className={s.sv} style={{color:'var(--amber)'}}>{(stats?.outTok ?? 0).toLocaleString()}</span></div>
        <div className={s.stat}><span className={s.sl}>AVG LAT</span><span className={s.sv} style={{color:'var(--purple)'}}>{avgLatency}</span></div>
      </div>
      <div className={s.right}>
        <span className={s.badge} style={{color:'var(--amber)',borderColor:'rgba(255,170,0,.3)'}}>SANDBOX</span>
        <span className={s.badge} style={{color:'var(--accent)',borderColor:'rgba(0,217,172,.3)'}}>LIVE API</span>
        <span className={s.badge} style={{color:'var(--purple)',borderColor:'rgba(155,135,245,.3)'}}>AUDIT ON</span>
        <span className={s.clock}>{clock}</span>
        <button className={s.iconBtn} onClick={onShowTools} title="Tool policies">
          <i className="ti ti-shield-cog" />
        </button>
        <div className={s.userChip}>
          <i className="ti ti-user-circle" style={{fontSize:14}} />
          <span>{user?.username}</span>
        </div>
        <button className={s.iconBtn} onClick={onLogout} title="Logout">
          <i className="ti ti-logout" />
        </button>
      </div>
    </div>
  )
}
