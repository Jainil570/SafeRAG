"""
Unit tests for SHA256 hashing utility.
"""

from app.utils.hashing import compute_sha256


class TestComputeSha256:
    """Tests for SHA256 hash computation."""

    def test_known_hash(self) -> None:
        """Test with known input/output pair."""
        content = b"hello world"
        expected = "b94d27b9934d3e08a52e52d7da7dabfac484efe37a5380ee9088f7ace2efcde9"
        assert compute_sha256(content) == expected

    def test_empty_content(self) -> None:
        """SHA256 of empty bytes should be the known empty hash."""
        expected = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
        assert compute_sha256(b"") == expected

    def test_deterministic(self) -> None:
        """Same input should always produce same hash."""
        content = b"test content for hashing"
        hash1 = compute_sha256(content)
        hash2 = compute_sha256(content)
        assert hash1 == hash2

    def test_different_content_different_hash(self) -> None:
        """Different content should produce different hashes."""
        hash1 = compute_sha256(b"content A")
        hash2 = compute_sha256(b"content B")
        assert hash1 != hash2

    def test_hash_length(self) -> None:
        """SHA256 hex digest should be 64 characters."""
        result = compute_sha256(b"test")
        assert len(result) == 64

    def test_hash_is_lowercase_hex(self) -> None:
        """Hash should be lowercase hexadecimal."""
        result = compute_sha256(b"test")
        assert all(c in "0123456789abcdef" for c in result)
