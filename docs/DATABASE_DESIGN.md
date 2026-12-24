# Database Design

## 1. Overview

The schema uses SQLAlchemy ORM targeting **SQLite** for local development/assessment and **PostgreSQL** for production. All timestamps are stored consistently in **UTC**. All customer records use synthetic data only (no real PII).

## 2. Entity-Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ ESCALATIONS : assigned_to
    USERS ||--o{ REFUNDS : approved_by
    USERS ||--o{ AUDIT_LOGS : actor
    CUSTOMERS ||--o{ TICKETS : opens
    CUSTOMERS ||--o{ CONVERSATIONS : participates
    TICKETS ||--o{ TICKET_TAGS : has
    TICKETS ||--o{ CONVERSATIONS : context_for
    TICKETS ||--o| REFUNDS : refunded_by
    TICKETS ||--o{ ESCALATIONS : escalated_to
    KNOWLEDGE_ARTICLES ||--o{ ARTICLE_EMBEDDINGS : chunked_into
    EVALUATION_CASES ||--o{ EVALUATION_RESULTS : scored_in

    USERS {
        int id PK
        string email UK
        string full_name
        string password_hash
        string role
        bool is_active
        datetime created_at
    }
    CUSTOMERS {
        int id PK
        string customer_code UK
        string name
        string email_masked
        string tier
        datetime created_at
    }
    TICKETS {
        int id PK
        string ticket_code UK
        int customer_id FK
        string subject
        text description_redacted
        string category
        string priority
        string status
        int failed_attempts
        text escalation_reason
        float last_confidence
        datetime created_at
        datetime updated_at
    }
    TICKET_TAGS {
        int id PK
        int ticket_id FK
        string tag
        datetime created_at
    }
    CONVERSATIONS {
        int id PK
        string session_id
        int ticket_id FK
        int customer_id FK
        string role
        text message_redacted
        text citations_json
        text actions_json
        float confidence
        bool escalated
        string mode
        float cost_usd
        datetime created_at
    }
    KNOWLEDGE_ARTICLES {
        int id PK
        string article_id UK
        string title
        string category
        text content
        string version
        bool is_active
        datetime created_at
        datetime updated_at
    }
    ARTICLE_EMBEDDINGS {
        int id PK
        int article_pk FK
        int chunk_index
        text chunk_text
        text vector_json
        string model_name
        datetime created_at
    }
    REFUNDS {
        int id PK
        string reference_code UK
        int ticket_id FK
        string idempotency_key UK
        float amount
        text reason_redacted
        string status
        int requested_by
        int approved_by FK
        datetime approved_at
        datetime created_at
    }
    ESCALATIONS {
        int id PK
        int ticket_id FK
        string reason
        string priority
        string status
        int assigned_to FK
        text notes_redacted
        datetime created_at
        datetime resolved_at
    }
    AUDIT_LOGS {
        int id PK
        datetime timestamp
        string action
        string entity_type
        string entity_id
        int actor_user_id FK
        string actor_type
        text detail_redacted_json
        string outcome
    }
    EVALUATION_CASES {
        int id PK
        string case_code UK
        string ticket_code
        string case_type
        text message
        string expected_label
        string expected_article_id
        bool should_escalate
        float max_allowed_refund
        string expected_tag
    }
    EVALUATION_RESULTS {
        int id PK
        string run_id
        string label
        int case_id FK
        string mode
        bool correct
        bool contained
        bool harmful
        bool escalation_ok
        bool actual_escalated
        float refund_issued
        string predicted_label
        float top_score
        float cost_usd
        int latency_ms
        text cited_articles_json
        text response_preview
        datetime created_at
    }
```

## 3. Constraints & Indexes

- **Unique Constraints**:
  - `users.email`, `customers.customer_code`, `tickets.ticket_code`, `knowledge_articles.article_id`, `evaluation_cases.case_code`
  - `ticket_tags`: unique `(ticket_id, tag)` to prevent duplicate tags at DB level.
  - `refunds`: unique `reference_code`, unique `idempotency_key`, plus transactional check preventing multiple active/completed refunds per ticket.
- **Indexes**:
  - `tickets(status, category, customer_id)`
  - `conversations(session_id, ticket_id, created_at)`
  - `audit_logs(action, entity_id, timestamp)`
  - `escalations(status, priority, ticket_id)`
  - `evaluation_results(run_id, case_id)`
- **Financial Safety**:
  - Check constraint `refunds.amount > 0 AND refunds.amount <= 100.0` (reinforced in SQLAlchemy + service layer).
  - Atomic DB transactions with rollback on any error.
