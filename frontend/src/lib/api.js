/**
 * ShadowTrace API client.
 * All requests go through /api (proxied to FastAPI by Vite).
 */

const BASE = '/api'

function getToken() {
  return localStorage.getItem('st_token') || ''
}

function headers(extra = {}) {
  return {
    'Content-Type': 'application/json',
    ...(getToken() ? { Authorization: `Bearer ${getToken()}` } : {}),
    ...extra,
  }
}

async function req(method, path, body) {
  const res = await fetch(BASE + path, {
    method,
    headers: headers(),
    ...(body !== undefined ? { body: JSON.stringify(body) } : {}),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || res.statusText)
  }
  return res.json()
}

// ── Auth ──────────────────────────────────────────────────────────────────────
export const auth = {
  register: (b) => req('POST', '/auth/register', b),
  login:    (b) => req('POST', '/auth/login', b),
  logout:   ()  => req('POST', '/auth/logout'),
  me:       ()  => req('GET',  '/auth/me'),
}

// ── Sessions ──────────────────────────────────────────────────────────────────
export const sessions = {
  create: (b)  => req('POST',   '/sessions/', b),
  list:   ()   => req('GET',    '/sessions/'),
  get:    (id) => req('GET',    `/sessions/${id}`),
  delete: (id) => req('DELETE', `/sessions/${id}`),
}

// ── Audit ─────────────────────────────────────────────────────────────────────
export const audit = {
  list:  (params = {}) => {
    const qs = new URLSearchParams(
      Object.fromEntries(Object.entries(params).filter(([, v]) => v != null))
    ).toString()
    return req('GET', `/audit/${qs ? '?' + qs : ''}`)
  },
  stats: (sessionId) => req('GET', `/audit/stats${sessionId ? '?session_id=' + sessionId : ''}`),
}

// ── Tools ─────────────────────────────────────────────────────────────────────
export const tools = {
  policies:  ()  => req('GET', '/tools/policies'),
  update:    (b) => req('PUT', '/tools/policies', b),
  stats:     ()  => req('GET', '/tools/stats'),
  recent:    ()  => req('GET', '/tools/calls'),
}

// ── Executions (streaming NDJSON) ─────────────────────────────────────────────
export async function* streamExecution(body, signal) {
  const res = await fetch(BASE + '/executions/run', {
    method: 'POST',
    headers: headers(),
    body: JSON.stringify(body),
    signal,
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || res.statusText)
  }
  const reader = res.body.getReader()
  const dec = new TextDecoder()
  let buf = ''
  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buf += dec.decode(value, { stream: true })
    const lines = buf.split('\n')
    buf = lines.pop()
    for (const line of lines) {
      if (line.trim()) {
        try { yield JSON.parse(line) } catch { /* skip malformed */ }
      }
    }
  }
}
