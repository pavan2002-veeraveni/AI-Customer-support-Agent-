"""Root Topic 8 assessment wrapper for policy & PII redaction (delegates to backend/app/services/policy.py)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend"))

from app.services.policy import (  # noqa: E402, F401
    LEGAL_AND_CHARGEBACK_TRIGGERS as TRIGGERS,
    compute_sentiment,
    contains_raw_pii,
    detect_prompt_injection,
    must_escalate,
    redact,
    redact_with_report,
)

if __name__ == "__main__":
    sample = "Contact jane.doe@example.com or +1-555-867-5309; card 4111-1111-1111-1111 was billed twice."
    redacted_text, counts = redact_with_report(sample)
    print("BEFORE:", sample)
    print("AFTER :", redacted_text)
    print("COUNTS:", counts)
