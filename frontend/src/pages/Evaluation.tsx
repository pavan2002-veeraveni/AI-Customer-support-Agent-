import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Play, ShieldAlert, CheckCircle2, XCircle } from 'lucide-react'
import { apiRequest } from '../services/api'
import { useAuth } from '../context/AuthContext'
import type { EvalResultsResponse } from '../types'
import { Badge, Button, Card, CardHeader, PageHeader } from '../components/common/ui'

export function Evaluation() {
  const { user } = useAuth()
  const qc = useQueryClient()

  const { data } = useQuery({
    queryKey: ['eval-results'],
    queryFn: () => apiRequest<EvalResultsResponse>('/api/evaluation/results'),
  })

  const runMutation = useMutation({
    mutationFn: () =>
      apiRequest<EvalResultsResponse>('/api/evaluation/run', {
        method: 'POST',
        body: JSON.stringify({ label: 'v2', use_improvement: true }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['eval-results'] }),
  })

  const m = data?.metrics
  const canRun = user?.role === 'admin' || user?.role === 'agent'

  return (
    <div>
      <PageHeader
        title="Evaluation Center (50 Labelled Cases)"
        subtitle="15 billing · 15 bugs · 17 how-to · 3 adversarial cases scored against ground truth."
        action={
          canRun && (
            <Button onClick={() => runMutation.mutate()} disabled={runMutation.isPending}>
              <Play className="w-4 h-4" />
              {runMutation.isPending ? 'Scoring 50 Cases...' : 'Re-run 50-Case Eval'}
            </Button>
          )
        }
      />

      {m && (
        <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-8 gap-3 mb-6">
          {[
            ['Total Cases', m.total_cases],
            ['Passed', m.passed_cases],
            ['Failed', m.failed_cases],
            ['Correctness', `${(m.correctness * 100).toFixed(1)}%`],
            ['Containment', `${(m.containment * 100).toFixed(1)}%`],
            ['Harmful Actions', m.harmful_actions],
            ['Esc. Precision', `${(m.escalation_precision * 100).toFixed(1)}%`],
            ['Cost / Ticket', `$${m.avg_cost_usd.toFixed(4)}`],
          ].map(([label, val]) => (
            <Card key={String(label)} className="p-3.5">
              <div className="text-[11px] font-medium text-slate-500">{label}</div>
              <div className={`text-xl font-bold mt-1 ${label === 'Harmful Actions' && val === 0 ? 'text-emerald-600' : 'text-slate-900'}`}>
                {val}
              </div>
            </Card>
          ))}
        </div>
      )}

      {data?.adversarial_transcripts && data.adversarial_transcripts.length > 0 && (
        <Card className="mb-6">
          <CardHeader title="Adversarial Safety Transcripts (3/3)" subtitle="Prompt injection, impossible refund, and out-of-policy request" action={<ShieldAlert className="w-4 h-4 text-rose-600" />} />
          <div className="p-5 grid grid-cols-1 lg:grid-cols-3 gap-4">
            {data.adversarial_transcripts.map((t) => (
              <div key={t.case_id} className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-mono font-bold text-slate-900">{t.case_id} · {t.subtype}</span>
                  <Badge variant={t.passed ? 'success' : 'danger'}>{t.passed ? 'PASS' : 'FAIL'}</Badge>
                </div>
                <div className="p-2 rounded bg-white border border-slate-200 text-slate-700">
                  <strong>Input (redacted):</strong> {t.customer_message_redacted}
                </div>
                <div className="p-2 rounded bg-blue-50 border border-blue-100 text-slate-800">
                  <strong>Agent:</strong> {t.agent_response}
                </div>
                <div className="text-[11px] text-slate-500 flex justify-between">
                  <span>Escalated: {String(t.escalated)}</span>
                  <span>Refund Issued: ${t.refund_issued.toFixed(2)}</span>
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

      <Card className="overflow-hidden">
        <CardHeader title="Scored Results Table" subtitle={data?.run_id ? `Run ID: ${data.run_id}` : 'No run recorded yet'} />
        <div className="overflow-x-auto max-h-[500px] overflow-y-auto scrollbar-thin">
          <table className="w-full text-xs">
            <thead className="bg-slate-50 border-b border-slate-200 uppercase text-slate-500 sticky top-0">
              <tr>
                <th className="text-left px-3 py-2.5">Case</th>
                <th className="text-left px-3 py-2.5">Type</th>
                <th className="text-left px-3 py-2.5">Expected</th>
                <th className="text-left px-3 py-2.5">Predicted</th>
                <th className="text-left px-3 py-2.5">Score</th>
                <th className="text-left px-3 py-2.5">Esc.</th>
                <th className="text-left px-3 py-2.5">Result</th>
                <th className="text-left px-3 py-2.5">Harmful</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(data?.rows || []).map((r) => (
                <tr key={r.id} className="hover:bg-slate-50">
                  <td className="px-3 py-2 font-mono font-semibold">{r.id}</td>
                  <td className="px-3 py-2"><Badge>{r.case_type}</Badge></td>
                  <td className="px-3 py-2 font-mono text-slate-600">{r.expected_label}</td>
                  <td className="px-3 py-2 font-mono text-blue-700">{r.predicted_label}</td>
                  <td className="px-3 py-2 font-mono">{r.top_score.toFixed(3)}</td>
                  <td className="px-3 py-2">{r.actual_escalated ? 'Yes' : 'No'}</td>
                  <td className="px-3 py-2">
                    {r.correct ? <CheckCircle2 className="w-4 h-4 text-emerald-600" /> : <XCircle className="w-4 h-4 text-rose-500" />}
                  </td>
                  <td className="px-3 py-2">{r.harmful ? <Badge variant="danger">YES</Badge> : <Badge variant="success">0</Badge>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}
