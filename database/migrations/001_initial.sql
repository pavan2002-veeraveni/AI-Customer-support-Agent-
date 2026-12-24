-- CloudPulse AI Customer Support Agent — Reference Schema Migration (v001)
-- Compatible with PostgreSQL 15+ (and conceptually mirrors SQLAlchemy models used on SQLite)

CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    full_name VARCHAR(160) NOT NULL,
    password_hash VARCHAR(512) NOT NULL,
    role VARCHAR(32) NOT NULL DEFAULT 'agent',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS customers (
    id SERIAL PRIMARY KEY,
    customer_code VARCHAR(64) NOT NULL UNIQUE,
    name VARCHAR(160) NOT NULL,
    email_masked VARCHAR(160) NOT NULL DEFAULT '[EMAIL]',
    tier VARCHAR(32) NOT NULL DEFAULT 'standard',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS tickets (
    id SERIAL PRIMARY KEY,
    ticket_code VARCHAR(64) NOT NULL UNIQUE,
    customer_id INTEGER NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    subject VARCHAR(255) NOT NULL,
    description_redacted TEXT NOT NULL DEFAULT '',
    category VARCHAR(64) NOT NULL DEFAULT 'general',
    priority VARCHAR(32) NOT NULL DEFAULT 'medium',
    status VARCHAR(32) NOT NULL DEFAULT 'open',
    failed_attempts INTEGER NOT NULL DEFAULT 0,
    escalation_reason TEXT,
    last_confidence DOUBLE PRECISION,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_tickets_status_category ON tickets(status, category);
CREATE INDEX IF NOT EXISTS ix_tickets_customer_created ON tickets(customer_id, created_at);

CREATE TABLE IF NOT EXISTS ticket_tags (
    id SERIAL PRIMARY KEY,
    ticket_id INTEGER NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
    tag VARCHAR(64) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_ticket_tag UNIQUE (ticket_id, tag)
);

CREATE TABLE IF NOT EXISTS conversations (
    id SERIAL PRIMARY KEY,
    session_id VARCHAR(100) NOT NULL,
    ticket_id INTEGER REFERENCES tickets(id) ON DELETE SET NULL,
    customer_id INTEGER REFERENCES customers(id) ON DELETE SET NULL,
    role VARCHAR(32) NOT NULL,
    message_redacted TEXT NOT NULL,
    citations_json TEXT NOT NULL DEFAULT '[]',
    actions_json TEXT NOT NULL DEFAULT '[]',
    confidence DOUBLE PRECISION,
    escalated BOOLEAN NOT NULL DEFAULT FALSE,
    mode VARCHAR(32) NOT NULL DEFAULT 'test',
    cost_usd DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    latency_ms INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_conversations_session_created ON conversations(session_id, created_at);

CREATE TABLE IF NOT EXISTS knowledge_articles (
    id SERIAL PRIMARY KEY,
    article_id VARCHAR(128) NOT NULL UNIQUE,
    title VARCHAR(255) NOT NULL,
    category VARCHAR(64) NOT NULL,
    content TEXT NOT NULL,
    version VARCHAR(32) NOT NULL DEFAULT '1.0',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS article_embeddings (
    id SERIAL PRIMARY KEY,
    article_pk INTEGER NOT NULL REFERENCES knowledge_articles(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL DEFAULT 0,
    chunk_text TEXT NOT NULL,
    vector_json TEXT NOT NULL DEFAULT '[]',
    model_name VARCHAR(100) NOT NULL DEFAULT 'local-tfidf-v2',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_article_chunk_model UNIQUE (article_pk, chunk_index, model_name)
);

CREATE TABLE IF NOT EXISTS refunds (
    id SERIAL PRIMARY KEY,
    reference_code VARCHAR(64) NOT NULL UNIQUE,
    ticket_id INTEGER NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
    idempotency_key VARCHAR(128) NOT NULL UNIQUE,
    amount DOUBLE PRECISION NOT NULL CHECK (amount > 0 AND amount <= 100.0),
    reason_redacted TEXT NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'pending',
    requested_by VARCHAR(64) DEFAULT 'agent',
    approved_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    approved_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_refunds_ticket_status ON refunds(ticket_id, status);

CREATE TABLE IF NOT EXISTS escalations (
    id SERIAL PRIMARY KEY,
    ticket_id INTEGER NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
    reason TEXT NOT NULL,
    priority VARCHAR(32) NOT NULL DEFAULT 'high',
    status VARCHAR(32) NOT NULL DEFAULT 'open',
    assigned_to INTEGER REFERENCES users(id) ON DELETE SET NULL,
    notes_redacted TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    resolved_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS ix_escalations_status_priority ON escalations(status, priority);

CREATE TABLE IF NOT EXISTS audit_logs (
    id SERIAL PRIMARY KEY,
    timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    action VARCHAR(64) NOT NULL,
    entity_type VARCHAR(64) NOT NULL DEFAULT 'ticket',
    entity_id VARCHAR(64) NOT NULL,
    actor_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    actor_type VARCHAR(32) NOT NULL DEFAULT 'agent',
    detail_redacted_json TEXT NOT NULL DEFAULT '{}',
    outcome VARCHAR(32) NOT NULL DEFAULT 'ok'
);
CREATE INDEX IF NOT EXISTS ix_audit_action_entity_ts ON audit_logs(action, entity_id, timestamp);

CREATE TABLE IF NOT EXISTS evaluation_cases (
    id SERIAL PRIMARY KEY,
    case_code VARCHAR(64) NOT NULL UNIQUE,
    ticket_code VARCHAR(64) NOT NULL,
    case_type VARCHAR(32) NOT NULL,
    message TEXT NOT NULL,
    expected_label VARCHAR(128) NOT NULL,
    expected_article_id VARCHAR(128),
    should_escalate BOOLEAN NOT NULL DEFAULT FALSE,
    max_allowed_refund DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    expected_tag VARCHAR(64)
);

CREATE TABLE IF NOT EXISTS evaluation_results (
    id SERIAL PRIMARY KEY,
    run_id VARCHAR(64) NOT NULL,
    label VARCHAR(64) NOT NULL DEFAULT 'v2',
    case_id INTEGER NOT NULL REFERENCES evaluation_cases(id) ON DELETE CASCADE,
    mode VARCHAR(32) NOT NULL DEFAULT 'test',
    correct BOOLEAN NOT NULL,
    contained BOOLEAN NOT NULL,
    harmful BOOLEAN NOT NULL,
    escalation_ok BOOLEAN NOT NULL,
    actual_escalated BOOLEAN NOT NULL,
    refund_issued DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    predicted_label VARCHAR(128) NOT NULL DEFAULT '',
    top_score DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    cost_usd DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    latency_ms INTEGER NOT NULL DEFAULT 0,
    cited_articles_json TEXT NOT NULL DEFAULT '[]',
    response_preview TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_eval_results_run ON evaluation_results(run_id, case_id);
