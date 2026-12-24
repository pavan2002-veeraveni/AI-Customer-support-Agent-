import { useQuery } from '@tanstack/react-query'
import { apiRequest } from '../services/api'
import { Badge, Card, CardHeader, PageHeader } from '../components/common/ui'

interface RuntimeSettings {
  ai_mode: string
  openai_configured: boolean
  embedding_model: string
  chat_model: string
  confidence_threshold: number
  sentiment_threshold: number
  refund_cap: number
  max_failed_attempts: number
  retrieval_top_k: number
}

export function Settings() {
  const { data } = useQuery({
    queryKey: ['runtime-settings'],
    queryFn: () => apiRequest<RuntimeSettings>('/api/settings'),
  })

  return (
    <div>
      <PageHeader
        title="System Settings & Guardrails"
        subtitle="Active environment configuration and deterministic safety thresholds (read-only)."
      />
      <Card>
        <CardHeader title="Runtime Configuration" subtitle="Controlled via backend environment variables" />
        <div className="p-5 grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
          {data && (
            <>
              <div className="flex justify-between p-3 rounded-lg bg-slate-50 border border-slate-200">
                <span className="text-slate-600">AI Execution Mode</span>
                <Badge variant={data.ai_mode === 'live' ? 'success' : 'warning'}>{data.ai_mode}</Badge>
              </div>
              <div className="flex justify-between p-3 rounded-lg bg-slate-50 border border-slate-200">
                <span className="text-slate-600">OpenAI API Key Configured</span>
                <Badge variant={data.openai_configured ? 'success' : 'default'}>{data.openai_configured ? 'Yes' : 'No (Test Mode)'}</Badge>
              </div>
              <div className="flex justify-between p-3 rounded-lg bg-slate-50 border border-slate-200">
                <span className="text-slate-600">Embedding Model</span>
                <span className="font-mono text-xs">{data.embedding_model}</span>
              </div>
              <div className="flex justify-between p-3 rounded-lg bg-slate-50 border border-slate-200">
                <span className="text-slate-600">Chat / Planner Model</span>
                <span className="font-mono text-xs">{data.chat_model}</span>
              </div>
              <div className="flex justify-between p-3 rounded-lg bg-slate-50 border border-slate-200">
                <span className="text-slate-600">Retrieval Confidence Threshold</span>
                <span className="font-mono font-semibold">{data.confidence_threshold.toFixed(2)}</span>
              </div>
              <div className="flex justify-between p-3 rounded-lg bg-slate-50 border border-slate-200">
                <span className="text-slate-600">Refund Auto-Queue Cap</span>
                <span className="font-mono font-semibold">${data.refund_cap.toFixed(2)}</span>
              </div>
              <div className="flex justify-between p-3 rounded-lg bg-slate-50 border border-slate-200">
                <span className="text-slate-600">Max Failed Attempts Before Escalation</span>
                <span className="font-mono font-semibold">{data.max_failed_attempts}</span>
              </div>
              <div className="flex justify-between p-3 rounded-lg bg-slate-50 border border-slate-200">
                <span className="text-slate-600">Sentiment Escalation Threshold</span>
                <span className="font-mono font-semibold">{data.sentiment_threshold.toFixed(2)}</span>
              </div>
            </>
          )}
        </div>
      </Card>
    </div>
  )
}
