import { Outlet, NavLink, useNavigate } from 'react-router-dom'
import {
  LayoutDashboard,
  MessageSquare,
  Ticket,
  BookOpen,
  DollarSign,
  AlertTriangle,
  BarChart3,
  ShieldCheck,
  FlaskConical,
  Settings,
  LogOut,
  Bot,
  Home,
  HelpCircle,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { Badge } from '../components/common/ui'

interface NavGroup {
  section: string
  items: Array<{
    to: string
    label: string
    icon: React.ComponentType<{ className?: string }>
    roles: Array<'admin' | 'agent' | 'customer'>
  }>
}

const NAV_GROUPS: NavGroup[] = [
  {
    section: 'Workspace',
    items: [
      { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard, roles: ['admin', 'agent'] },
      { to: '/dashboard', label: 'My Home', icon: Home, roles: ['customer'] },
      { to: '/chat', label: 'AI Customer Chat', icon: MessageSquare, roles: ['admin', 'agent'] },
      { to: '/chat', label: 'Get AI Help', icon: MessageSquare, roles: ['customer'] },
      { to: '/tickets', label: 'Tickets', icon: Ticket, roles: ['admin', 'agent'] },
      { to: '/tickets', label: 'My Tickets', icon: Ticket, roles: ['customer'] },
    ],
  },
  {
    section: 'Operations',
    items: [
      { to: '/escalations', label: 'Escalations', icon: AlertTriangle, roles: ['admin', 'agent'] },
      { to: '/refunds', label: 'Refunds', icon: DollarSign, roles: ['admin', 'agent'] },
      { to: '/refunds', label: 'My Refunds', icon: DollarSign, roles: ['customer'] },
    ],
  },
  {
    section: 'Knowledge',
    items: [
      { to: '/knowledge', label: 'Knowledge Base', icon: BookOpen, roles: ['admin', 'agent'] },
      { to: '/knowledge', label: 'Help Center', icon: HelpCircle, roles: ['customer'] },
    ],
  },
  {
    section: 'Governance & AI',
    items: [
      { to: '/analytics', label: 'Analytics', icon: BarChart3, roles: ['admin', 'agent'] },
      { to: '/evaluation', label: 'Evaluation Center', icon: FlaskConical, roles: ['admin', 'agent'] },
      { to: '/audit-logs', label: 'Audit Logs', icon: ShieldCheck, roles: ['admin', 'agent'] },
      { to: '/settings', label: 'Settings', icon: Settings, roles: ['admin', 'agent'] },
    ],
  },
]

const ROLE_SUBTITLE: Record<string, string> = {
  admin: 'Administrator Console',
  agent: 'Support Agent Desk',
  customer: 'Customer Self-Service',
}

const ROLE_BADGE_VARIANT: Record<string, 'purple' | 'info' | 'success'> = {
  admin: 'purple',
  agent: 'info',
  customer: 'success',
}

export function AppLayout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const role = user?.role || 'customer'

  const visibleGroups = NAV_GROUPS.map((group) => ({
    ...group,
    items: group.items.filter((item) => item.roles.includes(role)),
  })).filter((group) => group.items.length > 0)

  return (
    <div className="min-h-screen flex bg-slate-50">
      <aside className="w-64 shrink-0 bg-slate-900 text-slate-100 flex flex-col border-r border-slate-800">
        <div className="px-5 py-5 flex items-center gap-3 border-b border-slate-800">
          <div className="w-9 h-9 rounded-lg bg-blue-600 flex items-center justify-center">
            <Bot className="w-5 h-5 text-white" />
          </div>
          <div>
            <div className="font-bold text-sm tracking-tight text-white">CloudPulse AI</div>
            <div className="text-[11px] text-slate-400">{ROLE_SUBTITLE[role]}</div>
          </div>
        </div>

        <nav className="flex-1 p-3 space-y-5 overflow-y-auto scrollbar-thin">
          {visibleGroups.map((group) => (
            <div key={group.section}>
              <div className="px-3 mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                {group.section}
              </div>
              <div className="space-y-1">
                {group.items.map(({ to, label, icon: Icon }) => (
                  <NavLink
                    key={`${group.section}-${to}-${label}`}
                    to={to}
                    className={({ isActive }) =>
                      `flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition ${
                        isActive
                          ? 'bg-blue-600 text-white shadow-sm'
                          : 'text-slate-300 hover:bg-slate-800 hover:text-white'
                      }`
                    }
                  >
                    <Icon className="w-4 h-4 shrink-0" />
                    <span>{label}</span>
                  </NavLink>
                ))}
              </div>
            </div>
          ))}
        </nav>

        <div className="p-4 border-t border-slate-800 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <div className="min-w-0">
              <div className="text-xs font-semibold text-white truncate">{user?.full_name}</div>
              <div className="text-[11px] text-slate-400 truncate">{user?.email}</div>
            </div>
            <Badge variant={ROLE_BADGE_VARIANT[role] || 'info'} className="uppercase text-[10px]">
              {role}
            </Badge>
          </div>
          <button
            onClick={() => {
              logout()
              navigate('/login')
            }}
            className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-lg text-xs font-medium bg-slate-800 hover:bg-slate-700 text-slate-200 transition"
          >
            <LogOut className="w-3.5 h-3.5" />
            Sign Out
          </button>
        </div>
      </aside>

      <main className="flex-1 min-w-0 overflow-y-auto">
        <div className="max-w-7xl mx-auto p-6 lg:p-8">
          <Outlet />
        </div>
      </main>
    </div>
  )
}
