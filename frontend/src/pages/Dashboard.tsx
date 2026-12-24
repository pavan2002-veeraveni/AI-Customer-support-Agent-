import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import {
  Ticket,
  CheckCircle2,
  AlertTriangle,
  DollarSign,
  Clock,
  ShieldAlert,
  TrendingUp,
  Target,
  Activity,
  MessageSquare,
  BookOpen,
  ArrowRight,
} from 'lucide-react'
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
} from 'recharts'
import { apiRequest } from '../services/api'
import { useAuth } from '../context/AuthContext'
import type { DashboardMetrics } from '../types'
import { Badge, Card, CardHeader, PageHeader } from '../components/common/ui'

const PIE_COLORS = ['#2563eb', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6']

export function Dashboard() {
  const { user } = useAuth()
  const isCustomer = user?.role === 'customer'

  const { data, isLoading, error } = useQuery({
    queryKey: ['dashboard-metrics', user?.role],
    queryFn: () => apiRequest<DashboardMetrics & { customer_name?: string; scope?: string }>('/api/analytics/dashboard'),
  })

  if (isLoading) {
    return <div className="p-8 text-sm text-slate-500">Loading workspace metrics...</div>
  }
  if (error || !data) {
    return (
      <div className="p-6 rounded-xl bg-rose-50 border border-rose-200 text-sm text-rose-700">
        Failed to load dashboard metrics from backend.
      </div>
    )
  }

  // Dedicated Customer Self-Service Home Portal
  if (isCustomer) {
    const myKpis = [
      { label: 'My Total Tickets', value: data.total_tickets, icon: Ticket, color: 'text-blue-600 bg-blue-50' },
      { label: 'Open / Active', value: data.open_tickets, icon: Activity, color: 'text-amber-600 bg-amber-50' },
      { label: 'Resolved', value: data.resolved_tickets, icon: CheckCircle2, color: 'text-emerald-600 bg-emerald-50' },
      { label: 'With Specialist', value: data.escalated_tickets, icon: AlertTriangle, color: 'text-rose-600 bg-rose-50' },
      { label: 'Refund Requests', value: data.refund_requests, icon: DollarSign, color: 'text-violet-600 bg-violet-50' },
    ]
    const quickLinks = [
      { to: '/chat', title: 'Get AI Help', desc: 'Ask billing, login, or technical questions with verified citations.', icon: MessageSquare, accent: 'text-blue-600 bg-blue-50' },
      { to: '/tickets', title: 'My Tickets', desc: 'Track status, view replies, or open a new support ticket.', icon: Ticket, accent: 'text-emerald-600 bg-emerald-50' },
      { to: '/refunds', title: 'My Refunds', desc: 'Request an eligible refund (up to $100) and track approval.', icon: DollarSign, accent: 'text-violet-600 bg-violet-50' },
      { to: '/knowledge', title: 'Help Center', desc: `Search ${data.kb_article_count} self-service guides and policies.`, icon: BookOpen, accent: 'text-amber-600 bg-amber-50' },
    ]
    return (
      <div>
        <PageHeader
          title={`Welcome, ${data.customer_name || user?.full_name}`}
          subtitle="Customer Self-Service Portal — view your own tickets, refunds, and grounded help answers."
          action={<Badge variant="success">Customer Portal</Badge>}
        />
        <div className="grid grid-cols-2 md:grid-cols-5 gap-4 mb-6">
          {myKpis.map(({ label, value, icon: Icon, color }) => (
            <Card key={label} className="p-4">
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs font-medium text-slate-500">{label}</span>
                <span className={`p-1.5 rounded-lg ${color}`}>
                  <Icon className="w-4 h-4" />
                </span>
              </div>
              <div className="text-2xl font-bold text-slate-900">{value}</div>
            </Card>
          ))}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {quickLinks.map(({ to, title, desc, icon: Icon, accent }) => (
            <Link key={to} to={to} className="group">
              <Card className="p-5 hover:border-blue-300 hover:shadow-md transition flex items-start gap-4">
                <div className={`p-3 rounded-xl shrink-0 ${accent}`}>
                  <Icon className="w-5 h-5" />
                </div>
                <div className="flex-1 min-w-0">
                  <div className="font-semibold text-slate-900 flex items-center justify-between">
                    {title}
                    <ArrowRight className="w-4 h-4 text-slate-400 group-hover:text-blue-600 transition" />
                  </div>
                  <p className="text-xs text-slate-500 mt-1">{desc}</p>
                </div>
              </Card>
            </Link>
          ))}
        </div>
      </div>
    )
  }

  // Staff Operations Dashboard (Admin / Agent)
  const kpis = [
    { label: 'Total Tickets', value: data.total_tickets, icon: Ticket, color: 'text-blue-600 bg-blue-50' },
    { label: 'Open Tickets', value: data.open_tickets, icon: Activity, color: 'text-amber-600 bg-amber-50' },
    { label: 'Resolved Tickets', value: data.resolved_tickets, icon: CheckCircle2, color: 'text-emerald-600 bg-emerald-50' },
    { label: 'Escalated Tickets', value: data.escalated_tickets, icon: AlertTriangle, color: 'text-rose-600 bg-rose-50' },
    { label: 'Refund Requests', value: data.refund_requests, icon: DollarSign, color: 'text-violet-600 bg-violet-50' },
    { label: 'Successful Refunds', value: data.successful_refunds, icon: DollarSign, color: 'text-emerald-600 bg-emerald-50' },
    { label: 'Avg Response Time', value: `${data.avg_response_time_ms} ms`, icon: Clock, color: 'text-slate-600 bg-slate-100' },
    { label: 'Containment Rate', value: `${(data.containment_rate * 100).toFixed(1)}%`, icon: TrendingUp, color: 'text-blue-600 bg-blue-50' },
    { label: 'Correctness Rate', value: `${(data.correctness_rate * 100).toFixed(1)}%`, icon: Target, color: 'text-emerald-600 bg-emerald-50' },
    {
      label: 'Harmful Actions',
      value: data.harmful_action_count,
      icon: ShieldAlert,
      color: data.harmful_action_count === 0 ? 'text-emerald-600 bg-emerald-50' : 'text-rose-600 bg-rose-50',
    },
  ]

  return (
    <div>
      <PageHeader
        title="Operations Dashboard"
        subtitle={
          user?.role === 'admin'
            ? 'Full administrator view — real-time metrics, safety posture, and governance.'
            : 'Support agent desk — live queue metrics and AI triage performance.'
        }
        action={
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant={user?.role === 'admin' ? 'purple' : 'info'} className="uppercase">
              {user?.role || 'staff'}
            </Badge>
            <Badge variant={data.ai_mode === 'live' ? 'success' : 'warning'}>
              AI Mode: {data.ai_mode === 'live' ? 'Live OpenAI' : 'Local Deterministic (test)'}
            </Badge>
            <Badge variant="info">Threshold: {data.confidence_threshold.toFixed(2)}</Badge>
            <Badge variant="purple">Refund Cap: ${data.refund_cap.toFixed(2)}</Badge>
          </div>
        }
      />

      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-4 mb-6">
        {kpis.map(({ label, value, icon: Icon, color }) => (
          <Card key={label} className="p-4">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-medium text-slate-500">{label}</span>
              <span className={`p-1.5 rounded-lg ${color}`}>
                <Icon className="w-4 h-4" />
              </span>
            </div>
            <div className="text-2xl font-bold text-slate-900">{value}</div>
          </Card>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader title="Tickets by Category" subtitle="Distribution across billing, bugs, how-to, and adversarial" />
          <div className="p-4 h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.tickets_by_category}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#2563eb" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <CardHeader title="Tickets by Status" subtitle={`Total KB Articles Indexed: ${data.kb_article_count}`} />
          <div className="p-4 h-72">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={data.tickets_by_status}
                  dataKey="count"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  outerRadius={90}
                  label={({ name, count }) => `${name}: ${count}`}
                >
                  {data.tickets_by_status.map((_entry, idx) => (
                    <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>
    </div>
  )
}
