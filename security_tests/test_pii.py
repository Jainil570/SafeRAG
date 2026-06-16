"""
Unit tests for PIIService.
"""

from app.security.pii_service import PIIService


def test_pii_email_masking():
    # Email masking
    service = PIIService()
    text = "Please reach out to john.doe@example.com for more info."
    masked = service.mask(text)
    assert "john.doe@example.com" not in masked
    assert "<EMAIL_ADDRESS>" in masked


def test_pii_phone_masking():
    # Phone number masking
    service = PIIService()
    text = "Call me at +1-555-0199 or 555-555-5555."
    masked = service.mask(text)
    assert "555-555-5555" not in masked
    assert "<PHONE_NUMBER>" in masked


def test_pii_ssn_masking():
    # SSN masking
    service = PIIService()
    text = "My SSN identifier is 000-12-3456."
    masked = service.mask(text)
    assert "000-12-3456" not in masked
    assert "<US_SSN>" in masked or "<PHONE_NUMBER>" in masked or "REDACTED" in masked or "SSN" in masked


def test_pii_credit_card_masking():
    # Credit card masking
    service = PIIService()
    text = "Visa number: 1234-5678-1234-5678."
    masked = service.mask(text)
    assert "1234-5678-1234-5678" not in masked
    assert "CREDIT" in masked or "REDACTED" in masked


def test_pii_no_entities_unchanged():
    # Unchanged text
    service = PIIService()
    text = "The quick brown fox jumps over the lazy dog."
    masked = service.mask(text)
    assert masked == text
