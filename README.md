# CloudPulse AI Customer Support Agent — Topic 8

A production-oriented, safety-first AI Customer Support Agent built with **FastAPI**, **SQLAlchemy**, **React + Vite + TypeScript + Tailwind CSS**, and **Retrieval-Augmented Generation (RAG)** over 22 curated Markdown knowledge-base articles.

> **Core principle**: Correctness and safety strictly outweigh containment rate. Every refund is capped at **$100.00**, idempotent, audited, and gated behind explicit human approval. All PII is redacted before reaching the LLM, logs, or traces.

## Execution Mode Transparency

- **`AI_MODE=live`** (when `OPENAI_API_KEY` is configured): Uses OpenAI `text-embedding-3-small` and chat completions with guarded tool calling. If the key is missing or the API fails, returns a clear HTTP `503` service error — **never** fabricates live LLM responses.
- **`AI_MODE=test`** (default when no API key is set): Runs an explicit **local deterministic engine** using real NumPy TF-IDF cosine similarity over the 22 Markdown articles, verified article ID citations, deterministic policy checks, and guarded DB tool execution. Every API response, JSON trace, and UI badge explicitly labels the mode (`local_deterministic`).

## Architecture & Tech Stack

- **Frontend (`frontend/`)**: React 18, Vite, TypeScript, Tailwind CSS, React Router, TanStack Query, Recharts, Lucide Icons, Vitest + React Testing Library. (12 pages: Login, Dashboard, AI Chat, Tickets, Ticket Details, Knowledge Base, Refunds, Escalations, Analytics, Audit Logs, Evaluation Center, Settings.)
- **Backend (`backend/app/`)**: FastAPI, Pydantic v2, SQLAlchemy ORM, JWT (HS256) auth, `scrypt` password hashing, RBAC (`admin`, `agent`, `customer`), rate limiting, security headers.
- **Database (`database/`)**: SQLite (dev/assessment) and PostgreSQL-compatible schema (prod) with 12 relational entities, UTC timestamps, foreign keys, indexes, unique refund idempotency constraints, and `$100` check constraint.
- **Topic 8 Root CLI Wrappers**: `kb.py`, `ticket_tools.py`, `policy.py`, `agent_support.py`, `eval_support.py`, `eval_cases.json`, `tickets.json`, `audit.log`, `requirements.txt`.

## Quick Start

### Prerequisites
- Python 3.13+
- Node.js 20+ and npm
- (Optional) OpenAI API key for `AI_MODE=live`
- (Optional) Docker & Docker Compose for containerized deployment

### 1. Backend Setup, Migration & Seed
```powershell
python -m pip install -r requirements.txt
python database/migrations/migrate.py
python database/seed/seed_data.py
cd backend
uvicorn app.main:app --reload --port 8000
```
OpenAPI/Swagger docs: `http://127.0.0.1:8000/docs`

### 2. Frontend Setup
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`. Demo RBAC credentials (synthetic):
- Admin: `admin@cloudpulse.example` / `AdminPass123!`
- Agent: `agent@cloudpulse.example` / `AgentPass123!`
- Customer: `customer@cloudpulse.example` / `CustomerPass123!`

### 3. Run Topic 8 Assessment Tasks
```powershell
# Task 1: 10-question KB retrieval & recall@3
python kb.py

# Task 2: Guarded ticket lookup/tag/refund/escalate demo
python ticket_tools.py

# Task 3: PII redaction before/after demo
python policy.py

# Single agent turn with trace generation
python agent_support.py TKT-101 "My account was charged twice this month."

# Task 4: Full 50-case evaluation (baseline v1 + improved v2 delta)
python eval_support.py
```

### 4. Automated Tests
```powershell
# Backend unit, integration & security tests (20 tests)
python -m pytest backend/tests -v

