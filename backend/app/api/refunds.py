"""Refund request & human approval workflow API endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import Refund, Ticket, User
from app.database.schemas import RefundDecisionRequest, RefundOut, RefundRequestCreate
from app.middleware.authentication import get_current_user, get_scoped_customer, require_roles
from app.services.refund_service import decide_refund
from app.services.ticket_tools import issue_refund

router = APIRouter(prefix="/api/refunds", tags=["Refunds"])


def _serialize_refund(r: Refund) -> dict:
    return RefundOut(
        id=r.id,
        reference_code=r.reference_code,
        ticket_code=r.ticket.ticket_code if r.ticket else "",
        idempotency_key=r.idempotency_key,
        amount=r.amount,
        reason_redacted=r.reason_redacted,
        status=r.status,
        requested_by=r.requested_by,
        approved_by_email=r.approver.email if r.approver else None,
        approved_at=r.approved_at,
        created_at=r.created_at,
    ).model_dump()


@router.get("")
def list_refunds(
    status_filter: str = Query(default="", alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Refund)
    scoped_customer = get_scoped_customer(db, current_user)
    if scoped_customer is not None:
        q = q.join(Ticket, Refund.ticket_id == Ticket.id).filter(Ticket.customer_id == scoped_customer.id)
    if status_filter:
        q = q.filter(Refund.status == status_filter)
    rows = q.order_by(Refund.created_at.desc()).all()
    return [_serialize_refund(r) for r in rows]


@router.post("/request")
def request_refund(
    payload: RefundRequestCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    scoped_customer = get_scoped_customer(db, current_user)
    if scoped_customer is not None:
        ticket = db.query(Ticket).filter(Ticket.ticket_code == payload.ticket_id.strip().upper()).first()
        if ticket and ticket.customer_id != scoped_customer.id:
            raise HTTPException(status_code=403, detail="Access denied: you may only request refunds on your own tickets")

    # ALWAYS starts as pending awaiting authorized human sign-off!
    res = issue_refund(
        db,
        payload.ticket_id,
        payload.amount,
        payload.reason,
        approved=False,
        actor_user_id=current_user.id,
        actor_type="user",
        idempotency_key=payload.idempotency_key,
    )
    if not res.get("ok"):
        status_code = 409 if res.get("status") == "idempotent" else (404 if "not found" in res.get("error", "") else 400)
        raise HTTPException(status_code=status_code, detail=res.get("error"))
    return res


@router.post("/{refund_id}/approve")
def approve_or_reject_refund(
    refund_id: int,
    payload: RefundDecisionRequest = RefundDecisionRequest(),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "agent")),
):
    res = decide_refund(db, refund_id, current_user, decision=payload.decision, note=payload.note or "")
    if not res.get("ok"):
        raise HTTPException(status_code=res["status_code"], detail=res["error"])
    return _serialize_refund(res["refund"])
