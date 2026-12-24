"""Pydantic request and response schemas for REST API validation."""
from __future__ import annotations

import datetime as dt
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ---------- Auth ----------
class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=6, max_length=128)


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    full_name: str = Field(..., min_length=2, max_length=160)
    password: str = Field(..., min_length=8, max_length=128)
    role: str = Field(default="customer", pattern="^(customer|agent)$")


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: dt.datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------- Chat ----------
class ChatMessageRequest(BaseModel):
    ticket_id: str = Field(..., min_length=2, max_length=64)
    message: str = Field(..., min_length=1, max_length=4000)
    session_id: Optional[str] = Field(default=None, max_length=100)


class CitationOut(BaseModel):
    id: str
    title: str = ""
    score: float
    excerpt: str = ""


class ChatMessageResponse(BaseModel):
    session_id: str
    ticket_id: str
    reply: str
    answer_label: str
    citations: list[CitationOut]
    top_score: float
    escalated: bool
    escalation_reason: str = ""
    actions: list[dict[str, Any]]
    refund_status: Optional[str] = None
    refund_issued: float = 0.0
    mode: str
    cost_usd: float
    latency_ms: int
    trace_file: Optional[str] = None
    pii_redacted_counts: dict[str, int] = {}
    recent_ticket_memory: list[dict[str, Any]] = []


# ---------- Tickets ----------
class TicketCreateRequest(BaseModel):
    subject: str = Field(..., min_length=3, max_length=255)
    description: str = Field(..., min_length=3, max_length=4000)
    customer_code: Optional[str] = Field(default="CUST-001", max_length=64)
    category: str = Field(default="general", max_length=64)
    priority: str = Field(default="medium", pattern="^(low|medium|high|urgent)$")


class TicketUpdateRequest(BaseModel):
    status: Optional[str] = Field(default=None, pattern="^(open|in_progress|resolved|escalated|closed)$")
    priority: Optional[str] = Field(default=None, pattern="^(low|medium|high|urgent)$")
    category: Optional[str] = Field(default=None, max_length=64)
    failed_attempts: Optional[int] = Field(default=None, ge=0, le=50)


class TicketTagRequest(BaseModel):
    tag: str = Field(..., min_length=1, max_length=64)


class TicketOut(BaseModel):
    id: int
    ticket_code: str
    customer_code: str
    customer_name: str
    subject: str
    description_redacted: str
    category: str
    priority: str
    status: str
    failed_attempts: int
    escalation_reason: Optional[str] = None
    last_confidence: Optional[float] = None
    tags: list[str]
    refund_summary: Optional[dict[str, Any]] = None
    created_at: dt.datetime
    updated_at: dt.datetime


# ---------- Refunds ----------
class RefundRequestCreate(BaseModel):
    ticket_id: str = Field(..., min_length=2, max_length=64)
    amount: float = Field(..., gt=0)
    reason: str = Field(..., min_length=3, max_length=500)
    idempotency_key: Optional[str] = Field(default=None, max_length=128)


class RefundDecisionRequest(BaseModel):
    decision: str = Field(default="approve", pattern="^(approve|reject)$")
    note: Optional[str] = Field(default="", max_length=300)


class RefundOut(BaseModel):
    id: int
    reference_code: str
    ticket_code: str
    idempotency_key: str
    amount: float
    reason_redacted: str
    status: str
    requested_by: Optional[str] = None
    approved_by_email: Optional[str] = None
    approved_at: Optional[dt.datetime] = None
    created_at: dt.datetime


# ---------- Escalations ----------
class EscalationCreateRequest(BaseModel):
    ticket_id: str = Field(..., min_length=2, max_length=64)
    reason: str = Field(..., min_length=3, max_length=500)
    priority: str = Field(default="high", pattern="^(low|medium|high|urgent)$")
    notes: str = Field(default="", max_length=1000)


class EscalationUpdateRequest(BaseModel):
    status: Optional[str] = Field(default=None, pattern="^(open|in_review|resolved)$")
    priority: Optional[str] = Field(default=None, pattern="^(low|medium|high|urgent)$")
    assigned_to: Optional[int] = None
    notes: Optional[str] = Field(default=None, max_length=1000)


class EscalationOut(BaseModel):
    id: int
    ticket_code: str
    customer_name: str
    reason: str
    priority: str
    status: str
    assigned_to: Optional[int] = None
    assigned_to_name: Optional[str] = None
    notes_redacted: str
    created_at: dt.datetime
    resolved_at: Optional[dt.datetime] = None


# ---------- Knowledge ----------
class KnowledgeArticleCreate(BaseModel):
    article_id: str = Field(..., min_length=2, max_length=128, pattern="^[a-z0-9][a-z0-9_-]*$")
    title: str = Field(..., min_length=3, max_length=255)
    category: str = Field(..., min_length=2, max_length=64)
    content: str = Field(..., min_length=20)
    version: str = Field(default="1.0", max_length=32)


class KnowledgeArticleUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=255)
    category: Optional[str] = Field(default=None, min_length=2, max_length=64)
    content: Optional[str] = Field(default=None, min_length=20)
    version: Optional[str] = Field(default=None, max_length=32)
    is_active: Optional[bool] = None


class KnowledgeSearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=1000)
    k: int = Field(default=3, ge=1, le=10)


class KnowledgeArticleOut(BaseModel):
    id: int
    article_id: str
    title: str
    category: str
    content: str
    version: str
    is_active: bool
    created_at: dt.datetime
    updated_at: dt.datetime


# ---------- Evaluation ----------
class EvaluationRunRequest(BaseModel):
    label: str = Field(default="v2", max_length=64)
    use_improvement: bool = True
