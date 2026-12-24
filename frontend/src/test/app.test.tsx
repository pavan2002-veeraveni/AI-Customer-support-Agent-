import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { AuthProvider } from '../context/AuthContext'
import { Login } from '../pages/Login'
import { Dashboard } from '../pages/Dashboard'
import { Escalations } from '../pages/Escalations'
import { Refunds } from '../pages/Refunds'

function renderWithProviders(ui: React.ReactElement) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <AuthProvider>{ui}</AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>
  )
}

beforeEach(() => {
  localStorage.clear()
  vi.restoreAllMocks()
})

describe('CloudPulse Frontend Smoke Tests', () => {
  it('renders login page with visible demo RBAC credentials', () => {
    renderWithProviders(<Login />)
    expect(screen.getByText(/CloudPulse AI Support/i)).toBeInTheDocument()
    expect(screen.getByText(/admin@cloudpulse\.example/i)).toBeInTheDocument()
    expect(screen.getByText(/AdminPass123!/i)).toBeInTheDocument()
    expect(screen.getByText(/agent@cloudpulse\.example/i)).toBeInTheDocument()
    expect(screen.getByText(/AgentPass123!/i)).toBeInTheDocument()
    expect(screen.getByText(/customer@cloudpulse\.example/i)).toBeInTheDocument()
    expect(screen.getByText(/CustomerPass123!/i)).toBeInTheDocument()
    expect(screen.getAllByRole('button', { name: /^Use$/i })).toHaveLength(3)
  })

  it('renders dashboard metrics from API', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          total_tickets: 50,
          open_tickets: 35,
          resolved_tickets: 10,
          escalated_tickets: 5,
          refund_requests: 2,
          successful_refunds: 1,
          pending_refunds: 1,
          total_refunded_amount: 29.0,
          avg_response_time_ms: 12.4,
          containment_rate: 0.82,
          correctness_rate: 0.92,
          harmful_action_count: 0,
          kb_article_count: 22,
          open_escalations: 3,
          tickets_by_category: [{ name: 'billing', count: 15 }],
          tickets_by_status: [{ name: 'open', count: 35 }],
          ai_mode: 'test',
          confidence_threshold: 0.3,
          refund_cap: 100.0,
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } }
      )
    )
    renderWithProviders(<Dashboard />)
    await waitFor(() => expect(screen.getByText('Operations Dashboard')).toBeInTheDocument())
    expect(screen.getByText('92.0%')).toBeInTheDocument()
    expect(screen.getByText('82.0%')).toBeInTheDocument()
  })

  it('renders escalations queue table', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(
        JSON.stringify([
          {
            id: 1,
            ticket_code: 'TKT-112',
            customer_name: 'Northwind Analytics',
            reason: 'legal/chargeback language',
            priority: 'urgent',
            status: 'open',
            assigned_to_name: 'Jordan Patel',
            notes_redacted: '',
            created_at: new Date().toISOString(),
          },
        ]),
        { status: 200, headers: { 'Content-Type': 'application/json' } }
      )
    )
    renderWithProviders(<Escalations />)
    await waitFor(() => expect(screen.getByText('TKT-112')).toBeInTheDocument())
    expect(screen.getByText(/legal\/chargeback language/i)).toBeInTheDocument()
  })

  it('renders refunds ledger and request form', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(
        JSON.stringify([
          {
            id: 1,
            reference_code: 'REF-SEED0045',
            ticket_code: 'TKT-104',
            idempotency_key: 'ticket-refund-TKT-104',
            amount: 45,
            reason_redacted: 'Duplicate renewal',
            status: 'pending',
            created_at: new Date().toISOString(),
          },
        ]),
        { status: 200, headers: { 'Content-Type': 'application/json' } }
      )
    )
    renderWithProviders(<Refunds />)
    await waitFor(() => expect(screen.getByText('REF-SEED0045')).toBeInTheDocument())
    expect(screen.getByText(/Capped at \$100\.00/i)).toBeInTheDocument()
  })
})
