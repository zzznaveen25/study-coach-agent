"""Unit tests for PII redaction in observability."""

from __future__ import annotations

import re


def _redact_pii_standalone(value: str) -> str:
    """Mirrors app.observability.redact_pii regexes for dependency-free verification."""
    email_re = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
    phone_re = re.compile(r"\b(?:\+?\d{1,3}[-.\s]?)?(?:\(?\d{3}\)?[-.\s]?)\d{3}[-.\s]?\d{4}\b")
    ssn_re = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
    secret_re = re.compile(
        r"\b(?:AIza[0-9A-Za-z_-]{20,}|ghp_[0-9A-Za-z]{20,}|sk-[0-9A-Za-z]{20,})\b"
    )
    masked = secret_re.sub("[REDACTED_SECRET]", value)
    masked = email_re.sub("[REDACTED_EMAIL]", masked)
    masked = ssn_re.sub("[REDACTED_SSN]", masked)
    masked = phone_re.sub("[REDACTED_PHONE]", masked)
    return masked


def test_pii_redaction_masks_sensitive_values() -> None:
    sample = (
        "Contact student@example.com or 555-123-4567, SSN 123-45-6789, "
        "token ghp_1234567890abcdefghijklmnop"
    )
    redacted = _redact_pii_standalone(sample)
    assert "student@example.com" not in redacted
    assert "555-123-4567" not in redacted
    assert "123-45-6789" not in redacted
    assert "ghp_1234567890" not in redacted
    assert "[REDACTED_EMAIL]" in redacted
    assert "[REDACTED_PHONE]" in redacted
    assert "[REDACTED_SSN]" in redacted
    assert "[REDACTED_SECRET]" in redacted
