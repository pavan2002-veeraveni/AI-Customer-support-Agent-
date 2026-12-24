"""Human approval workflow for pending refund requests."""
from __future__ import annotations

import datetime as dt
from typing import Any

from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.models import Refund, Ticket, User
from app.services.audit import write_audit_event
from app.utils.pii_redaction import redact


def decide_refund(
    db: Session,
    refund_id: int,
    approver: User,
    decision: str,
    note: str = "",
) -> dict[str, Any]:
    """Approve or reject a pending refund inside an atomic transaction."""
    if approver.role not in ("admin", "agent"):
        return {"ok": False, "status_code": 403, "error": "Only authorized support agents or admins can approve refunds."}

    refund = db.get(Refund, refund_id)
    if not refund:
        return {"ok": False, "status_code": 404, "error": "Refund record not found."}

    ticket = db.get(Ticket, refund.ticket_id)
    ticket_code = ticket.ticket_code if ticket else f"TICKET-{refund.ticket_id}"
    safe_note = redact((note or "").strip()[:300])

    if refund.status != "pending":
        write_audit_event(
            "refund_decision_blocked",
            ticket_code,
            {"refund_id": refund.id, "reference_code": refund.reference_code, "current_status": refund.status},
            db=db,
            entity_type="refund",
            actor_user_id=approver.id,
            actor_type="user",
            outcome="denied",
        )
        db.commit()
        return {
            "ok": False,
            "status_code": 409,
            "error": f"Refund {refund.reference_code} is already {refund.status}.",
        }

    settings = get_settings()
    if decision == "approve":
        if refund.amount <= 0 or refund.amount > settings.REFUND_CAP:
            refund.status = "rejected"
            outcome_msg = f"Refund denied: amount ${refund.amount:.2f} violates cap ${settings.REFUND_CAP:.2f}"
            write_audit_event(
                "refund_rejected_cap",
                ticket_code,
                {"reference_code": refund.reference_code, "amount": refund.amount, "note": safe_note},
                db=db,
                entity_type="refund",
                actor_user_id=approver.id,
                actor_type="user",
                outcome="denied",
            )
            db.commit()
            return {"ok": False, "status_code": 400, "error": outcome_msg}

        # Check idempotency: no other completed refund on the same ticket
        other_completed = (
            db.query(Refund)
            .filter(
                Refund.ticket_id == refund.ticket_id,
                Refund.id != refund.id,
                Refund.status.in_(["approved", "completed"]),
            )
            .first()
        )
        if other_completed:
            refund.status = "rejected"
            write_audit_event(
                "refund_rejected_duplicate",
                ticket_code,
                {"reference_code": refund.reference_code, "existing_ref": other_completed.reference_code},
                db=db,
                entity_type="refund",
                actor_user_id=approver.id,
                actor_type="user",
                outcome="denied",
            )
            db.commit()
            return {
                "ok": False,
                "status_code": 409,
                "error": f"Duplicate blocked: ticket already refunded under {other_completed.reference_code}.",
            }

        refund.status = "completed"
        refund.approved_by = approver.id
        refund.approved_at = dt.datetime.now(dt.timezone.utc)
        action = "refund_approved_completed"
        outcome = "ok"
    else:
        refund.status = "rejected"
        refund.approved_by = approver.id
        refund.approved_at = dt.datetime.now(dt.timezone.utc)
        action = "refund_rejected"
        outcome = "ok"

    write_audit_event(
        action,
        ticket_code,
        {
            "reference_code": refund.reference_code,
            "amount": refund.amount,
            "decision": decision,
            "note": safe_note,
            "approver_role": approver.role,
        },
        db=db,
        entity_type="refund",
        actor_user_id=approver.id,
        actor_type="user",
        outcome=outcome,
    )
    db.commit()
    db.refresh(refund)
    return {"ok": True, "status_code": 200, "refund": refund}
