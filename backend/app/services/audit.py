"""Audit logging service writing redacted records to DB and JSONL audit.log."""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.models import AuditLog
from app.utils.pii_redaction import redact, redact_object


def write_audit_event(
    action: str,
    entity_id: str,
    detail: dict[str, Any] | None = None,
    *,
    db: Session | None = None,
    entity_type: str = "ticket",
    actor_user_id: int | None = None,
    actor_type: str = "agent",
    outcome: str = "ok",
    audit_log_path: Path | None = None,
) -> dict[str, Any]:
    """Persist a strictly PII-redacted audit record to DB and JSONL file."""
    settings = get_settings()
    ts = dt.datetime.now(dt.timezone.utc)
    safe_detail = redact_object(detail or {})
    safe_entity_id = redact(str(entity_id))

    record = {
        "ts": ts.isoformat(),
        "action": action,
        "entity_type": entity_type,
        "entity_id": safe_entity_id,
        "actor_type": actor_type,
        "actor_user_id": actor_user_id,
        "outcome": outcome,
        "detail": safe_detail,
    }

    target_path = audit_log_path or settings.AUDIT_LOG_PATH
    target_path.parent.mkdir(parents=True, exist_ok=True)
    with target_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")

    if db is not None:
        row = AuditLog(
            timestamp=ts,
            action=action,
            entity_type=entity_type,
            entity_id=safe_entity_id,
            actor_user_id=actor_user_id,
            actor_type=actor_type,
            detail_redacted_json=json.dumps(safe_detail, ensure_ascii=False),
            outcome=outcome,
        )
        db.add(row)
        db.flush()

    return record
