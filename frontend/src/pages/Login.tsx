import React, { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Bot, ShieldCheck, Lock } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { Badge, Button, Card } from '../components/common/ui'

const DEMO_ACCOUNTS: Array<{
  role: 'admin' | 'agent' | 'customer'
  label: string
  email: string
  password: string
  access: string
  variant: 'purple' | 'info' | 'success'
}> = [
  {
    role: 'admin',
    label: 'Admin',
    email: 'admin@cloudpulse.example',
    password: 'AdminPass123!',
    access: 'Full console, refunds, eval & KB delete',
    variant: 'purple',
  },
  {
    role: 'agent',
    label: 'Agent',
    email: 'agent@cloudpulse.example',
    password: 'AgentPass123!',
    access: 'Tickets, escalations, refunds & KB edit',
    variant: 'info',
  },
  {
    role: 'customer',
    label: 'Customer',
    email: 'customer@cloudpulse.example',
    password: 'CustomerPass123!',
    access: 'Self-service portal (own tickets only)',
    variant: 'success',
  },
]

export function Login() {
  const { login, register } = useAuth()
  const navigate = useNavigate()
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [email, setEmail] = useState('admin@cloudpulse.example')
  const [password, setPassword] = useState('AdminPass123!')
  const [fullName, setFullName] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      if (mode === 'login') {
        await login(email, password)
      } else {
        await register(email, fullName, password, 'customer')
      }
      navigate('/dashboard')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-slate-900 via-slate-800 to-blue-950 p-4">
      <div className="w-full max-w-lg space-y-6">
        <div className="text-center">
          <div className="inline-flex items-center justify-center w-14 h-14 rounded-2xl bg-blue-600 shadow-lg shadow-blue-900/50 mb-4">
            <Bot className="w-8 h-8 text-white" />
          </div>
          <h1 className="text-2xl font-bold text-white tracking-tight">CloudPulse AI Support</h1>
          <p className="text-sm text-slate-300 mt-1">
            Topic 8 — Grounded RAG, Guarded Actions &amp; Safety Evaluation
          </p>
        </div>

        <Card className="p-6 shadow-2xl">
          <div className="flex rounded-lg bg-slate-100 p-1 mb-5">
            <button
              type="button"
              onClick={() => setMode('login')}
              className={`flex-1 py-1.5 text-xs font-semibold rounded-md transition ${
                mode === 'login' ? 'bg-white shadow text-slate-900' : 'text-slate-600'
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => setMode('register')}
              className={`flex-1 py-1.5 text-xs font-semibold rounded-md transition ${
                mode === 'register' ? 'bg-white shadow text-slate-900' : 'text-slate-600'
              }`}
            >
              Register
            </button>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === 'register' && (
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Full Name</label>
                <input
                  type="text"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                  placeholder="Alex Morgan"
                />
              </div>
            )}

            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Email</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                placeholder="you@cloudpulse.example"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Password</label>
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                placeholder="••••••••"
              />
            </div>

            {error && (
              <div className="text-xs text-rose-700 bg-rose-50 border border-rose-200 rounded-lg px-3 py-2">
                {error}
              </div>
            )}

            <Button type="submit" className="w-full" disabled={submitting}>
              <Lock className="w-4 h-4" />
              {submitting ? 'Authenticating...' : mode === 'login' ? 'Sign In' : 'Create Account'}
            </Button>
          </form>

          {mode === 'login' && (
            <div className="mt-5 pt-4 border-t border-slate-200 space-y-2.5">
              <p className="text-xs font-semibold text-slate-700 flex items-center gap-1.5">
                <ShieldCheck className="w-4 h-4 text-emerald-600" />
                Demo Login Credentials (Synthetic RBAC Accounts)
              </p>
              <div className="space-y-2">
                {DEMO_ACCOUNTS.map((acct) => (
                  <div
                    key={acct.role}
                    className="flex items-center justify-between gap-3 p-2.5 rounded-lg bg-slate-50 border border-slate-200"
                  >
                    <div className="min-w-0 text-[11px] space-y-0.5">
                      <div className="flex items-center gap-2">
                        <Badge variant={acct.variant} className="uppercase text-[10px]">
                          {acct.label}
                        </Badge>
                        <span className="text-slate-500 truncate">{acct.access}</span>
                      </div>
                      <div className="font-mono text-slate-800 truncate">
                        {acct.email} &nbsp;|&nbsp; <span className="font-semibold">{acct.password}</span>
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => {
                        setEmail(acct.email)
                        setPassword(acct.password)
                      }}
                      className="shrink-0 text-[11px] py-1 px-2.5 rounded-md border border-slate-300 bg-white hover:bg-blue-50 hover:border-blue-300 hover:text-blue-700 text-slate-700 font-semibold transition"
                    >
                      Use
                    </button>
                  </div>
                ))}
              </div>
              <p className="text-[10px] text-slate-400">
                Synthetic demo accounts only — no real customer PII or real financial transactions.
              </p>
            </div>
          )}
        </Card>
      </div>
    </div>
  )
}
