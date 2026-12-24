"""Root Topic 8 assessment wrapper for Knowledge Base & RAG (delegates to backend/app/services/kb.py)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend"))

from app.services.kb import KnowledgeBaseEngine, get_kb_engine, retrieve  # noqa: E402, F401


def run_demo() -> None:
    engine = get_kb_engine(force_reload=True)
    labelled = [
        ("How do I download my PDF invoice?", "billing-cycles-and-invoices"),
        ("My credit card payment was declined on renewal", "payment-methods-and-failures"),
        ("I was charged twice for the same month", "duplicate-charges-policy"),
        ("What is the 30-day money-back refund cap?", "refund-eligibility-policy"),
        ("How long does a card refund take to settle?", "refund-processing-timeline"),
        ("How do I reset my forgotten password?", "password-reset-guide"),
        ("I lost my 2FA authenticator app and backup codes", "two-factor-auth-and-lockout"),
        ("How do I configure SAML 2.0 SSO with Okta?", "sso-configuration-guide"),
        ("Our API keeps hitting HTTP 429 rate limits", "api-rate-limits-429"),
        ("How do I rotate a compromised API key token?", "api-keys-and-rotation"),
    ]
    report = engine.recall_at_k(labelled, k=3)
    print(f"KB Articles: {len(engine.articles)} | Mode: {report['mode']} | Model: {report['model']}")
    print(f"Recall@3: {report['hits']}/{report['total']} = {report['recall_at_k']:.2%}\n")
    for item in report["details"]:
        top = ", ".join(f"{r['id']} ({r['score']:.3f})" for r in item["retrieved"])
        status = "HIT" if item["hit"] else "MISS"
        print(f"[{status}] Q: {item['query']}\n       Expected: {item['expected']}\n       Top-3: {top}\n")

    # Save 10-question retrieval output artifact
    out_dir = ROOT / "backend" / "traces"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "kb_retrieval_10q.json").write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    run_demo()
