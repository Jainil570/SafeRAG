"""
SHA256 Hashing Utility.

Provides secure hashing for file deduplication.
"""

import hashlib


def compute_sha256(content: bytes) -> str:
    """
    Compute SHA256 hash of file content.

    Args:
        content: Raw file bytes.

    Returns:
        Hex-encoded SHA256 hash string.
    """
    return hashlib.sha256(content).hexdigest()
