# Implementation Plan

## Phase Execution Order

| Phase | Scope | Verification Gate |
| --- | --- | --- |
| Phase 1 | Repository inspection & gap analysis (`CODEBASE_ANALYSIS.md`, `REQUIREMENTS_MAPPING.md`) | Verified workspace & installed versions |
| Phase 2 | System architecture & database design (`SYSTEM_DESIGN.md`, `ARCHITECTURE.md`, `DATABASE_DESIGN.md`) | Reviewed ER diagram & data flows |
| Phase 3 | Backend foundation, SQLAlchemy 12-entity schema, migrations, seed data, auth/RBAC/rate-limit middleware | DB initializes & seeds 50 synthetic tickets + 22 KB articles |
| Phase 4 | Knowledge Base (22 Markdown articles) & RAG engine (`kb.py`) with recall@3 & refusal transcript | Retrieval works with scores, citations & threshold 0.30 |
| Phase 5 | Controlled AI support agent (`agent_support.py`), prompt hardening, recent-3-ticket stretch memory | Reason->Act->Observe->Finalize trace emitted |
| Phase 6 | Guarded ticket operations (`ticket_tools.py`) & refund approval service | Unit tests pass for cap, idempotency, approval, tagging, escalation |
| Phase 7 | Escalation policy & PII redaction (`policy.py`, `pii_redaction.py`) | Unit tests prove all triggers fire & zero raw PII in logs |
| Phase 8 | React + Vite + TypeScript + Tailwind + TanStack Query + Recharts frontend (12 pages) | `npm run build` succeeds & Vitest tests pass |
| Phase 9 | Full REST API integration & OpenAPI docs | API integration tests pass against real SQLite DB |
| Phase 10 | 50-case evaluation (`eval_support.py`), adversarial transcripts, measurable improvement & re-run | 0 harmful actions, before/after delta documented |
| Phase 11 | Comprehensive pytest (unit, integration, security) + Vitest frontend tests | All executed & green |
| Phase 12 | Documentation suite (11 docs + README with 300-word reflection) | All docs complete and cross-linked |
| Phase 13 | Dockerfiles, `docker-compose.yml`, `.env.example`, `.gitignore` | Validated configs (Docker runtime absent locally; documented clearly) |
| Phase 14 | Final assessment verification & delivery summary | All Topic 8 checklist items verified |

## Measurable Improvement Plan for Phase 10

- **Baseline run (v1)**: Basic single-query retrieval with title/body weighting off and no query expansion / ticket-history context.
- **Improvement (v2)**: Apply weighted title+keyword+heading chunking, domain synonym expansion for support queries, and customer previous-3-ticket memory (Stretch Task), keeping the strict `0.30` confidence threshold and zero-harmful-action safety gates intact. Re-run all 50 cases and record exact delta.
