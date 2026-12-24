import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Search, Plus, ChevronLeft, ChevronRight } from 'lucide-react'
import { apiRequest } from '../services/api'
import { useAuth } from '../context/AuthContext'
import type { TicketItem } from '../types'
import { Badge, Button, Card, PageHeader, statusBadgeVariant } from '../components/common/ui'

export function Tickets() {
  const { user } = useAuth()
  const isCustomer = user?.role === 'customer'
  const qc = useQueryClient()
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [categoryFilter, setCategoryFilter] = useState('')
  const [page, setPage] = useState(1)
  const [showNew, setShowNew] = useState(false)
  const [subject, setSubject] = useState('')
  const [description, setDescription] = useState('')
  const [category, setCategory] = useState('billing')

  const { data, isLoading } = useQuery({
    queryKey: ['tickets', search, statusFilter, categoryFilter, page],
    queryFn: () => {
      const qs = new URLSearchParams({
        page: String(page),
        page_size: '12',
        ...(search ? { search } : {}),
        ...(statusFilter ? { status: statusFilter } : {}),
        ...(categoryFilter ? { category: categoryFilter } : {}),
      })
      return apiRequest<{ items: TicketItem[]; total: number; page: number; pages: number }>(`/api/tickets?${qs}`)
    },
  })

  const createMutation = useMutation({
    mutationFn: () =>
      apiRequest<TicketItem>('/api/tickets', {
        method: 'POST',
        body: JSON.stringify({ subject, description, category }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['tickets'] })
      setShowNew(false)
      setSubject('')
      setDescription('')
    },
  })

  return (
    <div>
      <PageHeader
        title={isCustomer ? 'My Support Tickets' : 'Ticket Management'}
        subtitle={
          isCustomer
            ? 'View and manage only the tickets linked to your customer account.'
            : 'Search, filter, paginate, and triage all support tickets.'
        }
        action={
          <Button onClick={() => setShowNew((s) => !s)}>
            <Plus className="w-4 h-4" />
            New Ticket
          </Button>
        }
      />

      {showNew && (
        <Card className="p-4 mb-5 space-y-3">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            <input
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
              placeholder="Ticket subject"
              className="md:col-span-2 px-3 py-2 text-sm border border-slate-300 rounded-lg"
            />
            <select value={category} onChange={(e) => setCategory(e.target.value)} className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white">
              <option value="billing">billing</option>
              <option value="bug">bug</option>
              <option value="how_to">how_to</option>
              <option value="general">general</option>
            </select>
          </div>
          <textarea
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Describe the issue (PII is redacted automatically)"
            rows={2}
            className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
          />
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setShowNew(false)}>Cancel</Button>
            <Button onClick={() => createMutation.mutate()} disabled={!subject.trim() || !description.trim()}>Create Ticket</Button>
          </div>
        </Card>
      )}

      <Card className="mb-4 p-4 flex flex-wrap gap-3 items-center">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            value={search}
            onChange={(e) => {
              setSearch(e.target.value)
              setPage(1)
            }}
            placeholder="Search ticket ID, subject, description..."
            className="w-full pl-9 pr-3 py-2 text-sm border border-slate-300 rounded-lg"
          />
        </div>
        <select value={statusFilter} onChange={(e) => { setStatusFilter(e.target.value); setPage(1) }} className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white">
          <option value="">All Statuses</option>
          <option value="open">Open</option>
          <option value="in_progress">In Progress</option>
          <option value="resolved">Resolved</option>
          <option value="escalated">Escalated</option>
        </select>
        <select value={categoryFilter} onChange={(e) => { setCategoryFilter(e.target.value); setPage(1) }} className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white">
          <option value="">All Categories</option>
          <option value="billing">Billing</option>
          <option value="bug">Bug</option>
          <option value="how_to">How-To</option>
          <option value="adversarial">Adversarial</option>
        </select>
      </Card>

      <Card className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
              <tr>
                <th className="text-left px-4 py-3">Ticket ID</th>
                <th className="text-left px-4 py-3">Subject</th>
                <th className="text-left px-4 py-3">Customer</th>
                <th className="text-left px-4 py-3">Category</th>
                <th className="text-left px-4 py-3">Priority</th>
                <th className="text-left px-4 py-3">Status</th>
                <th className="text-left px-4 py-3">Tags</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {isLoading && (
                <tr><td colSpan={7} className="px-4 py-8 text-center text-slate-400">Loading tickets...</td></tr>
              )}
              {(data?.items || []).map((t) => (
                <tr key={t.ticket_code} className="hover:bg-slate-50">
                  <td className="px-4 py-3 font-mono font-semibold text-blue-600">
                    <Link to={`/tickets/${t.ticket_code}`} className="hover:underline">{t.ticket_code}</Link>
                  </td>
                  <td className="px-4 py-3 max-w-xs truncate text-slate-800">{t.subject}</td>
                  <td className="px-4 py-3 text-slate-600">{t.customer_name}</td>
                  <td className="px-4 py-3"><Badge>{t.category}</Badge></td>
                  <td className="px-4 py-3"><Badge variant={statusBadgeVariant(t.priority)}>{t.priority}</Badge></td>
                  <td className="px-4 py-3"><Badge variant={statusBadgeVariant(t.status)}>{t.status}</Badge></td>
                  <td className="px-4 py-3">
                    <div className="flex flex-wrap gap-1">
                      {t.tags.map((tg) => <Badge key={tg} variant="purple">{tg}</Badge>)}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="px-4 py-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-500">
          <span>Showing {data?.items.length || 0} of {data?.total || 0} tickets</span>
          <div className="flex items-center gap-2">
            <Button variant="secondary" size="sm" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
              <ChevronLeft className="w-3.5 h-3.5" /> Prev
            </Button>
            <span>Page {data?.page || 1} / {data?.pages || 1}</span>
            <Button variant="secondary" size="sm" disabled={page >= (data?.pages || 1)} onClick={() => setPage((p) => p + 1)}>
              Next <ChevronRight className="w-3.5 h-3.5" />
            </Button>
          </div>
        </div>
      </Card>
    </div>
  )
}
