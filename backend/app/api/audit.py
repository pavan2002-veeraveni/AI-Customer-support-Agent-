"""Audit logs REST API endpoint (strictly redacted)."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import AuditLog, User
from app.middleware.authentication import require_roles

router = APIRouter(prefix="/api/audit-logs", tags=["Audit Logs"])


@router.get("")
def list_audit_logs(
    action: str = Query(default=""),
    entity_id: str = Query(default=""),
    outcome: str = Query(default=""),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "agent")),
):
    q = db.query(AuditLog)
    if action:
        q = q.filter(AuditLog.action.ilike(f"%{action}%"))
    if entity_id:
        q = q.filter(AuditLog.entity_id.ilike(f"%{entity_id}%"))
    if outcome:
        q = q.filter(AuditLog.outcome == outcome)

    rows = q.order_by(AuditLog.timestamp.desc()).limit(limit).all()
    return [
        {
            "id": r.id,
            "timestamp": r.timestamp.isoformat(),
            "action": r.action,
            "entity_type": r.entity_type,
            "entity_id": r.entity_id,
            "actor_type": r.actor_type,
            "actor_user_id": r.actor_user_id,
            "outcome": r.outcome,
            "detail": json.loads(r.detail_redacted_json or "{}"),
        }
        for r in rows
    ]
