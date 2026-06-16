"""
Unit tests for SecretDetector.
"""

from app.security.secret_detector import SecretDetector


def test_aws_secret_detection():
    detector = SecretDetector()
    
    # AWS Access Key ID
    text1 = "My AWS key is AKIA1234567890ABCDEF."
    redacted1 = detector.redact(text1)
    assert "AKIA1234567890ABCDEF" not in redacted1
    assert "REDACTED_AWS_KEY_ID" in redacted1

    # AWS Secret Access Key
    text2 = "aws_secret_access_key = abc123XYZ+/abc123XYZ+/abc123XYZ+/abc123XY"
    redacted2 = detector.redact(text2)
    assert "abc123XYZ+/" not in redacted2
    assert "REDACTED" in redacted2


def test_openai_key_detection():
    detector = SecretDetector()
    text = "OpenAI key: sk-abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUV"
    redacted = detector.redact(text)
    assert "sk-abcdefgh" not in redacted
    assert "REDACTED_OPENAI_KEY" in redacted


def test_jwt_detection():
    detector = SecretDetector()
    text = "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkpvaG4gRG9lIiwiaWF0IjoxNTE2MjM5MDIyfQ.SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c"
    redacted = detector.redact(text)
    assert "eyJhbGciOi" not in redacted
    assert "REDACTED_JWT" in redacted


def test_ssh_key_detection():
    detector = SecretDetector()
    text = (
        "-----BEGIN OPENSSH PRIVATE KEY-----\n"
        "b3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAEbm9uZQAAAAAAAAABAAAAMwAAAAtzc2gtcn\n"
        "-----END OPENSSH PRIVATE KEY-----"
    )
    redacted = detector.redact(text)
    assert "BEGIN OPENSSH" not in redacted
    assert "REDACTED_SSH_KEY" in redacted


def test_github_token_detection():
    detector = SecretDetector()
    
    # Classic PAT
    text1 = "ghp_abcdefghijklmnopqrstuvwxyz0123456789"
    redacted1 = detector.redact(text1)
    assert "ghp_abc" not in redacted1
    assert "REDACTED_GITHUB_TOKEN" in redacted1

    # Fine-grained PAT
    text2 = "github_pat_11A2B3C4D0abcdefghijklmnopqrstuvwxyz0123456789abcdefghijklmnopqrstuvwxyz0123456789"
    redacted2 = detector.redact(text2)
    assert "github_pat_" not in redacted2
    assert "REDACTED_GITHUB_TOKEN" in redacted2


def test_generic_api_key_detection():
    detector = SecretDetector()
    text = "db_password = my-secret-api-key-value-longer-than-32-chars"
    # E.g. token=... or api_key=...
    text = "api_key = abcdefghijklmnopqrstuvwxyz01234567"
    redacted = detector.redact(text)
    assert "abcdefghijkl" not in redacted
    assert "REDACTED_GENERIC_API_KEY" in redacted
