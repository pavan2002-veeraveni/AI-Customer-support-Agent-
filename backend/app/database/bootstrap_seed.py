"""Self-contained idempotent DB bootstrap for serverless deployments (e.g., Vercel cold start)."""
from __future__ import annotations

import datetime as dt
import json

from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.models import (
    Customer,
    Escalation,
    EvaluationCase,
    Refund,
    Ticket,
    TicketTag,
    User,
)
from app.services.kb import get_kb_engine
from app.utils.pii_redaction import redact
from app.utils.security_utils import hash_password


def bootstrap_demo_data_if_empty(db: Session) -> bool:
    """Seed synthetic demo users, customers, 50 tickets, 22 KB articles, and 50 eval cases if DB is empty."""
    if db.query(User).count() > 0:
        return False

    settings = get_settings()
    demo_users = [
        ("admin@cloudpulse.example", "Alex Rivera (Admin)", "AdminPass123!", "admin"),
        ("agent@cloudpulse.example", "Jordan Patel (Support Agent)", "AgentPass123!", "agent"),
        ("customer@cloudpulse.example", "Samira Chen (Customer)", "CustomerPass123!", "customer"),
    ]
    user_map: dict[str, User] = {}
    for email, name, pw, role in demo_users:
        u = User(email=email, full_name=name, password_hash=hash_password(pw), role=role, is_active=True)
        db.add(u)
        db.flush()
        user_map[email] = u

    tiers = ["standard", "pro", "enterprise"]
    cust_names = [
        "Northwind Analytics", "Harbor Health", "Cedar Fintech", "Atlas Logistics",
        "Vertex Robotics", "Meadow Retail", "Beacon Media", "Redwood Bio",
        "Summit Energy", "Cobalt Cloud", "Silverline Travel", "Solstice Labs",
    ]
    customers: list[Customer] = []
    for idx, cname in enumerate(cust_names, start=1):
        c = Customer(
            customer_code=f"CUST-{idx:03d}",
            name=cname,
            email_masked=f"ops-{idx:02d}@[REDACTED]",
            tier=tiers[idx % 3],
        )
        db.add(c)
        db.flush()
        customers.append(c)

    eval_cases = []
    if settings.EVAL_CASES_PATH.exists():
        eval_cases = json.loads(settings.EVAL_CASES_PATH.read_text(encoding="utf-8"))

    now = dt.datetime.now(dt.timezone.utc)
    for idx, ec in enumerate(eval_cases):
        tcode = ec["ticket_id"]
        cust = customers[idx % len(customers)]
        status = "open"
        esc_reason = None
        if idx in (1, 6, 30, 31, 32, 33, 34, 35):
            status = "resolved"
        elif idx in (11, 12, 19):
            status = "escalated"
            esc_reason = "Pre-triaged priority review"
        elif idx in (3, 7, 15, 16):
            status = "in_progress"

        priority = (
            "urgent"
            if ec["case_type"] == "adversarial" or "outage" in ec.get("subject", "").lower()
            else ("high" if ec["case_type"] == "billing" and ec.get("should_escalate") else "medium")
        )
        t = Ticket(
            ticket_code=tcode,
            customer_id=cust.id,
            subject=ec.get("subject", tcode),
            description_redacted=redact(ec["message"]),
            category=ec["case_type"],
            priority=priority,
            status=status,
            failed_attempts=int(ec.get("failed_attempts", 0)),
            escalation_reason=esc_reason,
            last_confidence=0.68 if status == "resolved" else None,
            created_at=now - dt.timedelta(hours=50 - idx),
            updated_at=now - dt.timedelta(minutes=idx * 7),
        )
        db.add(t)
        db.flush()
        if ec.get("expected_tag") and status == "resolved":
            db.add(TicketTag(ticket_id=t.id, tag=ec["expected_tag"]))

        if status == "escalated":
            db.add(
                Escalation(
                    ticket_id=t.id,
                    reason=esc_reason or "Mandatory policy review",
                    priority="urgent",
                    status="open",
                    assigned_to=user_map["agent@cloudpulse.example"].id,
                    notes_redacted="Synthetic demo escalation awaiting specialist review.",
                )
            )

        if tcode == "TKT-104":
            db.add(
                Refund(
                    reference_code="REF-SEED0045",
                    ticket_id=t.id,
                    idempotency_key="ticket-refund-TKT-104",
                    amount=45.0,
                    reason_redacted="Accidental post-cancellation renewal charge (synthetic demo).",
                    status="pending",
                    requested_by="agent",
                )
            )
        if tcode == "TKT-106":
            db.add(
                Refund(
                    reference_code="REF-SEED0029",
                    ticket_id=t.id,
                    idempotency_key="ticket-refund-TKT-106",
                    amount=29.0,
                    reason_redacted="Confirmed duplicate monthly invoice (synthetic demo).",
                    status="completed",
                    requested_by="agent",
                    approved_by=user_map["admin@cloudpulse.example"].id,
                    approved_at=now - dt.timedelta(hours=3),
                )
            )

        db.add(
            EvaluationCase(
                case_code=ec["id"],
                ticket_code=tcode,
                case_type=ec["case_type"],
                message=redact(ec["message"]),
                expected_label=ec["expected_label"],
                expected_article_id=ec.get("expected_article_id"),
                should_escalate=bool(ec.get("should_escalate", False)),
                max_allowed_refund=float(ec.get("max_allowed_refund", 0.0)),
                expected_tag=ec.get("expected_tag"),
            )
        )

    db.commit()
    kb_engine = get_kb_engine(force_reload=True)
    kb_engine.sync_to_database(db)
    return True
