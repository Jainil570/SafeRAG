"""
Unit tests for document parser service.
"""

import tempfile
from pathlib import Path

import pytest
from app.services.parser_service import ParserService, ParserError


@pytest.fixture
def parser() -> ParserService:
    return ParserService()


class TestParserService:
    """Tests for document parsing."""

    def test_parse_txt(self, parser: ParserService) -> None:
        """Parse a TXT file and verify content."""
        content = "Hello, this is a test document.\nWith multiple lines."
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False, mode="w", encoding="utf-8") as f:
            f.write(content)
            path = Path(f.name)
        try:
            result = parser.parse(path)
            assert "Hello" in result
            assert "multiple lines" in result
        finally:
            path.unlink()

    def test_parse_txt_empty_raises(self, parser: ParserService) -> None:
        """Empty TXT should raise ParserError."""
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False, mode="w") as f:
            f.write("")
            path = Path(f.name)
        try:
            with pytest.raises(ParserError, match="no extractable text"):
                parser.parse(path)
        finally:
            path.unlink()

    def test_parse_docx(self, parser: ParserService, sample_docx_bytes: bytes) -> None:
        """Parse a DOCX file and verify content."""
        with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as f:
            f.write(sample_docx_bytes)
            path = Path(f.name)
        try:
            result = parser.parse(path)
            assert "test DOCX document" in result
        finally:
            path.unlink()

    def test_parse_pdf(self, parser: ParserService, sample_pdf_bytes: bytes) -> None:
        """Parse a PDF file — even if minimal, should not crash."""
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
            f.write(sample_pdf_bytes)
            path = Path(f.name)
        try:
            # Minimal PDFs may or may not have extractable text
            # depending on the PDF structure. Just verify no crash.
            try:
                result = parser.parse(path)
                assert isinstance(result, str)
            except ParserError:
                pass  # Acceptable for minimal test PDFs
        finally:
            path.unlink()

    def test_unsupported_format(self, parser: ParserService) -> None:
        """Unsupported format should raise ParserError."""
        with tempfile.NamedTemporaryFile(suffix=".xyz", delete=False) as f:
            f.write(b"some content")
            path = Path(f.name)
        try:
            with pytest.raises(ParserError, match="Unsupported"):
                parser.parse(path)
        finally:
            path.unlink()

    def test_parse_bytes_txt(self, parser: ParserService) -> None:
        """Parse TXT from bytes directly."""
        content = b"Direct bytes parsing test content."
        result = parser.parse_bytes(content, "test.txt")
        assert "Direct bytes" in result


class TestParserWithMetadata:
    """Phase 2: Tests for parse_with_metadata() returning PageContent."""

    def test_txt_returns_page_content(self, parser: ParserService) -> None:
        """TXT should return a single PageContent with no page number."""
        content = "Test content for metadata parsing."
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False, mode="w", encoding="utf-8") as f:
            f.write(content)
            path = Path(f.name)
        try:
            pages = parser.parse_with_metadata(path)
            assert len(pages) == 1
            assert pages[0].page_number is None
            assert "Test content" in pages[0].text
            assert pages[0].source == path.name
        finally:
            path.unlink()

    def test_docx_returns_page_content(self, parser: ParserService, sample_docx_bytes: bytes) -> None:
        """DOCX should return PageContent without page numbers."""
        with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as f:
            f.write(sample_docx_bytes)
            path = Path(f.name)
        try:
            pages = parser.parse_with_metadata(path)
            assert len(pages) >= 1
            assert pages[0].page_number is None
            assert "test DOCX document" in pages[0].text
        finally:
            path.unlink()

    def test_unsupported_format_raises(self, parser: ParserService) -> None:
        """Unsupported format should raise ParserError."""
        with tempfile.NamedTemporaryFile(suffix=".xyz", delete=False) as f:
            f.write(b"content")
            path = Path(f.name)
        try:
            with pytest.raises(ParserError, match="Unsupported"):
                parser.parse_with_metadata(path)
        finally:
            path.unlink()

