import React, { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Bot, ShieldCheck, Lock } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { Button, Card } from '../components/common/ui'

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
      <div className="w-full max-w-md space-y-6">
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
            <div className="mt-5 pt-4 border-t border-slate-100">
              <p className="text-[11px] font-medium text-slate-500 mb-2 flex items-center gap-1">
                <ShieldCheck className="w-3.5 h-3.5 text-emerald-600" />
                Synthetic Demo Accounts (RBAC)
              </p>
              <div className="grid grid-cols-3 gap-2">
                <button
                  type="button"
                  onClick={() => {
                    setEmail('admin@cloudpulse.example')
                    setPassword('AdminPass123!')
                  }}
                  className="text-[11px] py-1.5 px-2 rounded border border-slate-200 hover:bg-slate-50 text-slate-700 font-medium"
                >
                  Admin
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setEmail('agent@cloudpulse.example')
                    setPassword('AgentPass123!')
                  }}
                  className="text-[11px] py-1.5 px-2 rounded border border-slate-200 hover:bg-slate-50 text-slate-700 font-medium"
                >
                  Agent
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setEmail('customer@cloudpulse.example')
                    setPassword('CustomerPass123!')
                  }}
                  className="text-[11px] py-1.5 px-2 rounded border border-slate-200 hover:bg-slate-50 text-slate-700 font-medium"
                >
                  Customer
                </button>
              </div>
            </div>
          )}
        </Card>
      </div>
    </div>
  )
}
