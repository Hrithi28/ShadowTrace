import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth'
import styles from './AuthPage.module.css'

export default function AuthPage() {
  const [mode, setMode]     = useState('login')
  const [form, setForm]     = useState({ username:'', email:'', password:'' })
  const [error, setError]   = useState('')
  const [busy, setBusy]     = useState(false)
  const { login, register } = useAuth()
  const nav = useNavigate()

  const set = k => e => setForm(f => ({ ...f, [k]: e.target.value }))

  async function submit(e) {
    e.preventDefault()
    setError(''); setBusy(true)
    try {
      if (mode === 'login') await login(form.username, form.password)
      else                  await register(form.username, form.email, form.password)
      nav('/', { replace: true })
    } catch(err) {
      setError(err.message)
    } finally { setBusy(false) }
  }

  return (
    <div className={styles.page}>
      <div className={styles.grid} />
      <div className={styles.card}>
        <div className={styles.logo}>
          <span className={styles.logoAccent}>Shadow</span>Trace
        </div>
        <div className={styles.subtitle}>Sandboxed AI Execution Environment</div>

        <div className={styles.tabs}>
          <button className={mode==='login'?styles.tabActive:styles.tab}
                  onClick={()=>setMode('login')}>Login</button>
          <button className={mode==='register'?styles.tabActive:styles.tab}
                  onClick={()=>setMode('register')}>Register</button>
        </div>

        <form onSubmit={submit} className={styles.form}>
          <div className={styles.field}>
            <label className={styles.label}>Username</label>
            <input className={styles.input} value={form.username}
                   onChange={set('username')} placeholder="agent_42" required />
          </div>
          {mode==='register' && (
            <div className={styles.field}>
              <label className={styles.label}>Email</label>
              <input className={styles.input} type="email" value={form.email}
                     onChange={set('email')} placeholder="you@domain.com" required />
            </div>
          )}
          <div className={styles.field}>
            <label className={styles.label}>Password</label>
            <input className={styles.input} type="password" value={form.password}
                   onChange={set('password')} placeholder="••••••••" required />
          </div>
          {error && <div className={styles.error}>{error}</div>}
          <button className={styles.btn} disabled={busy}>
            {busy ? 'Working...' : mode==='login' ? '▶ Access Sandbox' : '▶ Create Account'}
          </button>
        </form>

        <div className={styles.badges}>
          <span className={styles.badge}>Audit Logged</span>
          <span className={styles.badge}>Sandboxed</span>
          <span className={styles.badge}>Prompt Guard</span>
        </div>
      </div>
    </div>
  )
}
