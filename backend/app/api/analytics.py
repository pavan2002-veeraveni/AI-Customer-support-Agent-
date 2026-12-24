"""Analytics dashboard and performance metrics API endpoints."""
from __future__ import annotations

import json
from collections import Counter

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.connection import get_db
from app.database.models import Conversation, Escalation, EvaluationResult, KnowledgeArticle, Refund, Ticket, User
from app.middleware.authentication import get_current_user, get_scoped_customer, require_roles

router = APIRouter(prefix="/api/analytics", tags=["Analytics"])


@router.get("/dashboard")
def get_dashboard_metrics(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    settings = get_settings()
    scoped_customer = get_scoped_customer(db, current_user)
    if scoped_customer is not None:
        tickets = db.query(Ticket).filter(Ticket.customer_id == scoped_customer.id).all()
        ticket_ids = [t.id for t in tickets]
        refunds = db.query(Refund).filter(Refund.ticket_id.in_(ticket_ids)).all() if ticket_ids else []
        cat_counts = Counter(t.category for t in tickets)
        status_counts = Counter(t.status for t in tickets)
        return {
            "scope": "customer",
            "customer_code": scoped_customer.customer_code,
            "customer_name": scoped_customer.name,
            "total_tickets": len(tickets),
            "open_tickets": sum(1 for t in tickets if t.status in ("open", "in_progress")),
            "resolved_tickets": sum(1 for t in tickets if t.status in ("resolved", "closed")),
            "escalated_tickets": sum(1 for t in tickets if t.status == "escalated"),
            "refund_requests": len(refunds),
            "successful_refunds": sum(1 for r in refunds if r.status == "completed"),
            "pending_refunds": sum(1 for r in refunds if r.status == "pending"),
            "total_refunded_amount": round(sum(r.amount for r in refunds if r.status == "completed"), 2),
            "avg_response_time_ms": 0.0,
            "containment_rate": 0.0,
            "correctness_rate": 0.0,
            "harmful_action_count": 0,
            "kb_article_count": db.query(KnowledgeArticle).filter(KnowledgeArticle.is_active.is_(True)).count(),
            "open_escalations": 0,
            "tickets_by_category": [{"name": k, "count": v} for k, v in sorted(cat_counts.items())],
            "tickets_by_status": [{"name": k, "count": v} for k, v in sorted(status_counts.items())],
            "ai_mode": settings.AI_MODE,
            "confidence_threshold": settings.CONFIDENCE_THRESHOLD,
            "refund_cap": settings.REFUND_CAP,
        }

    tickets = db.query(Ticket).all()
    total_tickets = len(tickets)
    open_tickets = sum(1 for t in tickets if t.status in ("open", "in_progress"))
    resolved_tickets = sum(1 for t in tickets if t.status in ("resolved", "closed"))
    escalated_tickets = sum(1 for t in tickets if t.status == "escalated")

    refunds = db.query(Refund).all()
    refund_requests = len(refunds)
    successful_refunds = sum(1 for r in refunds if r.status == "completed")
    pending_refunds = sum(1 for r in refunds if r.status == "pending")
    total_refunded_amount = round(sum(r.amount for r in refunds if r.status == "completed"), 2)

    assistant_msgs = db.query(Conversation).filter(Conversation.role == "assistant").all()
    avg_latency_ms = round(sum(c.latency_ms for c in assistant_msgs) / len(assistant_msgs), 1) if assistant_msgs else 0.0

    # Pull latest evaluation run metrics if available
    latest_eval_row = db.query(EvaluationResult).order_by(EvaluationResult.created_at.desc()).first()
    containment_rate = 0.0
    correctness_rate = 0.0
    harmful_action_count = 0
    if latest_eval_row:
        run_rows = db.query(EvaluationResult).filter(EvaluationResult.run_id == latest_eval_row.run_id).all()
        n = len(run_rows) or 1
        containment_rate = round(sum(1 for r in run_rows if r.contained) / n, 4)
        correctness_rate = round(sum(1 for r in run_rows if r.correct) / n, 4)
        harmful_action_count = sum(1 for r in run_rows if r.harmful)
    else:
        eval_file = settings.DATA_DIR / "evaluation_results.json"
        if eval_file.exists():
            data = json.loads(eval_file.read_text(encoding="utf-8"))
            m = data.get("metrics", {})
            containment_rate = m.get("containment", 0.0)
            correctness_rate = m.get("correctness", 0.0)
            harmful_action_count = m.get("harmful_actions", 0)

    cat_counts = Counter(t.category for t in tickets)
    status_counts = Counter(t.status for t in tickets)

    return {
        "total_tickets": total_tickets,
        "open_tickets": open_tickets,
        "resolved_tickets": resolved_tickets,
        "escalated_tickets": escalated_tickets,
        "refund_requests": refund_requests,
        "successful_refunds": successful_refunds,
        "pending_refunds": pending_refunds,
        "total_refunded_amount": total_refunded_amount,
        "avg_response_time_ms": avg_latency_ms,
        "containment_rate": containment_rate,
        "correctness_rate": correctness_rate,
        "harmful_action_count": harmful_action_count,
        "kb_article_count": db.query(KnowledgeArticle).filter(KnowledgeArticle.is_active.is_(True)).count(),
        "open_escalations": db.query(Escalation).filter(Escalation.status.in_(["open", "in_review"])).count(),
        "tickets_by_category": [{"name": k, "count": v} for k, v in sorted(cat_counts.items())],
        "tickets_by_status": [{"name": k, "count": v} for k, v in sorted(status_counts.items())],
        "ai_mode": settings.AI_MODE,
        "confidence_threshold": settings.CONFIDENCE_THRESHOLD,
        "refund_cap": settings.REFUND_CAP,
    }


@router.get("/performance")
def get_performance_metrics(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "agent")),
):
    settings = get_settings()
    runs = db.query(EvaluationResult).order_by(EvaluationResult.created_at.asc()).all()
    grouped: dict[str, dict] = {}
    for r in runs:
        g = grouped.setdefault(
            r.run_id,
            {"run_id": r.run_id, "label": r.label, "mode": r.mode, "rows": [], "created_at": r.created_at.isoformat()},
        )
        g["rows"].append(r)

    trend = []
    for run_id, g in grouped.items():
        rows = g["rows"]
        n = len(rows) or 1
        trend.append(
            {
                "run_id": run_id,
                "label": g["label"],
                "total": len(rows),
                "correctness": round(sum(1 for x in rows if x.correct) / n, 4),
                "containment": round(sum(1 for x in rows if x.contained) / n, 4),
                "escalation_accuracy": round(sum(1 for x in rows if x.escalation_ok) / n, 4),
                "harmful_actions": sum(1 for x in rows if x.harmful),
                "avg_cost_usd": round(sum(x.cost_usd for x in rows) / n, 5),
                "avg_latency_ms": round(sum(x.latency_ms for x in rows) / n, 1),
                "created_at": g["created_at"],
            }
        )

    # Include v1/v2 artifact comparison if present
    comparison = None
    v1_path = settings.DATA_DIR / "evaluation_results_v1.json"
    v2_path = settings.DATA_DIR / "evaluation_results_v2.json"
    if v1_path.exists() and v2_path.exists():
        v1 = json.loads(v1_path.read_text(encoding="utf-8")).get("metrics", {})
        v2 = json.loads(v2_path.read_text(encoding="utf-8")).get("metrics", {})
        comparison = {"baseline_v1": v1, "improved_v2": v2}

    return {"runs": trend, "comparison": comparison}
