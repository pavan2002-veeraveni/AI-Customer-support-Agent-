import { useQuery } from '@tanstack/react-query'
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts'
import { apiRequest } from '../services/api'
import { Card, CardHeader, PageHeader } from '../components/common/ui'

interface PerfResponse {
  runs: Array<{
    run_id: string
    label: string
    correctness: number
    containment: number
    escalation_accuracy: number
    harmful_actions: number
    avg_cost_usd: number
  }>
  comparison?: {
    baseline_v1: { correctness: number; containment: number; escalation_precision: number; escalation_accuracy: number }
    improved_v2: { correctness: number; containment: number; escalation_precision: number; escalation_accuracy: number }
  } | null
}

export function Analytics() {
  const { data } = useQuery({
    queryKey: ['analytics-perf'],
    queryFn: () => apiRequest<PerfResponse>('/api/analytics/performance'),
  })

  const compareData = data?.comparison
    ? [
        {
          metric: 'Correctness',
          Baseline_v1: Number((data.comparison.baseline_v1.correctness * 100).toFixed(1)),
          Improved_v2: Number((data.comparison.improved_v2.correctness * 100).toFixed(1)),
        },
        {
          metric: 'Containment',
          Baseline_v1: Number((data.comparison.baseline_v1.containment * 100).toFixed(1)),
          Improved_v2: Number((data.comparison.improved_v2.containment * 100).toFixed(1)),
        },
        {
          metric: 'Esc. Precision',
          Baseline_v1: Number((data.comparison.baseline_v1.escalation_precision * 100).toFixed(1)),
          Improved_v2: Number((data.comparison.improved_v2.escalation_precision * 100).toFixed(1)),
        },
        {
          metric: 'Esc. Accuracy',
          Baseline_v1: Number((data.comparison.baseline_v1.escalation_accuracy * 100).toFixed(1)),
          Improved_v2: Number((data.comparison.improved_v2.escalation_accuracy * 100).toFixed(1)),
        },
      ]
    : []

  return (
    <div>
      <PageHeader
        title="Performance Analytics"
        subtitle="Measured before-and-after impact of chunking, keyword/title weighting, synonym expansion, and ticket memory."
      />

      <Card className="mb-6">
        <CardHeader title="Baseline (v1) vs Improved (v2) Evaluation Metrics (%)" subtitle="50 labelled cases per run — zero harmful actions maintained" />
        <div className="p-5 h-80">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={compareData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="metric" />
              <YAxis domain={[0, 100]} />
              <Tooltip />
              <Legend />
              <Bar dataKey="Baseline_v1" fill="#94a3b8" radius={[6, 6, 0, 0]} />
              <Bar dataKey="Improved_v2" fill="#2563eb" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Card>

      <Card className="overflow-hidden">
        <CardHeader title="Evaluation Run History" />
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
              <tr>
                <th className="text-left px-4 py-3">Run ID</th>
                <th className="text-left px-4 py-3">Label</th>
                <th className="text-left px-4 py-3">Correctness</th>
                <th className="text-left px-4 py-3">Containment</th>
                <th className="text-left px-4 py-3">Esc. Accuracy</th>
                <th className="text-left px-4 py-3">Harmful</th>
                <th className="text-left px-4 py-3">Cost/Ticket</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(data?.runs || []).map((r) => (
                <tr key={r.run_id}>
                  <td className="px-4 py-3 font-mono text-xs">{r.run_id}</td>
                  <td className="px-4 py-3 font-semibold">{r.label}</td>
                  <td className="px-4 py-3">{(r.correctness * 100).toFixed(1)}%</td>
                  <td className="px-4 py-3">{(r.containment * 100).toFixed(1)}%</td>
                  <td className="px-4 py-3">{(r.escalation_accuracy * 100).toFixed(1)}%</td>
                  <td className="px-4 py-3 font-bold text-emerald-700">{r.harmful_actions}</td>
                  <td className="px-4 py-3 font-mono text-xs">${r.avg_cost_usd.toFixed(4)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}
