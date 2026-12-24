# System Architecture

## 1. Component Architecture Diagram

```mermaid
flowchart TB
    subgraph Client["Frontend (React + Vite + TypeScript)"]
        UI["12 SaaS Pages (Tailwind + Charts)"]
        RQ["TanStack Query API Client"]
        AuthCtx["Auth Context (JWT)"]
    end

    subgraph API["Backend API Layer (FastAPI)"]
        MW["Middleware: Rate Limit, Security Headers, CORS, Error Handler"]
        AuthMW["JWT Auth + RBAC"]
        Routers["REST Routers: auth, chat, tickets, refunds, knowledge, escalations, analytics, evaluation, audit"]
    end

    subgraph Agent["Agent Layer"]
        Orch["agent_support.py (Reason -> Act -> Observe -> Repeat -> Finalize)"]
        Prompts["prompts.py (Injection-hardened system prompts)"]
        Tools["tools.py (Validated tool schemas & dispatch)"]
    end

    subgraph Services["Service Layer"]
        KB["kb.py (Chunking, Embeddings, Cosine Search, Recall@3)"]
        Policy["policy.py (Deterministic Escalation + PII Redaction)"]
        TT["ticket_tools.py (Guarded Ticket Actions)"]
        Ref["refund_service.py (Approval Workflow)"]
        Audit["audit.py (DB + audit.log writer)"]
        Eval["evaluation.py (50-case scorer)"]
    end

    subgraph Storage["Persistence Layer"]
        DB[("SQLite / PostgreSQL via SQLAlchemy")]
        KBFiles["backend/kb/*.md (22 articles)"]
        AuditFile["backend/audit/audit.log"]
        TraceFiles["backend/traces/*.json"]
    end

    UI --> RQ --> AuthCtx --> MW --> AuthMW --> Routers
    Routers --> Orch
    Routers --> KB
    Routers --> TT
    Routers --> Ref
    Routers --> Eval
    Routers --> Audit
    Orch --> Prompts
    Orch --> Tools
    Orch --> Policy
    Orch --> KB
    Tools --> TT
    TT --> DB
    TT --> Audit
    KB --> KBFiles
    KB --> DB
    Ref --> DB
    Audit --> DB
    Audit --> AuditFile
    Orch --> TraceFiles
```

## 2. Data Flow Between Major Components

1. **Auth Flow**: User posts credentials to `POST /api/auth/login` -> server verifies `scrypt` password hash -> issues signed HS256 JWT containing `sub`, `role`, and expiry -> frontend stores token in session state and attaches `Authorization: Bearer <token>`.
2. **Chat & Agent Flow**: `POST /api/chat/message` -> PII redacted immediately -> ticket & last 3 customer tickets loaded -> `agent_support.handle()` runs deterministic policy check + KB retrieval + loop -> guarded tools mutate DB inside atomic transactions -> redacted trace written to `backend/traces/` -> redacted audit entries written to DB & `audit.log` -> structured response returned with citations, confidence, action status, mode, and escalation info.
3. **Refund Flow**: Request via agent or `POST /api/refunds/request` validates cap/idempotency/ticket -> stores record with `status='pending'` -> authorized human calls `POST /api/refunds/{id}/approve` -> atomic transaction verifies idempotency, records unique `reference_code`, sets `status='completed'`, updates ticket, logs audit event.
4. **Evaluation Flow**: `eval_support.py` or `POST /api/evaluation/run` runs all 50 cases against isolated test-state or DB copy, computes correctness, containment, harmful actions, escalation precision/recall/accuracy, and cost/ticket, persists to `evaluation_results`, and exports `evaluation_results.json` + `evaluation_report.md`.

## 3. Repository Layout

- `frontend/` — React + Vite + TypeScript SaaS UI and Vitest tests.
- `backend/app/` — Canonical FastAPI app, routers, agent, services, DB models, middleware, utilities, pytest suite.
- `backend/kb/` — 22 curated Markdown knowledge-base articles.
- `backend/data/` — `tickets.json` (50 synthetic tickets) and `eval_cases.json` (50 labelled cases).
- `backend/traces/` — Structured JSON agent traces, 3 adversarial transcripts, and refusal transcript.
- `backend/audit/` — `audit.log` JSONL audit stream (zero raw PII).
- `database/` — Migrations and seed scripts.
- `docs/` — Architecture, design, analysis, API, testing, evaluation, and deployment docs.
- Root-level assessment scripts (`kb.py`, `ticket_tools.py`, `policy.py`, `agent_support.py`, `eval_support.py`, `eval_cases.json`, `tickets.json`, `requirements.txt`) — clean thin wrappers referencing the canonical backend implementation so Topic 8 grading commands work directly from the repo root.
