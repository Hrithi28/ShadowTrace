import { useState, useRef } from 'react'
import s from './InputBar.module.css'

export default function InputBar({
  busy, sysPrompt, onSysPromptChange,
  temperature, onTemperatureChange,
  maxTokens, onMaxTokensChange,
  model, onModelChange,
  agent, agents, onSubmit, onStop, onClear, hasSession
}) {
  const [prompt, setPrompt]   = useState('')
  const [showSys, setShowSys] = useState(false)
  const taRef = useRef(null)

  function handleKey(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      fire()
    }
  }

  function fire() {
    if (!prompt.trim() || busy) return
    onSubmit(prompt.trim())
    setPrompt('')
    taRef.current?.focus()
  }

  return (
    <div className={s.bar}>
      {/* Config row */}
      <div className={s.configRow}>
        <button className={s.sysToggle} onClick={() => setShowSys(v => !v)}>
          <i className="ti ti-settings" style={{fontSize:11}} />
          <span>System prompt</span>
          <i className={`ti ti-chevron-${showSys?'up':'down'}`} style={{fontSize:10}} />
        </button>
        <div className={s.configRight}>
          <label className={s.configItem}>
            <span className={s.configLabel}>TEMP</span>
            <input
              type="range" min={0} max={10} value={Math.round(temperature*10)}
              onChange={e => onTemperatureChange(+e.target.value/10)}
              className={s.slider}
            />
            <span className={s.configVal} style={{color:'var(--accent)'}}>{temperature.toFixed(1)}</span>
          </label>
          <label className={s.configItem}>
            <span className={s.configLabel}>MAX TOK</span>
            <select className={s.sel} value={maxTokens} onChange={e => onMaxTokensChange(+e.target.value)}>
              {[512,1024,2048,4096].map(v => <option key={v} value={v}>{v}</option>)}
            </select>
          </label>
          <label className={s.configItem}>
            <span className={s.configLabel}>MODEL</span>
            <select className={s.sel} value={model} onChange={e => onModelChange(e.target.value)}>
              <option value="claude-sonnet-4-20250514">claude-sonnet-4</option>
            </select>
          </label>
          <div className={s.agentBadge} style={{ color: agents[agent]?.color, borderColor: agents[agent]?.color + '44' }}>
            {agents[agent]?.badge}
          </div>
        </div>
      </div>

      {/* System prompt */}
      {showSys && (
        <textarea
          className={s.sysTA}
          value={sysPrompt}
          onChange={e => onSysPromptChange(e.target.value)}
          rows={3}
          placeholder="System prompt (injected before every call)..."
        />
      )}

      {/* Input row */}
      <div className={s.inputRow}>
        <textarea
          ref={taRef}
          className={s.input}
          value={prompt}
          onChange={e => setPrompt(e.target.value)}
          onKeyDown={handleKey}
          placeholder={hasSession ? `Message ${agents[agent]?.name || 'agent'}... (Enter to send, Shift+Enter for newline)` : 'Enter a prompt — a session will be created automatically...'}
          rows={2}
          disabled={busy && false}
        />
        <div className={s.btnStack}>
          {busy ? (
            <button className={s.stopBtn} onClick={onStop}>
              <i className="ti ti-square-filled" style={{fontSize:12}} /> STOP
            </button>
          ) : (
            <button className={s.sendBtn} onClick={fire} disabled={!prompt.trim()}>
              ▶ EXEC
            </button>
          )}
          <button className={s.clearBtn} onClick={onClear} title="Clear chat">
            <i className="ti ti-trash" />
          </button>
        </div>
      </div>
    </div>
  )
}
