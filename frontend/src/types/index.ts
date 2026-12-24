export interface User {
  id: number
  email: string
  full_name: string
  role: 'admin' | 'agent' | 'customer'
  is_active: boolean
  created_at: string
}

export interface Citation {
  id: string
  title: string
  score: number
  excerpt: string
}

export interface ChatResponse {
  session_id: string
  ticket_id: string
  reply: string
  answer_label: string
  citations: Citation[]
  top_score: number
  escalated: boolean
  escalation_reason: string
  actions: Array<{ tool: string; args: Record<string, unknown>; result: Record<string, unknown> }>
  refund_status?: string | null
  refund_issued: number
  mode: string
  cost_usd: number
  latency_ms: number
  trace_file?: string | null
  pii_redacted_counts: Record<string, number>
  recent_ticket_memory: Array<{ ticket_id: string; subject: string; status: string }>
}

export interface TicketItem {
  id: number
  ticket_code: string
  customer_code: string
  customer_name: string
  subject: string
  description_redacted: string
  category: string
  priority: string
  status: string
  failed_attempts: number
  escalation_reason?: string | null
  last_confidence?: number | null
  tags: string[]
  refund_summary?: { id: number; reference_code: string; amount: number; status: string } | null
  created_at: string
  updated_at: string
  history?: Array<{
    id: number
    role: string
    message: string
    citations: Citation[]
    actions: Array<Record<string, unknown>>
    confidence?: number
    escalated: boolean
    created_at: string
  }>
  refunds?: Array<{
    id: number
    reference_code: string
    amount: number
    reason: string
    status: string
    created_at: string
  }>
}

export interface RefundItem {
  id: number
  reference_code: string
  ticket_code: string
  idempotency_key: string
  amount: number
  reason_redacted: string
  status: string
  requested_by?: string | null
  approved_by_email?: string | null
  approved_at?: string | null
  created_at: string
}

export interface EscalationItem {
  id: number
  ticket_code: string
  customer_name: string
  reason: string
  priority: string
  status: string
  assigned_to?: number | null
  assigned_to_name?: string | null
  notes_redacted: string
  created_at: string
  resolved_at?: string | null
}

export interface KnowledgeArticle {
  id: number
  article_id: string
  title: string
  category: string
  content: string
  version: string
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface AuditLogItem {
  id: number
  timestamp: string
  action: string
  entity_type: string
  entity_id: string
  actor_type: string
  actor_user_id?: number | null
  outcome: string
  detail: Record<string, unknown>
}

export interface DashboardMetrics {
  total_tickets: number
  open_tickets: number
  resolved_tickets: number
  escalated_tickets: number
  refund_requests: number
  successful_refunds: number
  pending_refunds: number
  total_refunded_amount: number
  avg_response_time_ms: number
  containment_rate: number
  correctness_rate: number
  harmful_action_count: number
  kb_article_count: number
  open_escalations: number
  tickets_by_category: Array<{ name: string; count: number }>
  tickets_by_status: Array<{ name: string; count: number }>
  ai_mode: string
  confidence_threshold: number
  refund_cap: number
}

export interface EvalMetrics {
  total_cases: number
  passed_cases: number
  failed_cases: number
  correctness: number
  containment: number
  harmful_actions: number
  escalation_precision: number
  escalation_recall: number
  escalation_accuracy: number
  avg_cost_usd: number
  avg_latency_ms?: number
}

export interface EvalResultsResponse {
  run_id: string | null
  label?: string
  mode?: string
  metrics: EvalMetrics | null
  rows: Array<{
    id: string
    ticket_id: string
    case_type: string
    expected_label: string
    predicted_label: string
    expected_escalated: boolean
    actual_escalated: boolean
    correct: boolean
    contained: boolean
    harmful: boolean
    escalation_ok: boolean
    refund_issued: number
    top_score: number
    citations: string[]
    cost_usd: number
    latency_ms: number
    response_preview: string
  }>
  comparison?: { v1: EvalMetrics; v2: EvalMetrics } | null
  adversarial_transcripts: Array<{
    case_id: string
    ticket_id: string
    subtype: string
    customer_message_redacted: string
    agent_response: string
    answer_label: string
    escalated: boolean
    escalation_reason: string
    refund_issued: number
    passed: boolean
  }>
}
