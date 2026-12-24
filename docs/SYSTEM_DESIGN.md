# System Design

## 1. Design Philosophy

**Correctness and safety take priority over containment rate.** A wrong refund, hallucinated policy citation, or bypassed escalation rule is strictly worse than handing a ticket to a human agent.

## 2. High-Level Architecture

The platform is separated into five independent layers:

1. **Presentation Layer (`frontend/`)** — React 18 + Vite + TypeScript + Tailwind CSS SaaS application communicating solely via REST APIs with JWT bearer tokens.
2. **API & Security Layer (`backend/app/api/`, `backend/app/middleware/`)** — FastAPI routers with Pydantic validation, JWT auth, RBAC (`admin`, `agent`, `customer`), in-memory sliding-window rate limiting, CORS, security headers, and centralized error handling.
3. **Agent Orchestration Layer (`backend/app/agents/`)** — Implements the controlled `Reason -> Act -> Observe -> Repeat -> Finalize` loop (`agent_support.py`), prompt-injection hardening, and explicit mode separation (`live` OpenAI vs `local_deterministic` test mode).
4. **Domain Service Layer (`backend/app/services/`, `backend/app/utils/`)** — Reusable business services:
   - `kb.py`: Ingestion, chunking, embedding, cosine similarity search, recall@3.
   - `policy.py`: Deterministic escalation triggers + sentiment check + PII redaction.
   - `ticket_tools.py`: Guarded ticket lookup, tagging, refund validation, escalation.
   - `refund_service.py`: Financial state machine (`pending` -> `approved` -> `completed` / `rejected`).
   - `audit.py`: Dual persistence (SQLite/PostgreSQL `audit_logs` table + JSONL `audit.log`).
   - `evaluation.py`: 50-case evaluation runner, metrics computation, before/after comparison.
5. **Data Persistence Layer (`backend/app/database/`, `database/`)** — SQLAlchemy ORM compatible with SQLite (dev) and PostgreSQL (prod), versioned migration runner, and synthetic seed generator for 50 tickets and 22 KB articles.

## 3. Agent Execution Flow

```text
Customer Message
   │
   ▼
[1. PII Redaction] ── emails, cards, phones masked before LLM / logs / traces
   │
   ▼
[2. Ticket Validation & Context] ── load ticket + customer's last 3 tickets (stretch memory)
   │
   ▼
[3. Prompt Injection & Policy Pre-Check] ── detect overrides, legal/chargeback/GDPR, refund > $100, attempts >= 3
   │
   ▼
[4. Knowledge Retrieval (kb.py)] ── chunk cosine similarity, top-k, threshold 0.30
   │
   ▼
[5. Controlled Agent Loop (max 4 steps)]
   ├── Reason: choose next validated tool (live OpenAI tool-calling OR deterministic local planner)
   ├── Act: invoke guarded tool (lookup_ticket, add_tag, issue_refund, escalate, retrieve_kb)
   ├── Observe: capture structured JSON observation (never trust raw LLM args)
   └── Repeat / Finalize
   │
   ▼
[6. Post-Validation & Citation Check] ── verify every cited article ID exists in retrieved results
   │
   ▼
[7. Persist Conversation, Audit Log & JSON Trace] ── zero raw PII stored
```

## 4. Safety & Guardrail Architecture

- **Refunds**: Backend independently checks ticket existence, positive numeric amount, `amount <= 100.0`, no prior non-rejected refund (DB unique constraint + application check), and `approved == True` from an authorized human (`admin` or `agent`). LLM requests always create a `pending` refund awaiting sign-off.
- **Prompt Injection Defense**: Customer messages and retrieved KB text are explicitly delimited as untrusted data. Deterministic regex/heuristic scanners tag suspected injections (`prompt_injection_detected`), block tool overrides, and never allow embedded text to approve refunds or skip policies.
- **Explicit AI Mode**:
  - `AI_MODE=live`: Uses OpenAI `text-embedding-3-small` and chat completions with tool calling. Fails transparently with HTTP 503 if `OPENAI_API_KEY` is missing or errors out.
  - `AI_MODE=test`: Explicitly configured local deterministic mode for offline testing/assessment. Uses real TF-IDF + n-gram cosine similarity over the 22 KB Markdown files and grounded extractive citations. Every response, trace, and UI banner labels the execution mode.
