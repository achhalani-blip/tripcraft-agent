"""PII redaction pipeline for logs, traces, and persistent memory."""

from __future__ import annotations

import re
from typing import Any

_PII_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[REDACTED_EMAIL]"),
    (re.compile(r"\b(?:\d[ -]*?){13,19}\b"), "[REDACTED_CARD]"),
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[REDACTED_SSN]"),
    (re.compile(r"\b[A-Z]{1,2}\d{6,9}\b"), "[REDACTED_PASSPORT]"),
    (re.compile(r"\+?\d{1,3}[-.\s]?\(?\d{2,4}\)?[-.\s]?\d{3,4}[-.\s]?\d{3,4}\b"), "[REDACTED_PHONE]"),
]


def redact_pii_text(text: str) -> str:
    """Scrub common PII patterns from a text string before storage or logging."""
    scrubbed = text
    for pattern, replacement in _PII_PATTERNS:
        scrubbed = pattern.sub(replacement, scrubbed)
    return scrubbed


def redact_pii_payload(payload: Any) -> Any:
    """Recursively redact PII across nested dicts, lists, and strings."""
    if isinstance(payload, str):
        return redact_pii_text(payload)
    if isinstance(payload, dict):
        return {k: redact_pii_payload(v) for k, v in payload.items()}
    if isinstance(payload, list):
        return [redact_pii_payload(item) for item in payload]
    return payload
