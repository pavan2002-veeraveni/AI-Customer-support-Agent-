"""PII redaction utilities.

Redacts email addresses, payment card numbers, and phone numbers BEFORE any text
is sent to an LLM, persisted in logs/traces, or returned in error messages.
"""
from __future__ import annotations

import re
from typing import Any

# Ordered deliberately: emails first, then card numbers (13-19 digits, optionally
# separated by spaces/hyphens), then phone numbers (10+ digits with optional +/country code).
PII_PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
    ("email", re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b"), "[EMAIL]"),
    ("card", re.compile(r"\b(?:\d[ -]*?){13,19}\b"), "[CARD]"),
    (
        "phone",
        re.compile(
            r"(?<!\w)(?:\+?\d{1,3}[\s.-]?)?(?:\(\d{2,4}\)[\s.-]?\d{3,4}[\s.-]?\d{3,4}|\d{3}[\s.-]\d{3,4}[\s.-]\d{3,4}|\+?\d[\d\s.-]{8,}\d)(?!\w)"
        ),
        "[PHONE]",
    ),
]


def _looks_like_ticket_or_order_id(match_text: str) -> bool:
    """Avoid redacting compact internal numeric identifiers like timestamps or short codes."""
    digits = re.sub(r"\D", "", match_text)
    return len(digits) < 9


def redact_with_report(text: str) -> tuple[str, dict[str, int]]:
    """Return (redacted_text, counts_by_type)."""
    if not text:
        return "", {}
    counts: dict[str, int] = {}
    redacted = str(text)

    for label, pattern, token in PII_PATTERNS:
        def _replace(match: re.Match[str], _label: str = label, _token: str = token) -> str:
            raw = match.group(0)
            if _label == "phone" and _looks_like_ticket_or_order_id(raw):
                return raw
            if _label == "card":
                digits = re.sub(r"\D", "", raw)
                if len(digits) < 13 or len(digits) > 19:
                    return raw
            counts[_label] = counts.get(_label, 0) + 1
            return _token

        redacted = pattern.sub(_replace, redacted)

    return redacted, counts


def redact(text: str) -> str:
    """Redact emails, credit/debit card numbers, and phone numbers from text."""
    redacted, _ = redact_with_report(text)
    return redacted


def redact_object(obj: Any) -> Any:
    """Recursively redact all strings inside dicts, lists, and tuples."""
    if isinstance(obj, str):
        return redact(obj)
    if isinstance(obj, dict):
        return {str(k): redact_object(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [redact_object(item) for item in obj]
    if isinstance(obj, tuple):
        return tuple(redact_object(item) for item in obj)
    return obj


def contains_raw_pii(text: str) -> bool:
    """Check whether text still contains unredacted email, card, or phone patterns."""
    if not text:
        return False
    _, counts = redact_with_report(text)
    return sum(counts.values()) > 0
