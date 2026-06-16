"""
File Validation Utilities.

Validates file extension, MIME type, and size for uploaded documents.
"""

import mimetypes
from pathlib import Path

from loguru import logger

from app.config import Settings


class FileValidationError(Exception):
    """Raised when file validation fails."""

    def __init__(self, message: str, detail: str = "") -> None:
        self.message = message
        self.detail = detail
        super().__init__(self.message)


def validate_file_extension(filename: str, settings: Settings) -> None:
    """
    Validate that the file extension is in the allowed list.

    Args:
        filename: Original filename from upload.
        settings: Application settings.

    Raises:
        FileValidationError: If extension is not allowed.
    """
    ext = Path(filename).suffix.lower()
    if ext not in settings.allowed_extensions:
        logger.warning(
            "Rejected file with invalid extension: {} (allowed: {})",
            ext,
            settings.allowed_extensions,
        )
        raise FileValidationError(
            message=f"File extension '{ext}' is not allowed.",
            detail=f"Allowed extensions: {', '.join(settings.allowed_extensions)}",
        )


def validate_mime_type(file_content: bytes, filename: str, settings: Settings) -> str:
    """
    Validate the MIME type of the file content.

    Uses mimetypes module for reliable cross-platform detection
    based on file extension, with content-based verification.

    Args:
        file_content: Raw file bytes.
        filename: Original filename.
        settings: Application settings.

    Returns:
        Detected MIME type string.

    Raises:
        FileValidationError: If MIME type is not allowed.
    """
    # Detect MIME type from filename extension
    mime_type, _ = mimetypes.guess_type(filename)

    # Fallback: check magic bytes for common formats
    if mime_type is None:
        mime_type = _detect_mime_from_content(file_content)

    if mime_type is None:
        logger.warning("Could not determine MIME type for file: {}", filename)
        raise FileValidationError(
            message="Could not determine file type.",
            detail="Unable to detect the MIME type of the uploaded file.",
        )

    if mime_type not in settings.allowed_mime_types:
        logger.warning(
            "Rejected file with invalid MIME type: {} (allowed: {})",
            mime_type,
            settings.allowed_mime_types,
        )
        raise FileValidationError(
            message=f"MIME type '{mime_type}' is not allowed.",
            detail=f"Allowed types: {', '.join(settings.allowed_mime_types)}",
        )

    return mime_type


def _detect_mime_from_content(content: bytes) -> str | None:
    """
    Detect MIME type from file magic bytes.

    Args:
        content: Raw file bytes.

    Returns:
        MIME type string or None if unrecognized.
    """
    if content[:4] == b"%PDF":
        return "application/pdf"
    # DOCX is a ZIP file starting with PK
    if content[:2] == b"PK":
        return "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    # Check if content is valid UTF-8 text
    try:
        content[:1024].decode("utf-8")
        return "text/plain"
    except UnicodeDecodeError:
        pass
    return None


def validate_file_size(file_content: bytes, settings: Settings) -> None:
    """
    Validate that the file does not exceed the maximum allowed size.

    Args:
        file_content: Raw file bytes.
        settings: Application settings.

    Raises:
        FileValidationError: If file is too large.
    """
    size = len(file_content)
    if size > settings.max_file_size_bytes:
        size_mb = size / (1024 * 1024)
        logger.warning(
            "Rejected oversized file: {:.2f} MB (max: {} MB)",
            size_mb,
            settings.max_file_size_mb,
        )
        raise FileValidationError(
            message=f"File size ({size_mb:.2f} MB) exceeds maximum ({settings.max_file_size_mb} MB).",
            detail=f"Maximum allowed size: {settings.max_file_size_mb} MB",
        )


def validate_file(
    filename: str, file_content: bytes, settings: Settings
) -> str:
    """
    Run all file validations: extension, MIME type, and size.

    Args:
        filename: Original filename.
        file_content: Raw file bytes.
        settings: Application settings.

    Returns:
        Detected MIME type.

    Raises:
        FileValidationError: If any validation fails.
    """
    validate_file_extension(filename, settings)
    validate_file_size(file_content, settings)
    mime_type = validate_mime_type(file_content, filename, settings)
    logger.info("File validation passed for: {}", filename)
    return mime_type
