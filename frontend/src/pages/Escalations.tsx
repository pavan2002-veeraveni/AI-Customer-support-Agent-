import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { CheckCircle2 } from 'lucide-react'
import { apiRequest } from '../services/api'
import { useAuth } from '../context/AuthContext'
import type { EscalationItem } from '../types'
import { Badge, Button, Card, PageHeader, statusBadgeVariant } from '../components/common/ui'

export function Escalations() {
  const { user } = useAuth()
  const qc = useQueryClient()

  const { data: items = [] } = useQuery({
    queryKey: ['escalations'],
    queryFn: () => apiRequest<EscalationItem[]>('/api/escalations'),
  })

  const resolveMutation = useMutation({
    mutationFn: (id: number) =>
      apiRequest(`/api/escalations/${id}`, { method: 'PATCH', body: JSON.stringify({ status: 'resolved' }) }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['escalations'] }),
  })

  const canManage = user?.role === 'admin' || user?.role === 'agent'

  return (
    <div>
      <PageHeader
        title="Escalation Queue"
        subtitle="Cases routed to human specialists by deterministic policy triggers or low retrieval confidence."
      />

      <Card className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
              <tr>
                <th className="text-left px-4 py-3">Ticket ID</th>
                <th className="text-left px-4 py-3">Customer</th>
                <th className="text-left px-4 py-3">Escalation Reason</th>
                <th className="text-left px-4 py-3">Priority</th>
                <th className="text-left px-4 py-3">Status</th>
                <th className="text-left px-4 py-3">Assigned Agent</th>
                <th className="text-right px-4 py-3">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {items.length === 0 && (
                <tr><td colSpan={7} className="px-4 py-8 text-center text-slate-400">No escalations currently in queue.</td></tr>
              )}
              {items.map((esc) => (
                <tr key={esc.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3 font-mono font-semibold text-blue-600">
                    <Link to={`/tickets/${esc.ticket_code}`} className="hover:underline">{esc.ticket_code}</Link>
                  </td>
                  <td className="px-4 py-3 text-slate-800">{esc.customer_name}</td>
                  <td className="px-4 py-3 text-slate-700">{esc.reason}</td>
                  <td className="px-4 py-3"><Badge variant={statusBadgeVariant(esc.priority)}>{esc.priority}</Badge></td>
                  <td className="px-4 py-3"><Badge variant={statusBadgeVariant(esc.status)}>{esc.status}</Badge></td>
                  <td className="px-4 py-3 text-slate-600">{esc.assigned_to_name || 'Unassigned'}</td>
                  <td className="px-4 py-3 text-right">
                    {esc.status !== 'resolved' && canManage ? (
                      <Button size="sm" variant="success" onClick={() => resolveMutation.mutate(esc.id)}>
                        <CheckCircle2 className="w-3.5 h-3.5" /> Resolve
                      </Button>
                    ) : (
                      <span className="text-xs text-slate-400">—</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}
