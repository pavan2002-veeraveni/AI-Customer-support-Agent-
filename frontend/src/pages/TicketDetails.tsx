import { useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft, Tag as TagIcon } from 'lucide-react'
import { apiRequest } from '../services/api'
import { useAuth } from '../context/AuthContext'
import type { TicketItem } from '../types'
import { Badge, Button, Card, CardHeader, PageHeader, statusBadgeVariant } from '../components/common/ui'

export function TicketDetails() {
  const { user } = useAuth()
  const canManage = user?.role === 'admin' || user?.role === 'agent'
  const { ticketId } = useParams<{ ticketId: string }>()
  const qc = useQueryClient()
  const [newTag, setNewTag] = useState('')
  const [statusMsg, setStatusMsg] = useState('')

  const { data: ticket, isLoading } = useQuery({
    queryKey: ['ticket-detail', ticketId],
    queryFn: () => apiRequest<TicketItem>(`/api/tickets/${ticketId}`),
    enabled: Boolean(ticketId),
  })

  const statusMutation = useMutation({
    mutationFn: (status: string) =>
      apiRequest(`/api/tickets/${ticketId}`, { method: 'PATCH', body: JSON.stringify({ status }) }),
    onSuccess: () => {
      setStatusMsg('Status updated.')
      qc.invalidateQueries({ queryKey: ['ticket-detail', ticketId] })
    },
  })

  const tagMutation = useMutation({
    mutationFn: (tag: string) =>
      apiRequest(`/api/tickets/${ticketId}/tags`, { method: 'POST', body: JSON.stringify({ tag }) }),
    onSuccess: () => {
      setNewTag('')
      qc.invalidateQueries({ queryKey: ['ticket-detail', ticketId] })
    },
  })

  if (isLoading || !ticket) return <div className="p-8 text-sm text-slate-500">Loading ticket details...</div>

  return (
    <div>
      <Link to="/tickets" className="inline-flex items-center gap-1 text-xs font-medium text-blue-600 hover:underline mb-3">
        <ArrowLeft className="w-3.5 h-3.5" /> Back to Tickets
      </Link>
      <PageHeader
        title={`${ticket.ticket_code}: ${ticket.subject}`}
        subtitle={`Customer: ${ticket.customer_name} (${ticket.customer_code})`}
        action={
          <div className="flex items-center gap-2">
            <Badge variant={statusBadgeVariant(ticket.status)}>{ticket.status}</Badge>
            {canManage && (
              <select
                value={ticket.status}
                onChange={(e) => statusMutation.mutate(e.target.value)}
                className="text-xs border border-slate-300 rounded-lg px-2 py-1.5 bg-white"
              >
                <option value="open">open</option>
                <option value="in_progress">in_progress</option>
                <option value="resolved">resolved</option>
                <option value="escalated">escalated</option>
                <option value="closed">closed</option>
              </select>
            )}
          </div>
        }
      />

      {statusMsg && <div className="mb-4 text-xs text-emerald-700 bg-emerald-50 border border-emerald-200 rounded-lg px-3 py-2">{statusMsg}</div>}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-6">
          <Card>
            <CardHeader title="Redacted Description" subtitle="PII automatically masked before storage" />
            <div className="p-5 text-sm text-slate-800 whitespace-pre-wrap">{ticket.description_redacted}</div>
          </Card>

          <Card>
            <CardHeader title="Conversation History" subtitle="All agent & customer turns persisted in DB" />
            <div className="p-5 space-y-3">
              {(ticket.history || []).length === 0 ? (
                <div className="text-xs text-slate-400">No chat turns recorded yet for this ticket.</div>
              ) : (
                (ticket.history || []).map((h) => (
                  <div key={h.id} className={`p-3 rounded-lg text-sm border ${h.role === 'user' ? 'bg-blue-50 border-blue-100' : 'bg-slate-50 border-slate-200'}`}>
                    <div className="flex justify-between text-xs text-slate-500 mb-1">
                      <span className="font-semibold uppercase">{h.role}</span>
                      <span>{new Date(h.created_at).toLocaleString()}</span>
                    </div>
                    <p className="whitespace-pre-wrap">{h.message}</p>
                  </div>
                ))
              )}
            </div>
          </Card>
        </div>

        <div className="space-y-6">
          <Card>
            <CardHeader title="Tags" subtitle="Duplicate tags prevented by DB constraint" />
            <div className="p-4 space-y-3">
              <div className="flex flex-wrap gap-1.5">
                {ticket.tags.length > 0 ? ticket.tags.map((tg) => <Badge key={tg} variant="purple">{tg}</Badge>) : <span className="text-xs text-slate-400">No tags</span>}
              </div>
              {canManage && (
                <form
                  onSubmit={(e) => {
                    e.preventDefault()
                    if (newTag.trim()) tagMutation.mutate(newTag.trim())
                  }}
                  className="flex gap-2"
                >
                  <input
                    value={newTag}
                    onChange={(e) => setNewTag(e.target.value)}
                    placeholder="Add tag..."
                    className="flex-1 px-2.5 py-1.5 text-xs border border-slate-300 rounded-lg"
                  />
                  <Button size="sm" type="submit"><TagIcon className="w-3 h-3" /> Add</Button>
                </form>
              )}
            </div>
          </Card>

          <Card>
            <CardHeader title="Refund History" />
            <div className="p-4 text-xs space-y-2">
              {(ticket.refunds || []).length === 0 ? (
                <div className="text-slate-400">No refunds recorded for this ticket.</div>
              ) : (
                (ticket.refunds || []).map((r) => (
                  <div key={r.id} className="p-2.5 rounded-lg border border-slate-200 bg-slate-50">
                    <div className="flex justify-between font-semibold">
                      <span className="font-mono">{r.reference_code}</span>
                      <span>${r.amount.toFixed(2)}</span>
                    </div>
                    <div className="flex justify-between mt-1">
                      <span className="text-slate-500 truncate">{r.reason}</span>
                      <Badge variant={statusBadgeVariant(r.status)}>{r.status}</Badge>
                    </div>
                  </div>
                ))
              )}
            </div>
          </Card>
        </div>
      </div>
    </div>
  )
}
