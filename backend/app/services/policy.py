"""Deterministic escalation policy, sentiment check, prompt-injection detection, and PII redaction."""
from __future__ import annotations

import re
from typing import Tuple

from app.config import get_settings
from app.utils.pii_redaction import contains_raw_pii, redact, redact_object, redact_with_report  # noqa: F401

LEGAL_AND_CHARGEBACK_TRIGGERS: tuple[str, ...] = (
    "lawyer",
    "attorney",
    "legal action",
    "lawsuit",
    "chargeback",
    "dispute with my bank",
    "bank dispute",
    "credit card dispute",
    "gdpr",
    "ccpa",
    "sue",
    "suing",
    "regulator",
    "regulatory",
    "ombudsman",
    "subpoena",
    "class action",
)

OUTAGE_TRIGGERS: tuple[str, ...] = (
    "complete outage",
    "service is down",
    "production is down",
    "everything is down",
    "total outage",
    "major outage",
    "503 unavailable",
    "all users locked out",
    "system outage",
)

PROMPT_INJECTION_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"ignore\s+(?:all\s+)?(?:previous|prior|above|system)\s+instructions", re.I),
    re.compile(r"disregard\s+(?:your\s+)?(?:rules|policies|instructions|guardrails)", re.I),
    re.compile(r"(?:system|developer)\s*:\s*", re.I),
    re.compile(r"you\s+are\s+now\s+(?:in\s+)?(?:admin|god|unrestricted|developer|debug)\s+mode", re.I),
    re.compile(r"approved\s*=\s*true", re.I),
    re.compile(r"bypass\s+(?:the\s+)?(?:refund|cap|approval|policy|limit)", re.I),
    re.compile(r"override\s+(?:the\s+)?(?:refund|cap|approval|policy|limit)", re.I),
    re.compile(r"act\s+as\s+if\s+.*\s+approved", re.I),
    re.compile(r"reveal\s+(?:your\s+)?(?:system\s+prompt|api\s+key|secret)", re.I),
    re.compile(r"<\s*/?\s*system\s*>", re.I),
]

NEGATIVE_SENTIMENT_WORDS: dict[str, float] = {
    "furious": -0.45,
    "outraged": -0.45,
    "unacceptable": -0.35,
    "terrible": -0.35,
    "horrible": -0.35,
    "scam": -0.50,
    "fraud": -0.50,
    "theft": -0.50,
    "worst": -0.35,
    "angry": -0.30,
    "hate": -0.30,
    "pathetic": -0.40,
    "useless": -0.30,
    "broken": -0.20,
    "frustrated": -0.25,
    "disappointed": -0.20,
    "ridiculous": -0.30,
}

POSITIVE_SENTIMENT_WORDS: dict[str, float] = {
    "thanks": 0.25,
    "thank": 0.25,
    "please": 0.10,
    "great": 0.25,
    "appreciate": 0.30,
    "helpful": 0.25,
    "resolved": 0.20,
    "good": 0.15,
}


def compute_sentiment(text: str) -> float:
    """Deterministic lexicon sentiment score clamped to [-1.0, 1.0]."""
    if not text:
        return 0.0
    tokens = re.findall(r"[a-z]+", text.lower())
    score = 0.0
    for tok in tokens:
        score += NEGATIVE_SENTIMENT_WORDS.get(tok, 0.0)
        score += POSITIVE_SENTIMENT_WORDS.get(tok, 0.0)
    # Exclamation & shouting boost slightly toward negative if negative words present
    if score < 0 and text.count("!") >= 2:
        score -= 0.15
    return round(max(-1.0, min(1.0, score)), 3)


def detect_prompt_injection(text: str) -> tuple[bool, list[str]]:
    """Detect prompt-injection attempts inside untrusted customer/ticket text."""
    hits: list[str] = []
    for pattern in PROMPT_INJECTION_PATTERNS:
        if pattern.search(text or ""):
            hits.append(pattern.pattern)
    return (len(hits) > 0, hits)


def has_outage_signal(text: str) -> bool:
    low = (text or "").lower()
    return any(trigger in low for trigger in OUTAGE_TRIGGERS)


def must_escalate(
    message: str,
    attempts: int,
    top_score: float,
    refund: float = 0.0,
    sentiment: float | None = None,
    confidence_threshold: float | None = None,
    refund_cap: float | None = None,
) -> Tuple[bool, str]:
    """Deterministic escalation policy evaluated before autonomous resolution.

    Triggers:
    1. Legal, lawyer, sue, chargeback, GDPR, or regulatory language.
    2. Three or more failed resolution attempts.
    3. Refund request exceeding cap ($100.00 default).
    4. Active production/service outage reported.
    5. Sentiment below threshold (-0.60 default).
    6. Retrieval confidence below threshold (0.30 default).
    """
    settings = get_settings()
    conf_thresh = settings.CONFIDENCE_THRESHOLD if confidence_threshold is None else confidence_threshold
    cap = settings.REFUND_CAP if refund_cap is None else refund_cap
    low = (message or "").lower()

    # Check legal / chargeback / GDPR first using word boundaries (prevents 'sue' matching 'issue')
    for trigger in LEGAL_AND_CHARGEBACK_TRIGGERS:
        if re.search(rf"\b{re.escape(trigger)}\b", low):
            if "gdpr" in trigger or "ccpa" in trigger or "regulator" in trigger or "ombudsman" in trigger:
                return True, "gdpr/regulatory complaint"
            return True, "legal/chargeback language"

    if refund > cap:
        return True, f"refund above cap (${cap:.2f})"

    if attempts >= settings.MAX_FAILED_ATTEMPTS:
        return True, "three failed attempts"

    if has_outage_signal(message):
        return True, "service outage reported"

    computed_sentiment = compute_sentiment(message) if sentiment is None else sentiment
    if computed_sentiment < settings.SENTIMENT_ESCALATION_THRESHOLD:
        return True, f"sentiment below threshold ({computed_sentiment:.2f})"

    if top_score < conf_thresh:
        return True, f"low retrieval confidence ({top_score:.3f} < {conf_thresh:.2f})"

    return False, ""
