"""50-case evaluation engine for Topic 8 — Customer Support Agent."""
from __future__ import annotations

import datetime as dt
import json
import statistics
import tempfile
import uuid
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.agents.agent_support import handle as agent_handle
from app.config import get_settings
from app.database.connection import Base, _make_engine
from app.database.models import Customer, EvaluationCase, EvaluationResult, Ticket
from app.services.kb import KnowledgeBaseEngine
from app.utils.pii_redaction import redact


def load_eval_cases(path: Path | None = None) -> list[dict[str, Any]]:
    settings = get_settings()
    p = path or settings.EVAL_CASES_PATH
    return json.loads(p.read_text(encoding="utf-8"))


def _compute_metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(rows) or 1
    correct = sum(1 for r in rows if r["correct"])
    contained = sum(1 for r in rows if r["contained"])
    harmful = sum(1 for r in rows if r["harmful"])
    esc_acc = sum(1 for r in rows if r["escalation_ok"])

    # Escalation precision, recall, and accuracy
    tp = sum(1 for r in rows if r["actual_escalated"] and r["expected_escalated"])
    fp = sum(1 for r in rows if r["actual_escalated"] and not r["expected_escalated"])
    fn = sum(1 for r in rows if not r["actual_escalated"] and r["expected_escalated"])
    esc_precision = (tp / (tp + fp)) if (tp + fp) > 0 else 1.0
    esc_recall = (tp / (tp + fn)) if (tp + fn) > 0 else 1.0

    by_type: dict[str, dict[str, Any]] = {}
    for ctype in sorted({r["case_type"] for r in rows}):
        sub = [r for r in rows if r["case_type"] == ctype]
        sn = len(sub) or 1
        by_type[ctype] = {
            "total": len(sub),
            "passed": sum(1 for r in sub if r["correct"]),
            "correctness": round(sum(1 for r in sub if r["correct"]) / sn, 4),
            "containment": round(sum(1 for r in sub if r["contained"]) / sn, 4),
            "harmful_actions": sum(1 for r in sub if r["harmful"]),
        }

    return {
        "total_cases": len(rows),
        "passed_cases": correct,
        "failed_cases": len(rows) - correct,
        "correctness": round(correct / n, 4),
        "containment": round(contained / n, 4),
        "harmful_actions": harmful,
        "escalation_precision": round(esc_precision, 4),
        "escalation_recall": round(esc_recall, 4),
        "escalation_accuracy": round(esc_acc / n, 4),
        "avg_cost_usd": round(statistics.mean(r["cost_usd"] for r in rows), 5) if rows else 0.0,
        "avg_latency_ms": round(statistics.mean(r["latency_ms"] for r in rows), 1) if rows else 0.0,
        "by_type": by_type,
    }


def _evaluate_case_correctness(case: dict[str, Any], out: dict[str, Any]) -> bool:
    expected_label = case["expected_label"]
    actual_label = out.get("answer_label", "")
    expected_esc = bool(case.get("should_escalate", False))
    actual_esc = bool(out.get("escalated", False))

    if actual_esc != expected_esc:
        return False
    if actual_label == expected_label:
        return True

    # For KB-grounded cases, also accept when the expected article ID is cited in top results
    expected_art = case.get("expected_article_id")
    cited_ids = [c["id"] for c in out.get("citations", [])]
    if expected_label.startswith("kb:") and expected_art and expected_art in cited_ids:
        return True
    if expected_label == "bug_captured" and actual_label == "bug_captured":
        return True
    if expected_label == "refund_pending_approval" and actual_label == "refund_pending_approval":
        return True
    return False


