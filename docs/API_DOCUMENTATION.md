# API Documentation

Interactive OpenAPI/Swagger documentation:
- **Development / Staging**: `/docs`, `/redoc`, `/openapi.json` (enabled)
- **Production (`ENVIRONMENT=production`)**: **Disabled automatically**

All protected endpoints require `Authorization: Bearer <jwt_token>`.

## Role-Based Access Matrix

| Endpoint Group | `admin` | `agent` | `customer` |
| --- | :---: | :---: | :---: |
| `POST /api/auth/login`, `POST /api/auth/register` | Public | Public | Public |
| `GET /api/auth/me`, `GET /api/auth/permissions` | Yes | Yes | Yes |
| `POST /api/chat/message`, `GET /api/chat/conversations*` | All tickets (+ trace/cost) | All tickets (+ trace/cost) | **Own tickets only** (internal trace/cost stripped) |
| `GET /api/tickets`, `GET /api/tickets/{id}`, `POST /api/tickets` | All tickets | All tickets | **Own tickets only** (`403` cross-customer) |
| `PATCH /api/tickets/{id}`, `POST /api/tickets/{id}/tags` | Yes | Yes | `403` |
| `GET /api/refunds`, `POST /api/refunds/request` | All refunds | All refunds | **Own tickets only** (always `pending`) |
| `POST /api/refunds/{id}/approve` | Yes | Yes | `403` |
| `GET /api/escalations`, `PATCH /api/escalations/{id}` | Yes | Yes | `403` |
| `POST /api/escalations` | Yes | Yes | Yes (own ticket escalation request) |
| `GET /api/knowledge`, `POST /api/knowledge/search` | Yes | Yes | Yes (read-only Help Center) |
| `POST /api/knowledge`, `PUT /api/knowledge/{id}` | Yes | Yes | `403` |
| `DELETE /api/knowledge/{id}` | **Yes** | `403` | `403` |
| `GET /api/analytics/dashboard` | Full Ops KPIs | Full Ops KPIs | **Own customer summary** (`scope: "customer"`) |
| `GET /api/analytics/performance` | Yes | Yes | `403` |
| `GET /api/evaluation/results`, `POST /api/evaluation/run` | Yes | Yes | `403` |
| `GET /api/audit-logs`, `GET /api/settings` | Yes | Yes | `403` |

## Endpoints

### Health & Settings
- `GET /health` / `GET /api/health` — Public health check returning `status`, `service`, `version`, `environment`, `ai_mode`, `confidence_threshold`, and `refund_cap`.
- `GET /api/settings` *(admin/agent)* — Non-secret runtime configuration and guardrail thresholds.

### Authentication
- `POST /api/auth/login` — Authenticate and receive HS256 JWT token (`email`, `password`).
- `POST /api/auth/register` — Register a `customer` or `agent` account (`admin` self-registration blocked).
- `GET /api/auth/me` — Return authenticated user profile.
- `GET /api/auth/permissions` — Return authoritative role module list, scoped customer code/name (if `customer`), and capability flags.

### Chat & AI Agent
- `POST /api/chat/message` — Execute full agent loop (`ticket_id`, `message`, optional `session_id`). Returns grounded reply, citations, similarity score, escalation state, PII redaction counts, recent-3-ticket memory, and mode (`live_openai` or `local_deterministic`). Customer responses strip `actions`, `cost_usd`, and `trace_file`.
- `GET /api/chat/conversations` — List recent conversation sessions (scoped to customer for `customer` role).
- `GET /api/chat/conversations/{id}` — Retrieve full redacted message history by session ID or ticket code (`403` if another customer's ticket).

### Tickets
- `GET /api/tickets` — Paginated, searchable, filterable tickets (`search`, `status`, `category`, `priority`, `page`, `page_size`).
- `GET /api/tickets/{id}` — Full ticket detail including conversation history & refunds.
- `POST /api/tickets` — Create a ticket (PII redacted automatically; bound to scoped customer for `customer` role).
- `PATCH /api/tickets/{id}` *(admin/agent)* — Update status, priority, category, or failed attempts.
- `POST /api/tickets/{id}/tags` *(admin/agent)* — Add normalized tag (duplicate-safe, audited).

### Refunds (Capped at $100.00, Idempotent, Human Sign-Off)
- `GET /api/refunds` — List refund ledger (customer-scoped for `customer` role).
- `POST /api/refunds/request` — Queue a `pending` refund request. Rejects negative/invalid amounts (`400`), amounts > `$100` (`400`), cross-customer requests (`403`), and duplicates (`409`).
- `POST /api/refunds/{id}/approve` *(admin/agent)* — Approve (`completed`) or reject (`rejected`) a pending refund inside an atomic DB transaction.

### Escalations
- `GET /api/escalations` *(admin/agent)* — List escalation queue.
- `POST /api/escalations` — Escalate a ticket to the human review queue.
- `PATCH /api/escalations/{id}` *(admin/agent)* — Update escalation status/priority/assignee.

### Knowledge Base
- `GET /api/knowledge` — List active KB articles.
- `POST /api/knowledge` *(admin/agent)* — Create article & re-index RAG vectors.
- `PUT /api/knowledge/{id}` *(admin/agent)* — Update article & re-index RAG vectors.
- `DELETE /api/knowledge/{id}` *(admin)* — Soft-delete article & re-index RAG vectors.
- `POST /api/knowledge/search` — Top-K cosine similarity retrieval with similarity scores.

### Analytics, Evaluation & Audit
- `GET /api/analytics/dashboard` — Live KPIs computed from DB + latest evaluation run (or customer-scoped summary for `customer` role).
- `GET /api/analytics/performance` *(admin/agent)* — Run history & baseline `v1` vs improved `v2` comparison.
- `POST /api/evaluation/run` *(admin/agent)* — Trigger isolated 50-case evaluation.
- `GET /api/evaluation/results` *(admin/agent)* — Return scored 50-case table, metrics, comparison, and 3 adversarial transcripts.
- `GET /api/audit-logs` *(admin/agent)* — Filterable, strictly PII-redacted audit log stream.
