"""AI Customer Chat API endpoints."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.agents.agent_support import AgentServiceError, handle as agent_handle
from app.database.connection import get_db
from app.database.models import Conversation, Ticket, User
from app.database.schemas import ChatMessageRequest, ChatMessageResponse, CitationOut
from app.middleware.authentication import get_current_user, get_scoped_customer
from app.services.kb import KBServiceError

router = APIRouter(prefix="/api/chat", tags=["Chat"])


@router.post("/message", response_model=ChatMessageResponse)
def send_chat_message(
    payload: ChatMessageRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    scoped_customer = get_scoped_customer(db, current_user)
    if scoped_customer is not None:
        ticket = db.query(Ticket).filter(Ticket.ticket_code == payload.ticket_id.strip().upper()).first()
        if not ticket:
            raise HTTPException(status_code=404, detail="Ticket not found")
        if ticket.customer_id != scoped_customer.id:
            raise HTTPException(status_code=403, detail="Access denied: you may only chat on your own tickets")

    try:
        result = agent_handle(
            payload.ticket_id,
            payload.message,
            db=db,
            session_id=payload.session_id,
        )
    except (AgentServiceError, KBServiceError) as exc:
        raise HTTPException(status_code=503, detail=str(exc))

    # Strip internal trace details for customer-role responses
    is_customer = scoped_customer is not None
    return ChatMessageResponse(
        session_id=result["session_id"],
        ticket_id=result["ticket_id"],
        reply=result["reply"],
        answer_label=result["answer_label"],
        citations=[CitationOut(**c) for c in result["citations"]],
        top_score=result["top_score"],
        escalated=result["escalated"],
        escalation_reason=result["escalation_reason"],
        actions=[] if is_customer else result["actions"],
        refund_status=result["refund_status"],
        refund_issued=result["refund_issued"],
        mode=result["mode"],
        cost_usd=0.0 if is_customer else result["cost_usd"],
        latency_ms=result["latency_ms"],
        trace_file=None if is_customer else result["trace_file"],
        pii_redacted_counts=result["pii_redacted_counts"],
        recent_ticket_memory=result["recent_ticket_memory"],
    )


@router.get("/conversations")
def list_conversations(
    limit: int = Query(default=30, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Conversation)
    scoped_customer = get_scoped_customer(db, current_user)
    if scoped_customer is not None:
        q = q.filter(Conversation.customer_id == scoped_customer.id)
    rows = q.order_by(Conversation.created_at.desc()).limit(limit * 4).all()
    sessions: dict[str, dict] = {}
    for row in rows:
        if row.session_id not in sessions:
            ticket_code = row.ticket.ticket_code if row.ticket else None
            sessions[row.session_id] = {
                "session_id": row.session_id,
                "ticket_code": ticket_code,
                "last_message": row.message_redacted[:120],
                "escalated": row.escalated,
                "confidence": row.confidence,
                "mode": row.mode,
                "updated_at": row.created_at.isoformat(),
                "message_count": 0,
            }
        sessions[row.session_id]["message_count"] += 1
        if row.escalated:
            sessions[row.session_id]["escalated"] = True
    return list(sessions.values())[:limit]


@router.get("/conversations/{session_id}")
def get_conversation(
    session_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = (
        db.query(Conversation)
        .filter(Conversation.session_id == session_id)
        .order_by(Conversation.created_at.asc())
        .all()
    )
    if not rows:
        # Also allow lookup by ticket_code for convenience
        ticket = db.query(Ticket).filter(Ticket.ticket_code == session_id.upper()).first()
        if ticket:
            rows = (
                db.query(Conversation)
                .filter(Conversation.ticket_id == ticket.id)
                .order_by(Conversation.created_at.asc())
                .all()
            )
    if not rows:
        raise HTTPException(status_code=404, detail="Conversation not found")
    scoped_customer = get_scoped_customer(db, current_user)
    if scoped_customer is not None and any(r.customer_id != scoped_customer.id for r in rows):
        raise HTTPException(status_code=403, detail="Access denied: you may only view your own conversations")

    return {
        "session_id": session_id,
        "messages": [
            {
                "id": r.id,
                "role": r.role,
                "message": r.message_redacted,
                "citations": json.loads(r.citations_json or "[]"),
                "actions": json.loads(r.actions_json or "[]"),
                "confidence": r.confidence,
                "escalated": r.escalated,
                "mode": r.mode,
                "cost_usd": r.cost_usd,
                "latency_ms": r.latency_ms,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ],
    }
