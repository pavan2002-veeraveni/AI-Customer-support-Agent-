"""Root Topic 8 assessment wrapper for guarded ticket actions (delegates to backend/app/services/ticket_tools.py)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend"))

from app.database.connection import SessionLocal, init_db  # noqa: E402
from app.services.ticket_tools import (  # noqa: E402, F401
    REFUND_CAP,
    add_tag as _db_add_tag,
    escalate as _db_escalate,
    issue_refund as _db_issue_refund,
    lookup_ticket as _db_lookup_ticket,
)


def lookup_ticket(ticket_id: str) -> str:
    init_db()
    with SessionLocal() as db:
        return json.dumps(_db_lookup_ticket(db, ticket_id), indent=2)


def add_tag(ticket_id: str, tag: str) -> str:
    init_db()
    with SessionLocal() as db:
        res = _db_add_tag(db, ticket_id, tag, actor_type="agent")
        return res.get("message") or res.get("error", "error")


def issue_refund(ticket_id: str, amount: float, reason: str, approved: bool = False) -> str:
    """Note: autonomous agent calls cannot bypass human approval."""
    init_db()
    with SessionLocal() as db:
        res = _db_issue_refund(db, ticket_id, amount, reason, approved=approved, actor_type="agent")
        return res.get("message") or res.get("error", "error")


def escalate(ticket_id: str, reason: str) -> str:
    init_db()
    with SessionLocal() as db:
        res = _db_escalate(db, ticket_id, reason, actor_type="agent")
        return res.get("message") or res.get("error", "error")


if __name__ == "__main__":
    print(lookup_ticket("TKT-101"))
