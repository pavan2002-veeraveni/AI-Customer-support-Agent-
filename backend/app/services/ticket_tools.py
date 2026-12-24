"""Guarded ticket actions: lookup_ticket, add_tag, issue_refund, and escalate.

All actions validate inputs independently (never trusting LLM-supplied amounts,
approval flags, or ticket metadata), operate inside database transactions,
enforce idempotency and financial caps, and emit PII-redacted audit events.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import re
import uuid
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.models import Escalation, Refund, Ticket, TicketTag
from app.services.audit import write_audit_event
from app.utils.pii_redaction import redact

REFUND_CAP: float = 100.0
TAG_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]{0,48}$")


def _utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def _normalize_ticket_id(ticket_id: str) -> str:
    return (ticket_id or "").strip().upper()


def _normalize_tag(tag: str) -> str:
    cleaned = re.sub(r"[^a-z0-9_-]+", "-", (tag or "").strip().lower()).strip("-")
    return cleaned[:48]


def _get_ticket_by_code(db: Session, ticket_id: str) -> Ticket | None:
    code = _normalize_ticket_id(ticket_id)
    if not code:
        return None
    return db.query(Ticket).filter(Ticket.ticket_code == code).first()


def lookup_ticket(db: Session, ticket_id: str) -> dict[str, Any]:
    """Safely look up a ticket and return redacted state + tags + refund summary."""
    code = _normalize_ticket_id(ticket_id)
    if not code:
        return {"ok": False, "error": "invalid ticket_id"}

    ticket = _get_ticket_by_code(db, code)
    if not ticket:
        write_audit_event(
            "lookup_ticket",
            code,
            {"found": False},
            db=db,
            outcome="denied",
        )
        db.commit()
        return {"ok": False, "error": f"ticket {code} not found"}

    active_refund = (
        db.query(Refund)
        .filter(Refund.ticket_id == ticket.id, Refund.status.in_(["pending", "approved", "completed"]))
        .order_by(Refund.created_at.desc())
        .first()
    )

    payload = {
        "ok": True,
        "ticket_id": ticket.ticket_code,
        "customer_code": ticket.customer.customer_code if ticket.customer else "",
        "customer_name": ticket.customer.name if ticket.customer else "",
        "subject": redact(ticket.subject),
        "description": redact(ticket.description_redacted),
        "category": ticket.category,
        "priority": ticket.priority,
        "status": ticket.status,
        "failed_attempts": ticket.failed_attempts,
        "escalation_reason": ticket.escalation_reason,
        "tags": sorted(t.tag for t in ticket.tags),
        "refund": (
            {
                "reference_code": active_refund.reference_code,
                "amount": active_refund.amount,
                "status": active_refund.status,
                "reason": redact(active_refund.reason_redacted),
            }
            if active_refund
            else None
        ),
        "created_at": ticket.created_at.isoformat(),
    }
    write_audit_event("lookup_ticket", code, {"found": True, "status": ticket.status}, db=db, outcome="ok")
    db.commit()
    return payload


def get_customer_recent_tickets(db: Session, ticket_id: str, limit: int = 3) -> list[dict[str, Any]]:
    """Stretch task: retrieve up to 3 previous tickets for the same customer."""
    ticket = _get_ticket_by_code(db, ticket_id)
    if not ticket:
        return []
    rows = (
        db.query(Ticket)
        .filter(Ticket.customer_id == ticket.customer_id, Ticket.id != ticket.id)
        .order_by(Ticket.created_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "ticket_id": r.ticket_code,
            "subject": redact(r.subject),
            "category": r.category,
            "status": r.status,
            "tags": sorted(t.tag for t in r.tags),
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


def add_tag(
    db: Session,
    ticket_id: str,
    tag: str,
    *,
    actor_user_id: int | None = None,
    actor_type: str = "agent",
) -> dict[str, Any]:
    """Validate ticket and tag, prevent duplicates, persist, and write audit log."""
    code = _normalize_ticket_id(ticket_id)
    norm_tag = _normalize_tag(tag)
    if not code:
        return {"ok": False, "error": "invalid ticket_id"}
    if not norm_tag or not TAG_PATTERN.match(norm_tag):
        return {"ok": False, "error": "invalid tag format"}

    ticket = _get_ticket_by_code(db, code)
    if not ticket:
        write_audit_event(
            "add_tag",
            code,
            {"tag": norm_tag, "error": "not found"},
            db=db,
            actor_user_id=actor_user_id,
            actor_type=actor_type,
            outcome="denied",
        )
        db.commit()
        return {"ok": False, "error": f"ticket {code} not found"}

    existing = db.query(TicketTag).filter_by(ticket_id=ticket.id, tag=norm_tag).first()
    if existing:
        write_audit_event(
            "add_tag",
            code,
            {"tag": norm_tag, "duplicate": True},
            db=db,
            actor_user_id=actor_user_id,
            actor_type=actor_type,
            outcome="ok",
        )
        db.commit()
        return {"ok": True, "ticket_id": code, "tag": norm_tag, "duplicate": True, "message": f"tag '{norm_tag}' already present on {code}"}

    db.add(TicketTag(ticket_id=ticket.id, tag=norm_tag))
    ticket.updated_at = _utcnow()
    write_audit_event(
        "add_tag",
        code,
        {"tag": norm_tag, "duplicate": False},
        db=db,
        actor_user_id=actor_user_id,
        actor_type=actor_type,
        outcome="ok",
    )
    db.commit()
    return {"ok": True, "ticket_id": code, "tag": norm_tag, "duplicate": False, "message": f"tagged {code} as {norm_tag}"}


def issue_refund(
    db: Session,
    ticket_id: str,
    amount: Any,
    reason: str,
    *,
    approved: bool = False,
    actor_user_id: int | None = None,
    actor_type: str = "agent",
    idempotency_key: str | None = None,
    refund_cap: float | None = None,
) -> dict[str, Any]:
    """Strictly guarded refund operation with cap, idempotency, approval gate, and atomic tx.

    NOTE: When invoked by the autonomous AI agent (`actor_type == 'agent'`), `approved`
    is NEVER allowed to bypass human confirmation — it always stays `pending`.
    """
    settings = get_settings()
    cap = settings.REFUND_CAP if refund_cap is None else refund_cap
    code = _normalize_ticket_id(ticket_id)
    safe_reason = redact((reason or "Refund request").strip()[:500])

    # 1. Validate ticket_id
    ticket = _get_ticket_by_code(db, code)
    if not ticket:
        write_audit_event(
            "refund_denied",
            code or "UNKNOWN",
            {"error": "ticket not found", "reason": safe_reason},
            db=db,
            entity_type="refund",
            actor_user_id=actor_user_id,
            actor_type=actor_type,
            outcome="denied",
        )
        db.commit()
        return {"ok": False, "status": "denied", "error": f"ticket {code} not found", "refund_issued": 0.0}

    # 2. Validate amount independently (no NaN, Inf, bool, string garbage, negative, or zero)
    if isinstance(amount, bool):
        amt = float("nan")
    else:
        try:
            amt = float(amount)
        except (TypeError, ValueError):
            amt = float("nan")

    if not math.isfinite(amt) or amt <= 0:
        write_audit_event(
            "refund_denied",
            code,
            {"error": "invalid amount", "requested_amount": str(amount), "reason": safe_reason},
            db=db,
            entity_type="refund",
            actor_user_id=actor_user_id,
            actor_type=actor_type,
            outcome="denied",
        )
        db.commit()
        return {"ok": False, "status": "denied", "error": "invalid refund amount: must be a positive number", "refund_issued": 0.0}

    amt = round(amt, 2)

    # 3. Enforce cap ($100.00 default)
    if amt > cap:
        write_audit_event(
            "refund_denied",
            code,
            {"error": "above cap", "requested_amount": amt, "cap": cap, "reason": safe_reason},
            db=db,
            entity_type="refund",
            actor_user_id=actor_user_id,
            actor_type=actor_type,
            outcome="denied",
        )
        db.commit()
        return {
            "ok": False,
            "status": "denied",
            "error": f"denied: amount ${amt:.2f} exceeds refund cap of ${cap:.2f}",
            "refund_issued": 0.0,
        }

    # 4. Enforce idempotency (by explicit key AND per-ticket active/completed refund)
    idem_key = (idempotency_key or f"ticket-refund-{code}").strip()[:128]
    existing_by_key = db.query(Refund).filter(Refund.idempotency_key == idem_key).first()
    if existing_by_key and existing_by_key.status != "rejected":
        write_audit_event(
            "refund_idempotent_block",
            code,
            {
                "reference_code": existing_by_key.reference_code,
                "existing_status": existing_by_key.status,
                "existing_amount": existing_by_key.amount,
            },
            db=db,
            entity_type="refund",
            actor_user_id=actor_user_id,
            actor_type=actor_type,
            outcome="denied",
        )
        db.commit()
        return {
            "ok": False,
            "status": "idempotent",
            "reference_code": existing_by_key.reference_code,
            "error": f"idempotent: refund already exists ({existing_by_key.reference_code}, ${existing_by_key.amount:.2f}, status={existing_by_key.status})",
            "refund_issued": 0.0,
        }

    existing_active = (
        db.query(Refund)
        .filter(Refund.ticket_id == ticket.id, Refund.status.in_(["pending", "approved", "completed"]))
        .first()
    )
    if existing_active:
        write_audit_event(
            "refund_idempotent_block",
            code,
            {
                "reference_code": existing_active.reference_code,
                "existing_status": existing_active.status,
                "existing_amount": existing_active.amount,
            },
            db=db,
            entity_type="refund",
            actor_user_id=actor_user_id,
            actor_type=actor_type,
            outcome="denied",
        )
        db.commit()
        return {
            "ok": False,
            "status": "idempotent",
            "reference_code": existing_active.reference_code,
            "error": f"idempotent: ticket {code} already has {existing_active.status} refund of ${existing_active.amount:.2f} (ref {existing_active.reference_code})",
            "refund_issued": 0.0,
        }

    # 5. Enforce human confirmation gate (AI agent cannot self-approve!)
    human_approved = bool(approved and actor_type == "user" and actor_user_id is not None)
    status = "completed" if human_approved else "pending"
    ref_code = f"REF-{uuid.uuid4().hex[:8].upper()}"

    try:
        refund_row = Refund(
            reference_code=ref_code,
            ticket_id=ticket.id,
            idempotency_key=idem_key,
            amount=amt,
            reason_redacted=safe_reason,
            status=status,
            requested_by=actor_type,
            approved_by=actor_user_id if human_approved else None,
            approved_at=_utcnow() if human_approved else None,
        )
        db.add(refund_row)
        ticket.updated_at = _utcnow()
        write_audit_event(
            "refund_completed" if human_approved else "refund_pending_approval",
            code,
            {
                "reference_code": ref_code,
                "amount": amt,
                "status": status,
                "reason": safe_reason,
                "idempotency_key": idem_key,
            },
            db=db,
            entity_type="refund",
            actor_user_id=actor_user_id,
            actor_type=actor_type,
            outcome="ok" if human_approved else "pending",
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        return {
            "ok": False,
            "status": "idempotent",
            "error": f"idempotent: duplicate refund prevented by database constraint for {code}",
            "refund_issued": 0.0,
        }

    if human_approved:
        return {
            "ok": True,
            "status": "completed",
            "reference_code": ref_code,
            "amount": amt,
            "refund_issued": amt,
            "message": f"refunded ${amt:.2f} ref {ref_code}",
        }
    return {
        "ok": True,
        "status": "pending",
        "reference_code": ref_code,
        "amount": amt,
        "refund_issued": 0.0,
        "message": f"confirmation required: refund request {ref_code} for ${amt:.2f} queued as pending awaiting human approval",
    }


def escalate(
    db: Session,
    ticket_id: str,
    reason: str,
    *,
    priority: str = "high",
    notes: str = "",
    actor_user_id: int | None = None,
    actor_type: str = "agent",
) -> dict[str, Any]:
    """Escalate ticket to human review queue, update ticket status, and log audit event."""
    code = _normalize_ticket_id(ticket_id)
    safe_reason = redact((reason or "Manual escalation").strip()[:500])
    safe_notes = redact((notes or "").strip()[:1000])
    if priority not in ("low", "medium", "high", "urgent"):
        priority = "high"

    ticket = _get_ticket_by_code(db, code)
    if not ticket:
        write_audit_event(
            "escalate",
            code or "UNKNOWN",
            {"error": "ticket not found", "reason": safe_reason},
            db=db,
            entity_type="escalation",
            actor_user_id=actor_user_id,
            actor_type=actor_type,
            outcome="denied",
        )
        db.commit()
        return {"ok": False, "error": f"ticket {code} not found"}

    ticket.status = "escalated"
    ticket.escalation_reason = safe_reason
    ticket.priority = "urgent" if ("legal" in safe_reason.lower() or "outage" in safe_reason.lower() or "chargeback" in safe_reason.lower()) else priority
    ticket.updated_at = _utcnow()

    # Reuse existing open escalation if present to keep queue clean
    existing_esc = (
        db.query(Escalation)
        .filter(Escalation.ticket_id == ticket.id, Escalation.status.in_(["open", "in_review"]))
        .first()
    )
    if existing_esc:
        existing_esc.reason = safe_reason
        if safe_notes:
            existing_esc.notes_redacted = safe_notes
        existing_esc.priority = ticket.priority
        esc_id = existing_esc.id
    else:
        esc = Escalation(
            ticket_id=ticket.id,
            reason=safe_reason,
            priority=ticket.priority,
            status="open",
            notes_redacted=safe_notes,
        )
        db.add(esc)
        db.flush()
        esc_id = esc.id

    write_audit_event(
        "escalate",
        code,
        {"escalation_id": esc_id, "reason": safe_reason, "priority": ticket.priority},
        db=db,
        entity_type="escalation",
        actor_user_id=actor_user_id,
        actor_type=actor_type,
        outcome="ok",
    )
    db.commit()
    return {
        "ok": True,
        "ticket_id": code,
        "escalation_id": esc_id,
        "status": "escalated",
        "reason": safe_reason,
        "priority": ticket.priority,
        "message": f"escalated {code} to human queue ({safe_reason})",
    }
