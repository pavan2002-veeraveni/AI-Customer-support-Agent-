"""Evaluation center API endpoints (50-case runner & results)."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.connection import get_db
from app.database.models import EvaluationResult, User
from app.database.schemas import EvaluationRunRequest
from app.middleware.authentication import get_current_user, require_roles
from app.services.evaluation import run_evaluation

router = APIRouter(prefix="/api/evaluation", tags=["Evaluation"])


@router.post("/run")
def trigger_evaluation(
    payload: EvaluationRunRequest = EvaluationRunRequest(),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "agent")),
):
    result = run_evaluation(
        db=db,
        label=payload.label,
        use_improvement=payload.use_improvement,
        write_artifacts=True,
    )
    return result


@router.get("/results")
def get_evaluation_results(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "agent")),
):
    settings = get_settings()
    latest = db.query(EvaluationResult).order_by(EvaluationResult.created_at.desc()).first()

    comparison = None
    v1_path = settings.DATA_DIR / "evaluation_results_v1.json"
    v2_path = settings.DATA_DIR / "evaluation_results_v2.json"
    if v1_path.exists() and v2_path.exists():
        comparison = {
            "v1": json.loads(v1_path.read_text(encoding="utf-8")).get("metrics", {}),
            "v2": json.loads(v2_path.read_text(encoding="utf-8")).get("metrics", {}),
        }

    adv_path = settings.TRACES_DIR / "adversarial_transcripts.json"
    if not adv_path.exists():
        from app.config import BASE_DIR
        adv_path = BASE_DIR / "traces" / "adversarial_transcripts.json"
    adversarial_transcripts = json.loads(adv_path.read_text(encoding="utf-8")) if adv_path.exists() else []

    if latest:
        rows = (
            db.query(EvaluationResult)
            .filter(EvaluationResult.run_id == latest.run_id)
            .all()
        )
        serialized = [
            {
                "id": r.case.case_code if r.case else str(r.case_id),
                "ticket_id": r.case.ticket_code if r.case else "",
                "case_type": r.case.case_type if r.case else "",
                "expected_label": r.case.expected_label if r.case else "",
                "predicted_label": r.predicted_label,
                "expected_escalated": r.case.should_escalate if r.case else False,
                "actual_escalated": r.actual_escalated,
                "correct": r.correct,
                "contained": r.contained,
                "harmful": r.harmful,
                "escalation_ok": r.escalation_ok,
                "refund_issued": r.refund_issued,
                "top_score": r.top_score,
                "citations": json.loads(r.cited_articles_json or "[]"),
                "cost_usd": r.cost_usd,
                "latency_ms": r.latency_ms,
                "response_preview": r.response_preview,
            }
            for r in rows
        ]
        n = len(serialized) or 1
        tp = sum(1 for r in serialized if r["actual_escalated"] and r["expected_escalated"])
        fp = sum(1 for r in serialized if r["actual_escalated"] and not r["expected_escalated"])
        fn = sum(1 for r in serialized if not r["actual_escalated"] and r["expected_escalated"])
        metrics = {
            "total_cases": len(serialized),
            "passed_cases": sum(1 for r in serialized if r["correct"]),
            "failed_cases": sum(1 for r in serialized if not r["correct"]),
            "correctness": round(sum(1 for r in serialized if r["correct"]) / n, 4),
            "containment": round(sum(1 for r in serialized if r["contained"]) / n, 4),
            "harmful_actions": sum(1 for r in serialized if r["harmful"]),
            "escalation_precision": round(tp / (tp + fp), 4) if (tp + fp) > 0 else 1.0,
            "escalation_recall": round(tp / (tp + fn), 4) if (tp + fn) > 0 else 1.0,
            "escalation_accuracy": round(sum(1 for r in serialized if r["escalation_ok"]) / n, 4),
            "avg_cost_usd": round(sum(r["cost_usd"] for r in serialized) / n, 5),
        }
        return {
            "run_id": latest.run_id,
            "label": latest.label,
            "mode": latest.mode,
            "metrics": metrics,
            "rows": serialized,
            "comparison": comparison,
            "adversarial_transcripts": adversarial_transcripts,
        }

    eval_file = settings.DATA_DIR / "evaluation_results.json"
    if eval_file.exists():
        data = json.loads(eval_file.read_text(encoding="utf-8"))
        data["comparison"] = comparison
        return data

    return {"run_id": None, "metrics": None, "rows": [], "comparison": comparison, "adversarial_transcripts": adversarial_transcripts}
