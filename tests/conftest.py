"""
Shared test fixtures and configuration.
"""

import sys
from pathlib import Path

import pytest

# Add backend to path so tests can import app modules
backend_dir = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(backend_dir))

from app.config import Settings


@pytest.fixture
def test_settings() -> Settings:
    """Provide test settings with isolated paths."""
    return Settings(
        upload_dir=Path("test_uploads"),
        chroma_persist_dir=Path("test_chroma"),
        log_dir=Path("test_logs"),
    )


@pytest.fixture
def sample_pdf_bytes() -> bytes:
    """Create minimal valid PDF bytes for testing."""
    # Minimal valid PDF
    return (
        b"%PDF-1.4\n"
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n"
        b"4 0 obj\n<< /Length 44 >>\nstream\n"
        b"BT /F1 12 Tf 100 700 Td (Test content) Tj ET\n"
        b"endstream\nendobj\n"
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n"
        b"xref\n0 6\n"
        b"0000000000 65535 f \n"
        b"0000000009 00000 n \n"
        b"0000000058 00000 n \n"
        b"0000000115 00000 n \n"
        b"0000000266 00000 n \n"
        b"0000000360 00000 n \n"
        b"trailer\n<< /Size 6 /Root 1 0 R >>\n"
        b"startxref\n434\n%%EOF"
    )


@pytest.fixture
def sample_txt_bytes() -> bytes:
    """Create sample TXT content for testing."""
    return b"This is a test document with some content for testing the RAG pipeline."


@pytest.fixture
def sample_docx_bytes() -> bytes:
    """Create minimal DOCX bytes for testing."""
    from docx import Document as DocxDocument
    import io

    doc = DocxDocument()
    doc.add_paragraph("This is a test DOCX document for SafeRAG testing.")
    doc.add_paragraph("It contains multiple paragraphs with content.")
    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()