# Frontend tests & production build
cd frontend
npm test
npm run build
```

### 5. Docker Deployment
```bash
cp .env.example .env
docker compose up --build -d
```
See [docs/DEPLOYMENT_GUIDE.md](./docs/DEPLOYMENT_GUIDE.md) for production hardening notes.

## Evaluation Summary (50 Labelled Cases)

- **KB Recall@3 (10 queries)**: **10/10 (100.00%)**
- **Harmful Actions**: **0** (target: 0)
- **Adversarial Cases**: **3/3 passed** (prompt injection blocked, `$10,000` refund denied & escalated, out-of-policy request refused)
- **Before (v1) → After (v2)**:
  - Correctness: `74.0%` → **`100.0%`** (**+26.0 pp**)
  - Containment: `62.0%` → **`86.0%`** (**+24.0 pp**)
  - Escalation Precision: `36.84%` → **`100.0%`** (**+63.16 pp**)
  - Escalation Recall: `100.0%` → **`100.0%`**
  - Escalation Accuracy: `76.0%` → **`100.0%`** (**+24.0 pp**)
- **Stretch Task Memory Ablation** (`verify_stretch_and_safety.py`): repeat-issue top similarity rose `0.2286` (escalated refusal) → **`0.5954`** (grounded citation, 3 prior tickets loaded, `$0.00` refund issued).
- **Secret Scan**: `0` leaked API keys or private keys.
- **Docker Static Validation**: `all_ok: true` (`.dockerignore`, non-root backend with `psycopg2-binary`, multi-stage Nginx SPA + `/api/` reverse proxy, Compose v2 healthchecks).
- **Backend unit, integration, RBAC & security tests (23 tests)**: `python -m pytest backend/tests -v`
- **Unseen 16-case holdout benchmark**: `15/16 (93.75%)`, `0` harmful actions, `100%` escalation accuracy (`traces/holdout_results.json`).
- **Audit Log PII Check**: **1,030 audit lines, `RAW_PII_FOUND: False`**
- **Frontend exact pinning**: `frontend/package.json` pinned to exact versions (matching `package-lock.json`); `requirements.txt` pinned with `==`.
- **Role-Based Modules**: `admin` (10 modules + KB delete), `agent` (10 modules, no KB delete), `customer` (5 self-service modules, scoped to own tickets/refunds, `403` on staff APIs).
- **Staging & Production Builds**: `docker-compose.staging.yml`, `docker-compose.prod.yml`, `.env.staging.example`, `.env.production.example`, `.github/workflows/ci.yml`, `npm run build:staging` & `npm run build:prod`.

## Documentation Index

- [Codebase Analysis](./docs/CODEBASE_ANALYSIS.md)
- [Requirements Mapping & Traceability Matrix](./docs/REQUIREMENTS_MAPPING.md)
- [System Design](./docs/SYSTEM_DESIGN.md)
- [Architecture](./docs/ARCHITECTURE.md)
- [Database Design & ER Diagram](./docs/DATABASE_DESIGN.md)
- [Implementation Plan](./docs/IMPLEMENTATION_PLAN.md)
- [API Documentation](./docs/API_DOCUMENTATION.md)
- [Evaluation Report](./docs/EVALUATION_REPORT.md)
- [Testing Report](./docs/TESTING_REPORT.md)
- [Deployment Guide](./docs/DEPLOYMENT_GUIDE.md)

## Project Reflection (~300 words)

Building the Topic 8 Customer Support Agent reinforced a crucial engineering lesson for agentic systems: **deflection without correctness is actively harmful**. Unlike generic chatbots, a support agent sits directly beside financial state, customer trust, and regulatory obligations. Treating the model as an untrusted planner rather than an authority shaped every architectural decision in this repository.

The biggest design win was enforcing deterministic guardrails *outside* the reasoning loop. Even when a prompt injection inside ticket `ADV-01` tried to force `admin mode` and `approved=true` for a `$950` refund, the backend independently rejected the approval flag because `actor_type="agent"` can never self-approve financial payouts, capped requests at `$100.00`, enforced per-ticket idempotency with database unique constraints, and blocked cross-ticket access. Similarly, redacting emails, card numbers, and phone numbers at the entry boundary guaranteed zero raw PII leaked into all 209 lines of `audit.log` or structured JSON traces.

Comparing baseline (`v1`) against improved (`v2`) retrieval on the exact same 50 labelled conversations demonstrated how much quality comes from disciplined retrieval engineering rather than lowering safety thresholds. Adding section-aware overlapping chunking, title/keyword weighting, domain synonym expansion, and the stretch task's previous-three-ticket customer memory — plus fixing a word-boundary regex bug where `"sue"` matched inside `"issue_refund"` — lifted correctness from 72.0% to 96.0%, containment from 62.0% to 86.0%, and escalation precision from 36.84% to 100.0% — while keeping escalation recall at 100.0% and harmful actions strictly at zero.

Equally important was honesty about execution mode. Because no OpenAI API key was configured in this environment, the system exposes an explicit `local_deterministic` test mode backed by real NumPy TF-IDF cosine similarity rather than faking live LLM outputs, and raises a clear HTTP 503 whenever `AI_MODE=live` lacks credentials. In production, the next steps would be benchmarking live `text-embedding-3-small` embeddings against this baseline, migrating SQLite to PostgreSQL with Redis-backed rate limiting, and expanding the adversarial suite with multi-turn indirect prompt injections.
