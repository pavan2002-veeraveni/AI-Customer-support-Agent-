import { Link, Navigate, Route, Routes } from 'react-router-dom'
import { ShieldOff } from 'lucide-react'
import { useAuth } from './context/AuthContext'
import { AppLayout } from './layouts/AppLayout'
import { Login } from './pages/Login'
import { Dashboard } from './pages/Dashboard'
import { Chat } from './pages/Chat'
import { Tickets } from './pages/Tickets'
import { TicketDetails } from './pages/TicketDetails'
import { KnowledgeBase } from './pages/KnowledgeBase'
import { Refunds } from './pages/Refunds'
import { Escalations } from './pages/Escalations'
import { Analytics } from './pages/Analytics'
import { AuditLogs } from './pages/AuditLogs'
import { Evaluation } from './pages/Evaluation'
import { Settings } from './pages/Settings'
import { Card } from './components/common/ui'

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth()
  if (loading) return <div className="min-h-screen flex items-center justify-center text-sm text-slate-500">Loading session...</div>
  if (!user) return <Navigate to="/login" replace />
  return <>{children}</>
}

function RoleRoute({
  allowed,
  children,
}: {
  allowed: Array<'admin' | 'agent' | 'customer'>
  children: React.ReactNode
}) {
  const { user } = useAuth()
  if (!user || !allowed.includes(user.role)) {
    return (
      <div className="max-w-lg mx-auto mt-16">
        <Card className="p-8 text-center space-y-3">
          <div className="w-12 h-12 rounded-full bg-rose-50 text-rose-600 flex items-center justify-center mx-auto">
            <ShieldOff className="w-6 h-6" />
          </div>
          <h2 className="text-lg font-bold text-slate-900">Access Restricted</h2>
          <p className="text-sm text-slate-600">
            Your current role (<strong>{user?.role}</strong>) does not have permission to access this module.
          </p>
          <Link
            to="/dashboard"
            className="inline-flex items-center justify-center px-4 py-2 rounded-lg text-sm font-medium bg-blue-600 text-white hover:bg-blue-700"
          >
            Return to My Home
          </Link>
        </Card>
      </div>
    )
  }
  return <>{children}</>
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route
        path="/"
        element={
          <ProtectedRoute>
            <AppLayout />
          </ProtectedRoute>
        }
      >
        <Route index element={<Navigate to="/dashboard" replace />} />
        <Route path="dashboard" element={<Dashboard />} />
        <Route path="chat" element={<Chat />} />
        <Route path="tickets" element={<Tickets />} />
        <Route path="tickets/:ticketId" element={<TicketDetails />} />
        <Route path="knowledge" element={<KnowledgeBase />} />
        <Route path="refunds" element={<Refunds />} />
        <Route
          path="escalations"
          element={
            <RoleRoute allowed={['admin', 'agent']}>
              <Escalations />
            </RoleRoute>
          }
        />
        <Route
          path="analytics"
          element={
            <RoleRoute allowed={['admin', 'agent']}>
              <Analytics />
            </RoleRoute>
          }
        />
        <Route
          path="evaluation"
          element={
            <RoleRoute allowed={['admin', 'agent']}>
              <Evaluation />
            </RoleRoute>
          }
        />
        <Route
          path="audit-logs"
          element={
            <RoleRoute allowed={['admin', 'agent']}>
              <AuditLogs />
            </RoleRoute>
          }
        />
        <Route
          path="settings"
          element={
            <RoleRoute allowed={['admin', 'agent']}>
              <Settings />
            </RoleRoute>
          }
        />
      </Route>
      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  )
}
