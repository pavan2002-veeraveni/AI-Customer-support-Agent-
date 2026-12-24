import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Check, X, DollarSign } from 'lucide-react'
import { apiRequest } from '../services/api'
import { useAuth } from '../context/AuthContext'
import type { RefundItem } from '../types'
import { Badge, Button, Card, CardHeader, PageHeader, statusBadgeVariant } from '../components/common/ui'

export function Refunds() {
  const { user } = useAuth()
  const qc = useQueryClient()
  const [ticketId, setTicketId] = useState('TKT-108')
  const [amount, setAmount] = useState('50')
  const [reason, setReason] = useState('Confirmed duplicate charge')
  const [feedback, setFeedback] = useState<{ type: 'ok' | 'err'; text: string } | null>(null)

  const { data: refunds = [] } = useQuery({
    queryKey: ['refunds'],
    queryFn: () => apiRequest<RefundItem[]>('/api/refunds'),
  })

  const reqMutation = useMutation({
    mutationFn: () =>
      apiRequest<{ message?: string }>('/api/refunds/request', {
        method: 'POST',
        body: JSON.stringify({ ticket_id: ticketId, amount: Number(amount), reason }),
      }),
    onSuccess: (res) => {
      setFeedback({ type: 'ok', text: res.message || 'Refund queued as pending awaiting human sign-off.' })
      qc.invalidateQueries({ queryKey: ['refunds'] })
    },
    onError: (err) => setFeedback({ type: 'err', text: err instanceof Error ? err.message : 'Refund rejected' }),
  })

  const decideMutation = useMutation({
    mutationFn: ({ id, decision }: { id: number; decision: 'approve' | 'reject' }) =>
      apiRequest(`/api/refunds/${id}/approve`, { method: 'POST', body: JSON.stringify({ decision }) }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['refunds'] }),
    onError: (err) => setFeedback({ type: 'err', text: err instanceof Error ? err.message : 'Decision failed' }),
  })

  const canApprove = user?.role === 'admin' || user?.role === 'agent'

  return (
    <div>
      <PageHeader
        title="Refund Management"
        subtitle="Capped at $100.00 · Idempotent per ticket · Explicit human approval mandatory before payout."
      />

      <Card className="p-5 mb-6">
        <h3 className="text-sm font-semibold text-slate-900 mb-3 flex items-center gap-2">
          <DollarSign className="w-4 h-4 text-emerald-600" />
          Queue New Refund Request (Demo / Sandbox Only — Never Disburses Real Funds)
        </h3>
        <form
          onSubmit={(e) => {
            e.preventDefault()
            setFeedback(null)
            reqMutation.mutate()
          }}
          className="grid grid-cols-1 md:grid-cols-4 gap-3"
        >
          <input value={ticketId} onChange={(e) => setTicketId(e.target.value)} placeholder="Ticket ID" className="px-3 py-2 text-sm border border-slate-300 rounded-lg" />
          <input type="number" step="0.01" value={amount} onChange={(e) => setAmount(e.target.value)} placeholder="Amount ($)" className="px-3 py-2 text-sm border border-slate-300 rounded-lg" />
          <input value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Reason" className="px-3 py-2 text-sm border border-slate-300 rounded-lg" />
          <Button type="submit" disabled={reqMutation.isPending}>Request Refund</Button>
        </form>
        {feedback && (
          <div className={`mt-3 text-xs px-3 py-2 rounded-lg border ${feedback.type === 'ok' ? 'bg-emerald-50 border-emerald-200 text-emerald-700' : 'bg-rose-50 border-rose-200 text-rose-700'}`}>
            {feedback.text}
          </div>
        )}
      </Card>

      <Card className="overflow-hidden">
        <CardHeader title="Refund Ledger" subtitle={`${refunds.length} refund records`} />
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
              <tr>
                <th className="text-left px-4 py-3">Reference</th>
                <th className="text-left px-4 py-3">Ticket</th>
                <th className="text-left px-4 py-3">Amount</th>
                <th className="text-left px-4 py-3">Reason</th>
                <th className="text-left px-4 py-3">Status</th>
                <th className="text-left px-4 py-3">Approver</th>
                <th className="text-right px-4 py-3">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {refunds.map((r) => (
                <tr key={r.id}>
                  <td className="px-4 py-3 font-mono text-xs font-semibold">{r.reference_code}</td>
                  <td className="px-4 py-3 font-mono text-xs text-blue-600">{r.ticket_code}</td>
                  <td className="px-4 py-3 font-semibold">${r.amount.toFixed(2)}</td>
                  <td className="px-4 py-3 text-slate-600 max-w-xs truncate">{r.reason_redacted}</td>
                  <td className="px-4 py-3"><Badge variant={statusBadgeVariant(r.status)}>{r.status}</Badge></td>
                  <td className="px-4 py-3 text-xs text-slate-500">{r.approved_by_email || '—'}</td>
                  <td className="px-4 py-3 text-right">
                    {r.status === 'pending' && canApprove ? (
                      <div className="inline-flex gap-1.5">
                        <Button size="sm" variant="success" onClick={() => decideMutation.mutate({ id: r.id, decision: 'approve' })}>
                          <Check className="w-3 h-3" /> Approve
                        </Button>
                        <Button size="sm" variant="danger" onClick={() => decideMutation.mutate({ id: r.id, decision: 'reject' })}>
                          <X className="w-3 h-3" /> Reject
                        </Button>
                      </div>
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
