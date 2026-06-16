"""
Secret Detector.

Scans text for API keys, AWS keys, OpenAI keys, JWTs, SSH keys,
and GitHub tokens, and redacts them to prevent leakage.
"""

import re
from dataclasses import dataclass
from loguru import logger


@dataclass
class SecretMatch:
    secret_type: str
    matched_value: str
    redacted_value: str
    start: int
    end: int


# Compiled regex patterns for various credentials
SECRET_PATTERNS = {
    "AWS_KEY_ID": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "AWS_SECRET_KEY": re.compile(r"(?i)aws_secret(?:_access)?_key\s*[:=]\s*['\"]?([A-Za-z0-9/+=]{40})['\"]?"),
    "OPENAI_KEY": re.compile(r"\bsk-[a-zA-Z0-9_-]{32,}\b"),
    "JWT": re.compile(r"\beyJ[A-Za-z0-9_-]+\.eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b"),
    "SSH_KEY": re.compile(r"(?s)-----BEGIN (?:[A-Z\s]+)?PRIVATE KEY-----.+?-----END (?:[A-Z\s]+)?PRIVATE KEY-----"),
    "GITHUB_TOKEN": re.compile(r"\bgh[pso]_[a-zA-Z0-9]{36,}\b|\bgithub_pat_[a-zA-Z0-9_]{82,}\b"),
    "GENERIC_API_KEY": re.compile(r"(?i)(?:api_key|apikey|api-key|secret_key|auth_token|token)\s*[:=]\s*['\"]?([a-zA-Z0-9_-]{32,})['\"]?"),
}


class SecretDetector:
    """Scans and redacts credentials/secrets from document contents and LLM outputs."""

    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled

    def detect(self, text: str) -> list[SecretMatch]:
        """
        Scan text and return a list of matched secrets.
        """
        if not self.enabled or not text:
            return []

        matches = []
        for secret_type, pattern in SECRET_PATTERNS.items():
            for match in pattern.finditer(text):
                matched_val = match.group(0)
                
                # For patterns with capture groups (like generic api keys where we want to redact the group value, not the label)
                if pattern.groups > 0 and len(match.groups()) > 0:
                    secret_val = match.group(1)
                    redacted_val = matched_val.replace(secret_val, f"<REDACTED_{secret_type}>")
                else:
                    redacted_val = f"<REDACTED_{secret_type}>"

                matches.append(
                    SecretMatch(
                        secret_type=secret_type,
                        matched_value=matched_val,
                        redacted_value=redacted_val,
                        start=match.start(),
                        end=match.end(),
                    )
                )
        return matches

    def redact(self, text: str) -> str:
        """
        Scan text and replace all detected secrets with redaction labels.
        """
        if not self.enabled or not text:
            return text

        redacted_text = text
        
        # Sort matches by start index descending to prevent offset shifting issues
        matches = self.detect(text)
        if not matches:
            return text

        # Deduplicate matches by matched_value to run string replacements safely
        # or replace via coordinate substitution from end to start.
        matches.sort(key=lambda m: m.start, reverse=True)
        for m in matches:
            redacted_text = redacted_text[:m.start] + m.redacted_value + redacted_text[m.end:]
            logger.info("Redacted secret type: {} in content", m.secret_type)

        return redacted_text
