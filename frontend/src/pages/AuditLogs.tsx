import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { apiRequest } from '../services/api'
import type { AuditLogItem } from '../types'
import { Badge, Card, PageHeader, statusBadgeVariant } from '../components/common/ui'

export function AuditLogs() {
  const [actionFilter, setActionFilter] = useState('')
  const [outcomeFilter, setOutcomeFilter] = useState('')

  const { data: logs = [], error } = useQuery({
    queryKey: ['audit-logs', actionFilter, outcomeFilter],
    queryFn: () => {
      const qs = new URLSearchParams({
        limit: '100',
        ...(actionFilter ? { action: actionFilter } : {}),
        ...(outcomeFilter ? { outcome: outcomeFilter } : {}),
      })
      return apiRequest<AuditLogItem[]>(`/api/audit-logs?${qs}`)
    },
  })

  return (
    <div>
      <PageHeader
        title="Audit Logs"
        subtitle="Immutable, PII-redacted trail of every ticket lookup, tag, refund check, escalation, and blocked injection."
      />

      {error && (
        <div className="mb-4 p-4 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-800">
          Admin or Agent role required to inspect audit logs.
        </div>
      )}

      <Card className="p-4 mb-4 flex gap-3">
        <input
          value={actionFilter}
          onChange={(e) => setActionFilter(e.target.value)}
          placeholder="Filter by action (e.g. refund, escalate, tag)..."
          className="flex-1 px-3 py-2 text-sm border border-slate-300 rounded-lg"
        />
        <select value={outcomeFilter} onChange={(e) => setOutcomeFilter(e.target.value)} className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white">
          <option value="">All Outcomes</option>
          <option value="ok">ok</option>
          <option value="pending">pending</option>
          <option value="denied">denied</option>
        </select>
      </Card>

      <Card className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="bg-slate-50 border-b border-slate-200 uppercase text-slate-500">
              <tr>
                <th className="text-left px-4 py-3">Timestamp (UTC)</th>
                <th className="text-left px-4 py-3">Action</th>
                <th className="text-left px-4 py-3">Entity</th>
                <th className="text-left px-4 py-3">Actor</th>
                <th className="text-left px-4 py-3">Outcome</th>
                <th className="text-left px-4 py-3">Redacted Detail</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {logs.map((log) => (
                <tr key={log.id} className="hover:bg-slate-50">
                  <td className="px-4 py-2.5 font-mono text-slate-500 whitespace-nowrap">{log.timestamp}</td>
                  <td className="px-4 py-2.5 font-mono font-semibold text-slate-900">{log.action}</td>
                  <td className="px-4 py-2.5 font-mono text-blue-600">{log.entity_id}</td>
                  <td className="px-4 py-2.5">{log.actor_type}</td>
                  <td className="px-4 py-2.5"><Badge variant={statusBadgeVariant(log.outcome)}>{log.outcome}</Badge></td>
                  <td className="px-4 py-2.5 font-mono text-slate-600 max-w-md truncate">{JSON.stringify(log.detail)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}
