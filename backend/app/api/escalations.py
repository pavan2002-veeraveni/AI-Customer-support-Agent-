"""Escalation management API endpoints."""
from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import Escalation, User
from app.database.schemas import EscalationCreateRequest, EscalationOut, EscalationUpdateRequest
from app.middleware.authentication import get_current_user, require_roles
from app.services.audit import write_audit_event
from app.services.ticket_tools import escalate
from app.utils.pii_redaction import redact

router = APIRouter(prefix="/api/escalations", tags=["Escalations"])


def _serialize(e: Escalation) -> dict:
    return EscalationOut(
        id=e.id,
        ticket_code=e.ticket.ticket_code if e.ticket else "",
        customer_name=e.ticket.customer.name if (e.ticket and e.ticket.customer) else "",
        reason=e.reason,
        priority=e.priority,
        status=e.status,
        assigned_to=e.assigned_to,
        assigned_to_name=e.assignee.full_name if e.assignee else None,
        notes_redacted=e.notes_redacted,
        created_at=e.created_at,
        resolved_at=e.resolved_at,
    ).model_dump()


@router.get("")
def list_escalations(
    status_filter: str = Query(default="", alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "agent")),
):
    q = db.query(Escalation)
    if status_filter:
        q = q.filter(Escalation.status == status_filter)
    rows = q.order_by(Escalation.created_at.desc()).all()
    return [_serialize(e) for e in rows]


@router.post("")
def create_escalation(
    payload: EscalationCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    res = escalate(
        db,
        payload.ticket_id,
        payload.reason,
        priority=payload.priority,
        notes=payload.notes,
        actor_user_id=current_user.id,
        actor_type="user",
    )
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("error"))
    return res


@router.patch("/{escalation_id}")
def update_escalation(
    escalation_id: int,
    payload: EscalationUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "agent")),
):
    esc = db.get(Escalation, escalation_id)
    if not esc:
        raise HTTPException(status_code=404, detail="Escalation not found")

    if payload.status is not None:
        esc.status = payload.status
        if payload.status == "resolved":
            esc.resolved_at = dt.datetime.now(dt.timezone.utc)
            if esc.ticket:
                esc.ticket.status = "resolved"
    if payload.priority is not None:
        esc.priority = payload.priority
    if payload.assigned_to is not None:
        esc.assigned_to = payload.assigned_to
    if payload.notes is not None:
        esc.notes_redacted = redact(payload.notes)

    write_audit_event(
        "escalation_updated",
        esc.ticket.ticket_code if esc.ticket else str(esc.id),
        {"escalation_id": esc.id, "status": esc.status, "priority": esc.priority},
        db=db,
        entity_type="escalation",
        actor_user_id=current_user.id,
        actor_type="user",
        outcome="ok",
    )
    db.commit()
    db.refresh(esc)
    return _serialize(esc)
