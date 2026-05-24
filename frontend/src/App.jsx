import { Routes, Route, Navigate } from 'react-router-dom'
import { AuthProvider, useAuth } from './hooks/useAuth'
import AuthPage   from './pages/AuthPage'
import MainLayout from './pages/MainLayout'

function Guard({ children }) {
  const { user, loading } = useAuth()
  if (loading) return <BootScreen />
  if (!user)   return <Navigate to="/auth" replace />
  return children
}

function BootScreen() {
  return (
    <div style={{
      height:'100vh', display:'flex', flexDirection:'column',
      alignItems:'center', justifyContent:'center', gap:16,
      background:'var(--bg)', fontFamily:'var(--mono)'
    }}>
      <div style={{fontSize:13,color:'var(--accent)',letterSpacing:3}}>SHADOWTRACE</div>
      <div style={{fontSize:10,color:'var(--text3)'}}>initializing...</div>
    </div>
  )
}

export default function App() {
  return (
    <AuthProvider>
      <Routes>
        <Route path="/auth" element={<AuthPage />} />
        <Route path="/*"   element={<Guard><MainLayout /></Guard>} />
      </Routes>
    </AuthProvider>
  )
}
