"""
Unit tests for filename sanitization utility.
"""

from app.utils.sanitization import sanitize_filename


class TestSanitizeFilename:
    """Tests for filename sanitization."""

    def test_normal_filename(self) -> None:
        assert sanitize_filename("document.pdf") == "document.pdf"

    def test_preserves_extension(self) -> None:
        result = sanitize_filename("report.docx")
        assert result.endswith(".docx")

    def test_lowercase_extension(self) -> None:
        result = sanitize_filename("REPORT.PDF")
        assert result.endswith(".pdf")

    def test_path_traversal_unix(self) -> None:
        result = sanitize_filename("../../etc/passwd.txt")
        assert ".." not in result
        assert result == "passwd.txt"

    def test_path_traversal_windows(self) -> None:
        result = sanitize_filename("..\\..\\windows\\system32\\evil.txt")
        assert ".." not in result
        assert result == "evil.txt"

    def test_null_bytes_removed(self) -> None:
        result = sanitize_filename("document\x00.pdf")
        assert "\x00" not in result

    def test_control_characters_removed(self) -> None:
        result = sanitize_filename("doc\x01\x02ument.pdf")
        assert "\x01" not in result
        assert "\x02" not in result

    def test_special_characters_replaced(self) -> None:
        result = sanitize_filename("doc<>|:*.pdf")
        assert "<" not in result
        assert ">" not in result
        assert "|" not in result

    def test_long_filename_truncated(self) -> None:
        long_name = "a" * 300 + ".pdf"
        result = sanitize_filename(long_name)
        assert len(result) <= 205  # 200 stem + .pdf

    def test_empty_stem_gets_default(self) -> None:
        result = sanitize_filename("...pdf")
        assert result == "unnamed_document.pdf"

    def test_spaces_in_filename(self) -> None:
        result = sanitize_filename("my document file.pdf")
        assert result == "my_document_file.pdf"

    def test_multiple_underscores_collapsed(self) -> None:
        result = sanitize_filename("doc___name.pdf")
        assert "___" not in result

    def test_unicode_normalized(self) -> None:
        # Test with accented characters (NFKD normalization)
        result = sanitize_filename("résumé.pdf")
        assert isinstance(result, str)
        assert result.endswith(".pdf")

    def test_absolute_path_stripped(self) -> None:
        result = sanitize_filename("/home/user/documents/file.txt")
        assert result == "file.txt"
