"""
Unit tests for file validation utilities.
"""

import pytest
from app.config import Settings
from app.utils.file_validation import (
    validate_file_extension,
    validate_mime_type,
    validate_file_size,
    validate_file,
    FileValidationError,
)


@pytest.fixture
def settings() -> Settings:
    return Settings()


class TestValidateFileExtension:
    """Tests for file extension validation."""

    def test_valid_pdf_extension(self, settings: Settings) -> None:
        validate_file_extension("document.pdf", settings)

    def test_valid_docx_extension(self, settings: Settings) -> None:
        validate_file_extension("report.docx", settings)

    def test_valid_txt_extension(self, settings: Settings) -> None:
        validate_file_extension("notes.txt", settings)

    def test_uppercase_extension_valid(self, settings: Settings) -> None:
        validate_file_extension("document.PDF", settings)

    def test_invalid_extension_exe(self, settings: Settings) -> None:
        with pytest.raises(FileValidationError, match="not allowed"):
            validate_file_extension("malware.exe", settings)

    def test_invalid_extension_py(self, settings: Settings) -> None:
        with pytest.raises(FileValidationError, match="not allowed"):
            validate_file_extension("script.py", settings)

    def test_no_extension(self, settings: Settings) -> None:
        with pytest.raises(FileValidationError, match="not allowed"):
            validate_file_extension("noextension", settings)

    def test_double_extension(self, settings: Settings) -> None:
        # ".exe" is the actual suffix
        with pytest.raises(FileValidationError, match="not allowed"):
            validate_file_extension("document.pdf.exe", settings)


class TestValidateMimeType:
    """Tests for MIME type validation."""

    def test_valid_pdf_mime(self, settings: Settings) -> None:
        content = b"%PDF-1.4 fake pdf content"
        result = validate_mime_type(content, "test.pdf", settings)
        assert result == "application/pdf"

    def test_valid_txt_mime(self, settings: Settings) -> None:
        content = b"Plain text content"
        result = validate_mime_type(content, "test.txt", settings)
        assert result == "text/plain"

    def test_invalid_mime_html(self, settings: Settings) -> None:
        with pytest.raises(FileValidationError, match="not allowed"):
            validate_mime_type(b"<html>", "test.html", settings)


class TestValidateFileSize:
    """Tests for file size validation."""

    def test_valid_small_file(self, settings: Settings) -> None:
        content = b"x" * 1024  # 1 KB
        validate_file_size(content, settings)

    def test_valid_at_limit(self, settings: Settings) -> None:
        content = b"x" * settings.max_file_size_bytes
        validate_file_size(content, settings)

    def test_invalid_oversized(self, settings: Settings) -> None:
        content = b"x" * (settings.max_file_size_bytes + 1)
        with pytest.raises(FileValidationError, match="exceeds maximum"):
            validate_file_size(content, settings)

    def test_empty_file_passes_size(self, settings: Settings) -> None:
        validate_file_size(b"", settings)


class TestValidateFile:
    """Tests for the combined validation function."""

    def test_valid_txt_file(self, settings: Settings) -> None:
        content = b"Hello, this is a test file."
        mime = validate_file(filename="test.txt", file_content=content, settings=settings)
        assert mime == "text/plain"

    def test_invalid_extension_rejected(self, settings: Settings) -> None:
        with pytest.raises(FileValidationError):
            validate_file("test.exe", b"content", settings)

    def test_oversized_file_rejected(self, settings: Settings) -> None:
        big_content = b"x" * (settings.max_file_size_bytes + 1)
        with pytest.raises(FileValidationError):
            validate_file("test.txt", big_content, settings)
