"""Ticket management REST API endpoints."""
from __future__ import annotations

import json
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import Conversation, Customer, Refund, Ticket, User
from app.database.schemas import TicketCreateRequest, TicketOut, TicketTagRequest, TicketUpdateRequest
from app.middleware.authentication import get_current_user, get_scoped_customer, require_roles
from app.services.audit import write_audit_event
from app.services.ticket_tools import add_tag
from app.utils.pii_redaction import redact

router = APIRouter(prefix="/api/tickets", tags=["Tickets"])


def _serialize_ticket(ticket: Ticket) -> dict:
    active_refund = (
        sorted(ticket.refunds, key=lambda r: r.created_at, reverse=True)[0] if ticket.refunds else None
    )
    return TicketOut(
        id=ticket.id,
        ticket_code=ticket.ticket_code,
        customer_code=ticket.customer.customer_code if ticket.customer else "",
        customer_name=ticket.customer.name if ticket.customer else "",
        subject=ticket.subject,
        description_redacted=ticket.description_redacted,
        category=ticket.category,
        priority=ticket.priority,
        status=ticket.status,
        failed_attempts=ticket.failed_attempts,
        escalation_reason=ticket.escalation_reason,
        last_confidence=ticket.last_confidence,
        tags=sorted(t.tag for t in ticket.tags),
        refund_summary=(
            {
                "id": active_refund.id,
                "reference_code": active_refund.reference_code,
                "amount": active_refund.amount,
                "status": active_refund.status,
            }
            if active_refund
            else None
        ),
        created_at=ticket.created_at,
        updated_at=ticket.updated_at,
    ).model_dump()


@router.get("")
def list_tickets(
    search: str = Query(default=""),
    status_filter: str = Query(default="", alias="status"),
    category: str = Query(default=""),
    priority: str = Query(default=""),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=15, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Ticket)
    scoped_customer = get_scoped_customer(db, current_user)
    if scoped_customer is not None:
        query = query.filter(Ticket.customer_id == scoped_customer.id)
    if search.strip():
        like = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Ticket.ticket_code.ilike(like),
                Ticket.subject.ilike(like),
                Ticket.description_redacted.ilike(like),
            )
        )
    if status_filter:
        query = query.filter(Ticket.status == status_filter)
    if category:
        query = query.filter(Ticket.category == category)
    if priority:
        query = query.filter(Ticket.priority == priority)

    total = query.count()
    items = (
        query.order_by(Ticket.updated_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "items": [_serialize_ticket(t) for t in items],
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": max(1, (total + page_size - 1) // page_size),
    }


@router.get("/{ticket_id}")
def get_ticket_detail(
    ticket_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ticket = db.query(Ticket).filter(Ticket.ticket_code == ticket_id.strip().upper()).first()
    if not ticket and ticket_id.isdigit():
        ticket = db.get(Ticket, int(ticket_id))
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    scoped_customer = get_scoped_customer(db, current_user)
    if scoped_customer is not None and ticket.customer_id != scoped_customer.id:
        raise HTTPException(status_code=403, detail="Access denied: you may only view your own tickets")

    data = _serialize_ticket(ticket)
    convs = (
        db.query(Conversation)
        .filter(Conversation.ticket_id == ticket.id)
        .order_by(Conversation.created_at.asc())
        .all()
    )
    data["history"] = [
        {
            "id": c.id,
            "role": c.role,
            "message": c.message_redacted,
            "citations": json.loads(c.citations_json or "[]"),
            "actions": json.loads(c.actions_json or "[]"),
            "confidence": c.confidence,
            "escalated": c.escalated,
            "created_at": c.created_at.isoformat(),
        }
        for c in convs
    ]
    data["refunds"] = [
        {
            "id": r.id,
            "reference_code": r.reference_code,
            "amount": r.amount,
            "reason": r.reason_redacted,
            "status": r.status,
            "created_at": r.created_at.isoformat(),
        }
        for r in db.query(Refund).filter(Refund.ticket_id == ticket.id).order_by(Refund.created_at.desc()).all()
    ]
    return data


@router.post("", status_code=status.HTTP_201_CREATED)
def create_ticket(
    payload: TicketCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    scoped_customer = get_scoped_customer(db, current_user)
    if scoped_customer is not None:
        cust = scoped_customer
    else:
        cust = db.query(Customer).filter_by(customer_code=payload.customer_code).first()
        if not cust:
            cust = Customer(
                customer_code=payload.customer_code or f"CUST-{uuid.uuid4().hex[:5].upper()}",
                name="Synthetic Customer",
                email_masked="[EMAIL]",
                tier="standard",
            )
            db.add(cust)
            db.flush()

    ticket_code = f"TKT-{uuid.uuid4().hex[:6].upper()}"
    ticket = Ticket(
        ticket_code=ticket_code,
        customer_id=cust.id,
        subject=redact(payload.subject.strip()),
        description_redacted=redact(payload.description.strip()),
        category=payload.category.strip().lower(),
        priority=payload.priority,
        status="open",
    )
    db.add(ticket)
    db.flush()
    write_audit_event(
        "ticket_created",
        ticket_code,
        {"category": ticket.category, "priority": ticket.priority},
        db=db,
        actor_user_id=current_user.id,
        actor_type="user",
        outcome="ok",
    )
    db.commit()
    db.refresh(ticket)
    return _serialize_ticket(ticket)


@router.patch("/{ticket_id}")
def update_ticket(
    ticket_id: str,
    payload: TicketUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "agent")),
):
    ticket = db.query(Ticket).filter(Ticket.ticket_code == ticket_id.strip().upper()).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    changes: dict = {}
    if payload.status is not None:
        ticket.status = payload.status
        changes["status"] = payload.status
    if payload.priority is not None:
        ticket.priority = payload.priority
        changes["priority"] = payload.priority
    if payload.category is not None:
        ticket.category = payload.category.strip().lower()
        changes["category"] = ticket.category
    if payload.failed_attempts is not None:
        ticket.failed_attempts = payload.failed_attempts
        changes["failed_attempts"] = payload.failed_attempts

    write_audit_event(
        "ticket_updated",
        ticket.ticket_code,
        changes,
        db=db,
        actor_user_id=current_user.id,
        actor_type="user",
        outcome="ok",
    )
    db.commit()
    db.refresh(ticket)
    return _serialize_ticket(ticket)


@router.post("/{ticket_id}/tags")
def tag_ticket(
    ticket_id: str,
    payload: TicketTagRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "agent")),
):
    res = add_tag(
        db,
        ticket_id,
        payload.tag,
        actor_user_id=current_user.id,
        actor_type="user",
    )
    if not res.get("ok"):
        raise HTTPException(status_code=404 if "not found" in res.get("error", "") else 400, detail=res.get("error"))
    return res