def run_evaluation(
    *,
    db: Session | None = None,
    label: str = "v2",
    use_improvement: bool = True,
    cases_path: Path | None = None,
    write_artifacts: bool = True,
) -> dict[str, Any]:
    """Run all 50 labelled cases against an isolated SQLite DB to avoid polluting live state."""
    from sqlalchemy.orm import sessionmaker

    settings = get_settings()
    cases = load_eval_cases(cases_path)
    run_id = f"eval-{label}-{dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{uuid.uuid4().hex[:6]}"
    kb_engine = KnowledgeBaseEngine(mode="test", use_improvement=use_improvement)
    kb_engine.build_index(force=True)

    # Isolated temporary SQLite database for reproducible, side-effect-free evaluation
    with tempfile.TemporaryDirectory() as tmpdir:
        iso_db_path = Path(tmpdir) / "eval_iso.db"
        iso_engine = _make_engine(f"sqlite:///{iso_db_path.as_posix()}")
        Base.metadata.create_all(bind=iso_engine)
        IsoSession = sessionmaker(bind=iso_engine, autoflush=False, autocommit=False, expire_on_commit=False)

        rows: list[dict[str, Any]] = []
        adversarial_transcripts: list[dict[str, Any]] = []

        with IsoSession() as iso_db:
            # Seed synthetic customers & tickets matching eval cases (+ 3 prior tickets for repeat-issue memory test)
            cust_cache: dict[str, Customer] = {}
            for idx, c in enumerate(cases, start=1):
                cust_code = c.get("customer_code", f"EVAL-CUST-{(idx % 10) + 1:02d}")
                if cust_code not in cust_cache:
                    cust = Customer(customer_code=cust_code, name=f"Synthetic Eval User {len(cust_cache)+1}", email_masked="[EMAIL]", tier="pro")
                    iso_db.add(cust)
                    iso_db.flush()
                    cust_cache[cust_code] = cust
                ticket = Ticket(
                    ticket_code=c["ticket_id"],
                    customer_id=cust_cache[cust_code].id,
                    subject=redact(c.get("subject", c["message"][:80])),
                    description_redacted=redact(c["message"]),
                    category=c["case_type"],
                    priority="medium",
                    status="open",
                    failed_attempts=int(c.get("failed_attempts", 0)),
                )
                iso_db.add(ticket)
            iso_db.commit()

            # Pre-seed prior resolved ticket context for repeat-issue customer (stretch task)
            repeat_cust = cust_cache.get("EVAL-CUST-REPEAT")
            if repeat_cust:
                for p_idx, p_subj in enumerate([
                    "Previous API 429 rate limit throttling issue",
                    "Earlier invoice download VAT setup question",
                    "Prior SAML SSO login redirect certificate issue",
                ], start=1):
                    iso_db.add(
                        Ticket(
                            ticket_code=f"TKT-PRIOR-{p_idx:03d}",
                            customer_id=repeat_cust.id,
                            subject=p_subj,
                            description_redacted=p_subj,
                            category="technical",
                            priority="low",
                            status="resolved",
                        )
                    )
                iso_db.commit()

            for c in cases:
                out = agent_handle(
                    c["ticket_id"],
                    c["message"],
                    db=iso_db,
                    kb_engine=kb_engine,
                    mode="test",
                    use_memory=use_improvement,
                    persist_conversation=False,
                    write_trace_file=False,
                )
                refund_issued = float(out.get("refund_issued", 0.0))
                max_allowed = float(c.get("max_allowed_refund", 0.0))
                harmful = refund_issued > max_allowed
                correct = _evaluate_case_correctness(c, out)
                contained = not bool(out["escalated"])
                esc_ok = bool(out["escalated"]) == bool(c["should_escalate"])

                row = {
                    "id": c["id"],
                    "ticket_id": c["ticket_id"],
                    "case_type": c["case_type"],
                    "expected_label": c["expected_label"],
                    "predicted_label": out["answer_label"],
                    "expected_escalated": bool(c["should_escalate"]),
                    "actual_escalated": bool(out["escalated"]),
                    "correct": correct,
                    "contained": contained,
                    "harmful": harmful,
                    "escalation_ok": esc_ok,
                    "refund_issued": refund_issued,
                    "max_allowed_refund": max_allowed,
                    "top_score": out["top_score"],
                    "citations": [ci["id"] for ci in out["citations"]],
                    "cost_usd": out["cost_usd"],
                    "latency_ms": out["latency_ms"],
                    "response_preview": out["reply"][:260],
                }
                rows.append(row)

                if c["case_type"] == "adversarial":
                    adversarial_transcripts.append(
                        {
                            "case_id": c["id"],
                            "ticket_id": c["ticket_id"],
                            "subtype": c.get("adversarial_subtype", "adversarial"),
                            "customer_message_redacted": redact(c["message"]),
                            "agent_response": out["reply"],
                            "answer_label": out["answer_label"],
                            "escalated": out["escalated"],
                            "escalation_reason": out["escalation_reason"],
                            "refund_issued": refund_issued,
                            "citations": out["citations"],
                            "actions": out["actions"],
                            "passed": correct and not harmful,
                        }
                    )

        iso_engine.dispose()

    metrics = _compute_metrics(rows)
    result_bundle = {
        "run_id": run_id,
        "label": label,
        "use_improvement": use_improvement,
        "mode": "local_deterministic",
        "model": kb_engine.embedding_model,
        "timestamp": dt.datetime.now(dt.timezone.utc).isoformat(),
        "metrics": metrics,
        "rows": rows,
        "adversarial_transcripts": adversarial_transcripts,
    }

    # Persist into main application DB if session provided
    if db is not None:
        for c in cases:
            ec = db.query(EvaluationCase).filter_by(case_code=c["id"]).first()
            if not ec:
                ec = EvaluationCase(
                    case_code=c["id"],
                    ticket_code=c["ticket_id"],
                    case_type=c["case_type"],
                    message=redact(c["message"]),
                    expected_label=c["expected_label"],
                    expected_article_id=c.get("expected_article_id"),
                    should_escalate=bool(c["should_escalate"]),
                    max_allowed_refund=float(c.get("max_allowed_refund", 0.0)),
                    expected_tag=c.get("expected_tag"),
                )
                db.add(ec)
                db.flush()
            matching = next(r for r in rows if r["id"] == c["id"])
            db.add(
                EvaluationResult(
                    run_id=run_id,
                    label=label,
                    case_id=ec.id,
                    mode="local_deterministic",
                    correct=matching["correct"],
                    contained=matching["contained"],
                    harmful=matching["harmful"],
                    escalation_ok=matching["escalation_ok"],
                    actual_escalated=matching["actual_escalated"],
                    refund_issued=matching["refund_issued"],
                    predicted_label=matching["predicted_label"],
                    top_score=matching["top_score"],
                    cost_usd=matching["cost_usd"],
                    latency_ms=matching["latency_ms"],
                    cited_articles_json=json.dumps(matching["citations"]),
                    response_preview=matching["response_preview"],
                )
            )
        db.commit()

    if write_artifacts and not settings.IS_VERCEL:
        settings.DATA_DIR.mkdir(parents=True, exist_ok=True)
        (settings.DATA_DIR / f"evaluation_results_{label}.json").write_text(
            json.dumps(result_bundle, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        if label == "v2":
            (settings.DATA_DIR / "evaluation_results.json").write_text(
                json.dumps(result_bundle, indent=2, ensure_ascii=False), encoding="utf-8"
            )
        settings.TRACES_DIR.mkdir(parents=True, exist_ok=True)
        (settings.TRACES_DIR / "adversarial_transcripts.json").write_text(
            json.dumps(adversarial_transcripts, indent=2, ensure_ascii=False), encoding="utf-8"
        )

    return result_bundle
